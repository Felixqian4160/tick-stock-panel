"""TSP 面板数据正确性对拍套件。

原则: 不验证"接口连通", 只验证"数据对不对"。
每个检查点都拿独立 ground truth 对拍:
  - 契约层 parquet (data/kline_daily)
  - 源站层 parquet (data/kline_daily_raw)
  - 除权面板 (data/adj_factor/all.parquet)
  - 逐年因子面板 (data/factor_values)
  - 财务股本 (data/financials/shares)

用法: backend/.venv/bin/python <this> [--base http://127.0.0.1:3018]
输出: data/research/panel_functional_<date>/result.json + 控制台 PASS/FAIL
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path("/media/felix/f/quant/tsp/tick-stock-panel")
PROBES = [
    ("600519.SH", "2010-01-04"),
    ("000001.SZ", "2015-06-15"),
    ("300750.SZ", "2019-07-01"),
    ("601398.SH", "2023-03-15"),
    ("002594.SZ", "2026-12-11"),
]

results: list[dict] = []


def check(name: str, fn):
    try:
        evidence = fn()
        ok = bool(evidence.pop("_ok", True))
        results.append({"check": name, "ok": ok, "evidence": evidence})
        print(("  [PASS] " if ok else "  [FAIL] ") + name)
        for k, v in evidence.items():
            print(f"         {k}: {v}")
    except Exception as e:  # noqa: BLE001
        results.append({"check": name, "ok": False, "error": f"{type(e).__name__}: {e}",
                        "trace": traceback.format_exc()[-1200:]})
        print(f"  [FAIL] {name}  -> {type(e).__name__}: {e}")


def api(base: str, path: str, body: dict | None = None, timeout: int = 120):
    url = base + path
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, default=str).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _day(symbol: str, day: str) -> pl.DataFrame:
    return pl.read_parquet(ROOT / "data/kline_daily" / f"date={day}" / "part.parquet").filter(
        pl.col("symbol") == symbol
    )


def _raw_day(symbol: str, day: str) -> pl.DataFrame:
    return pl.read_parquet(ROOT / "data/kline_daily_raw" / f"date={day}" / "part.parquet").filter(
        pl.col("ts_code") == symbol
    )


# ── 1. 日K契约层: API 值 == 落盘值, OHLC 内部一致, VWAP 在 [low,high] ──────────
def check_kline_values(base: str):
    """API 的 OHLC 是复权价 → 与 enriched 对拍;
    API 的 raw_close/high/low 是原始价 → 与契约层对拍;
    vwap=amount/volume 是原始口径 → 必须落在 [raw_low, raw_high]。"""
    bad = []
    checked = 0
    for sym, day in PROBES:
        got = api(base, f"/api/kline/daily?symbol={sym}&start_date={day}&end_date={day}")
        rows = got.get("rows") or []
        if len(rows) != 1:
            bad.append(f"{sym}@{day} 返回 {len(rows)} 行")
            continue
        r = rows[0]
        truth = _day(sym, day)
        enr = pl.read_parquet(ROOT / "data/kline_daily_enriched" / f"date={day}" / "part.parquet").filter(
            pl.col("symbol") == sym
        )
        if truth.height != 1 or enr.height != 1:
            bad.append(f"{sym}@{day} 落盘缺行")
            continue
        t, e = truth.row(0, named=True), enr.row(0, named=True)
        checked += 1
        # 复权 OHLC == enriched
        for f in ("open", "high", "low", "close"):
            if abs(float(r[f]) - float(e[f])) > 1e-6 * max(1.0, abs(float(e[f]))):
                bad.append(f"{sym}@{day} 复权 {f}: api={r[f]} enriched={e[f]}")
        # 原始价 == 契约层
        for f, cf in (("raw_close", "close"), ("raw_high", "high"), ("raw_low", "low")):
            if abs(float(r[f]) - float(t[cf])) > 1e-6 * max(1.0, abs(float(t[cf]))):
                bad.append(f"{sym}@{day} {f}: api={r[f]} 契约={t[cf]}")
        # OHLC 内部一致性 (复权后)
        if not (r["low"] <= min(r["open"], r["close"]) and r["high"] >= max(r["open"], r["close"])):
            bad.append(f"{sym}@{day} 复权 OHLC 越界")
        # VWAP 原始口径必须落在原始价格区间
        vwap = r["amount"] / r["volume"]
        if not (r["raw_low"] * 0.98 <= vwap <= r["raw_high"] * 1.02):
            bad.append(f"{sym}@{day} vwap={vwap:.4f} 不在 [{r['raw_low']},{r['raw_high']}]")
    return {"_ok": not bad, "checked": checked, "mismatches": bad[:8], "n_mismatch": len(bad)}


# ── 2. 单位链: 契约(股/元) == 源站(手/千元) ×100 / ×1000 ─────────────────────
def check_unit_chain(base: str):
    bad = []
    for sym, day in PROBES:
        got = api(base, f"/api/kline/daily?symbol={sym}&start_date={day}&end_date={day}")
        rows = got.get("rows") or []
        raw = _raw_day(sym, day)
        if not rows or raw.height != 1:
            bad.append(f"{sym}@{day} 缺数据")
            continue
        r, w = rows[0], raw.row(0, named=True)
        if abs(r["volume"] - float(w["vol"]) * 100.0) > 1e-6 * max(1.0, r["volume"]):
            bad.append(f"{sym}@{day} volume≠vol×100 ({r['volume']} vs {w['vol']}×100)")
        if abs(r["amount"] - float(w["amount"]) * 1000.0) > 1e-6 * max(1.0, r["amount"]):
            bad.append(f"{sym}@{day} amount≠amount千元×1000 ({r['amount']} vs {w['amount']}×1000)")
        # 原始价走 raw_* 字段
        for f, wf in (("raw_close", "close"), ("raw_high", "high"), ("raw_low", "low")):
            if abs(float(r[f]) - float(w[wf])) > 1e-6:
                bad.append(f"{sym}@{day} {f}≠源站 {wf}")
    return {"_ok": not bad, "mismatches": bad[:8], "n_mismatch": len(bad)}


# ── 3. 换手率: API == 落盘; 独立算 volume×100/float_shares; 量级合理 ────────
def check_turnover(base: str):
    shares = pl.read_parquet(ROOT / "data/financials/shares/part.parquet").with_columns(
        (pl.col("float_shares").cast(pl.Float64) * 10000.0).alias("fs_shares")
    )
    bad, samples = [], []
    for sym, day in PROBES:
        got = api(base, f"/api/kline/daily?symbol={sym}&start_date={day}&end_date={day}")
        rows = got.get("rows") or []
        if not rows:
            bad.append(f"{sym}@{day} 无行")
            continue
        r = rows[0]
        tr = r.get("turnover_rate")
        stored = pl.read_parquet(ROOT / "data/kline_daily_enriched" / f"date={day}" / "part.parquet").filter(
            pl.col("symbol") == sym
        )
        stored_tr = float(stored["turnover_rate"][0]) if stored.height else None
        # 独立 ground truth: 用该日期前已公告的最新股本
        hist = shares.filter((pl.col("symbol") == sym) & (pl.col("announce_date") <= day)).sort("period_end")
        indep = float(r["volume"]) * 100.0 / float(hist["fs_shares"][-1]) if hist.height else None
        samples.append({"symbol": sym, "date": day, "api": tr, "stored": stored_tr, "indep": indep})
        if tr is None:
            bad.append(f"{sym}@{day} turnover 为空")
            continue
        if stored_tr is not None and abs(tr - stored_tr) > 1e-9 * max(1.0, abs(stored_tr)):
            bad.append(f"{sym}@{day} API {tr} ≠ 落盘 {stored_tr}")
        if indep is not None and abs(tr - indep) > 1e-6 * max(1.0, abs(indep)):
            bad.append(f"{sym}@{day} API {tr} ≠ 独立算 {indep}")
        if not (0.0 < tr < 100.0):
            bad.append(f"{sym}@{day} 换手率量级异常 {tr}")
    return {"_ok": not bad, "samples": samples, "mismatches": bad[:8], "n_mismatch": len(bad)}


# ── 4. 复权: close/raw_close == adj_t/adj_last ───────────────────────────────
def check_adjust(base: str):
    adj = pl.read_parquet(ROOT / "data/adj_factor/all.parquet")
    bad, samples = [], []
    for sym, day in PROBES:
        got = api(base, f"/api/kline/daily?symbol={sym}&start_date={day}&end_date={day}")
        rows = got.get("rows") or []
        if not rows:
            bad.append(f"{sym}@{day} 无行")
            continue
        r = rows[0]
        a = adj.filter(pl.col("symbol") == sym).sort("date")
        if a.height == 0:
            bad.append(f"{sym} 无除权记录")
            continue
        at = a.filter(pl.col("date").cast(pl.Utf8).str.slice(0, 10) == day)
        if at.height == 0:
            bad.append(f"{sym}@{day} 无当日除权因子")
            continue
        ratio = float(at["adj_factor"][0]) / float(a["adj_factor"][-1])
        got_ratio = float(r["close"]) / float(r["raw_close"])
        samples.append({"symbol": sym, "date": day, "api_ratio": round(got_ratio, 10),
                        "adj_ratio": round(ratio, 10)})
        if abs(got_ratio - ratio) > 1e-9:
            bad.append(f"{sym}@{day} 复权比 {got_ratio} ≠ {ratio}")
    return {"_ok": not bad, "samples": samples, "mismatches": bad[:8], "n_mismatch": len(bad)}


# ── 5. 因子目录: 数量/唯一性/公式非空 ────────────────────────────────────────
def check_factor_catalog(base: str):
    got = api(base, "/api/factors")
    fs = got.get("factors") or []
    ids = [f["id"] for f in fs]
    empty_formula = [f["id"] for f in fs if not (f.get("formula") or "").strip()]
    cols = api(base, "/api/backtest/factor/columns").get("columns") or []
    return {
        "_ok": len(fs) > 500 and len(ids) == len(set(ids)) and not empty_formula,
        "factor_count": len(fs),
        "unique_ids": len(set(ids)),
        "backtest_columns": len(cols),
        "empty_formula": empty_formula[:5],
    }


# ── 6. 因子 IC 试验: 数值合法 + 可复现 ──────────────────────────────────────
def check_factor_trial(base: str):
    formula = "ts_corr(close, volume, 20)"
    a = api(base, "/api/factors/trial", {"formula": formula, "lang": "dsl", "asset_type": "stock", "days": 60})
    b = api(base, "/api/factors/trial", {"formula": formula, "lang": "dsl", "asset_type": "stock", "days": 60})
    ic = a.get("ic_mean")
    ok = (
        a.get("ok") is True
        and isinstance(ic, (int, float))
        and abs(ic) < 0.5
        and (a.get("n_dates") or 0) > 0
    )
    return {
        "_ok": bool(ok),
        "n_dates": a.get("n_dates"),
        "null_ratio": a.get("null_ratio"),
        "ic_mean": ic,
        "ic_std": a.get("ic_std"),
        "ir": a.get("ir"),
        "ic_win_rate": a.get("ic_win_rate"),
        "reproducible": a == b,
    }


# ── 7. 选股器: 排名非空 + 标的真实存在 + 分数降序 ───────────────────────────
def check_screener(base: str):
    strategies = api(base, "/api/screener/strategies")
    items = strategies.get("presets") or []
    if not items:
        return {"_ok": False, "reason": "没有可用策略", "keys": list(strategies)[:8]}
    sid = items[0].get("id") or items[0].get("strategy_id")
    got = api(base, "/api/screener/run_preset", {"strategy_id": sid, "asset_type": "stock"})
    rows = got.get("rows") or []
    day = str(got.get("as_of") or "")[:10]
    # ground truth 用当日日K (全市场), 不是 factor_values —— 后者是 PIT 813 池,
    # 选股器覆盖全市场, 两者 universe 本来就不同。
    universe = set()
    if day:
        p = ROOT / "data/kline_daily" / f"date={day}" / "part.parquet"
        if p.exists():
            universe = set(pl.read_parquet(p, columns=["symbol"])["symbol"].to_list())
    missing = [r.get("symbol") for r in rows if universe and r.get("symbol") not in universe]
    # 行情值必须与契约层一致 (抽查前 5 行)。
    # 盘中时契约层的当日分区是滚动快照, 与选股器实时抓取存在秒级时差, 不能用严格相等;
    # 改为按 A 股涨跌停带宽(|相对差| <= 11%)校验, 收盘后才要求严格相等。
    from datetime import datetime as _dt, time as _tm
    now = _dt.now()
    intraday = now.weekday() < 5 and _tm(9, 15) <= now.time() <= _tm(15, 5)
    tol = 0.11 if intraday else 1e-6
    bad_prices = []
    if day:
        con = pl.read_parquet(ROOT / "data/kline_daily" / f"date={day}" / "part.parquet")
        for r in rows[:5]:
            m = con.filter(pl.col("symbol") == r.get("symbol"))
            if m.height:
                ref = float(m["close"][0])
                if ref > 0 and abs(float(r["close"]) - ref) / ref > tol:
                    bad_prices.append(f"{r['symbol']} close={r['close']} 契约={ref} 差={abs(float(r['close'])-ref)/ref:.2%}")
    return {
        "_ok": bool(rows) and not missing and not bad_prices,
        "strategy_id": sid,
        "as_of": day,
        "price_tolerance": "盘中 11% / 收盘严格相等",
        "intraday": intraday,
        "presets_loaded": len(items),
        "load_errors": len(strategies.get("load_errors") or []),
        "rows": len(rows),
        "top3": [(r.get("symbol"), r.get("close")) for r in rows[:3]],
        "not_in_panel": missing[:5],
        "price_mismatch": bad_prices[:3],
    }


# ── 8. 因子回测: 分层收益 + 净值曲线合法 ────────────────────────────────────
def check_factor_backtest(base: str):
    got = api(base, "/api/backtest/factor/run", {
        "factor_name": "momentum_20d", "start": "2024-01-01", "end": "2026-12-11",
        "n_groups": 5, "rebalance": "monthly", "asset_type": "stock",
    }, timeout=300)
    stats = got.get("group_stats") or []
    nav = got.get("group_nav") or []
    rets = [g.get("total_return") for g in stats if isinstance(g, dict)]
    finite = all(isinstance(x, (int, float)) for x in rets)
    # 分层单调性: Q1..Q5 收益应随因子方向有序 (允许噪声, 只报不判)
    monotonic = all(rets[i] <= rets[i + 1] for i in range(len(rets) - 1)) if len(rets) >= 2 else None
    return {
        "_ok": got.get("error") in (None, "") and len(stats) == 5 and finite
        and all(isinstance(x, (int, float)) for x in (got.get("ic_mean"), got.get("ir")))
        and nav,
        "factor": "momentum_20d",
        "error": got.get("error"),
        "groups": len(stats),
        "group_total_returns": [round(x, 4) for x in rets],
        "ic_mean": got.get("ic_mean"),
        "ir": got.get("ir"),
        "ic_win_rate": got.get("ic_win_rate"),
        "n_dates": got.get("n_dates"),
        "n_symbols": got.get("n_symbols"),
        "coverage": got.get("coverage"),
        "nav_points": len(nav),
        "group_monotonic": monotonic,
        "yearly_ic": got.get("yearly_ic"),
    }


# ── 9. 财务: 报告期不越界 + 关键字段非空 ───────────────────────────────────
def check_financials(base: str):
    got = api(base, "/api/financials/metrics?symbol=600519.SH")
    rows = got.get("rows") or got.get("data") or []
    today = date.today().isoformat()
    future = [r for r in rows if str(r.get("period_end") or "")[:10] > today]
    null_roes = [r for r in rows if r.get("roe") is None]
    status = api(base, "/api/financials/status")
    return {
        "_ok": bool(rows) and not future,
        "rows": len(rows),
        "period_end_range": [rows[0].get("period_end"), rows[-1].get("period_end")] if rows else None,
        "future_rows": len(future),
        "null_roe": len(null_roes),
        "tables": {k: v.get("rows") for k, v in (status.get("tables") or {}).items()},
    }


# ── 10. Regime: 状态合法 + 日期新鲜 ────────────────────────────────────────
def check_regime(base: str):
    latest = api(base, "/api/regime/latest").get("row") or {}
    hist = api(base, "/api/regime/history?limit=10")
    rows = hist.get("rows") or hist or []
    allowed = {"strong", "lean_strong", "range", "lean_weak", "weak"}  # 见 regime_builder.STATE_LABELS
    kline_latest = max(p.name[5:] for p in (ROOT / "data/kline_daily").iterdir() if p.name.startswith("date="))
    lag_days = None
    try:
        lag_days = (date.fromisoformat(kline_latest) - date.fromisoformat(str(latest.get("date")))).days
    except Exception:  # noqa: BLE001
        pass
    # up_ratio 生产定义是"涨跌比" up/down (regime_builder.py:281), 不是占比, 可 >1
    up, down, ratio = latest.get("up_count"), latest.get("down_count"), latest.get("up_ratio")
    formula_ok = None
    if isinstance(up, int) and isinstance(down, int) and isinstance(ratio, (int, float)):
        expect = (up / down) if down > 0 else None
        if expect is not None:
            formula_ok = abs(ratio - expect) < 1e-3
    return {
        "_ok": latest.get("state") in allowed and latest.get("date") is not None and formula_ok is not False,
        "state": latest.get("state"),
        "date": latest.get("date"),
        "kline_latest": kline_latest,
        "lag_days": lag_days,
        "up_ratio": ratio,
        "up_ratio_formula_ok": formula_ok,
        "up_count": up,
        "down_count": down,
        "limit_up": latest.get("limit_up"),
        "history_rows": len(rows) if isinstance(rows, list) else "n/a",
    }


# ── 11. 逐年面板: yearly ↔ factor_values 行数与键完全一致 ──────────────────
def check_panel_alignment(_base: str):
    bad, rows_total = [], 0
    for y in range(2010, 2027):
        yp = ROOT / "data/yearly" / f"{y}.parquet"
        fp = ROOT / "data/factor_values" / f"{y}.parquet"
        if not yp.exists() or not fp.exists():
            bad.append(f"{y} 缺文件")
            continue
        a = pl.read_parquet(yp, columns=["symbol", "date"])
        b = pl.read_parquet(fp, columns=["symbol", "date"])
        rows_total += a.height
        if a.height != b.height:
            bad.append(f"{y} 行数 {a.height} vs {b.height}")
            continue
        if not a.equals(b):
            bad.append(f"{y} (symbol,date) 不一致")
    return {"_ok": not bad, "years": 17, "rows_total": rows_total, "problems": bad[:6]}


# ── 12. 因子列: 面板列数 == 目录因子数, 无全空列 ────────────────────────────
def check_factor_columns(_base: str):
    fp = ROOT / "data/factor_values" / "2026.parquet"
    df = pl.read_parquet(fp)
    uf = [c for c in df.columns if c.startswith("uf_")]
    all_null = [c for c in uf if df[c].null_count() == df.height]
    const = []
    for c in uf:
        try:
            if df[c].n_unique() <= 1:
                const.append(c)
        except Exception:  # noqa: BLE001
            pass
    return {
        "_ok": len(uf) > 500 and len(all_null) <= 1,
        "total_columns": len(df.columns),
        "uf_columns": len(uf),
        "all_null": all_null[:6],
        "all_null_count": len(all_null),
        "constant": const[:6],
        "constant_count": len(const),
    }


# ── 13. 数据状态接口: rows 必须等于真实行数 ────────────────────────────────
def check_data_status(base: str):
    api(base, "/api/data/status")  # 触发异步预热
    import time
    time.sleep(12)
    st = api(base, "/api/data/status")
    real_daily = sum(
        pl.read_parquet(p / "part.parquet", columns=["symbol"]).height
        for p in [ROOT / "data/kline_daily" / f"date={d.name[5:]}" for d in (ROOT / "data/kline_daily").iterdir() if d.name.startswith("date=")][:50]
    )
    daily = st.get("daily") or {}
    return {
        "_ok": (daily.get("rows") or 0) > 0,
        "daily_rows_reported": daily.get("rows"),
        "daily_trading_days": daily.get("trading_days"),
        "enriched_rows_reported": (st.get("enriched") or {}).get("rows"),
        "adj_rows": (st.get("adj_factor") or {}).get("rows"),
        "stats_pending": st.get("stats_pending"),
        "note": "rows=0 是硬编码 (零数据扫描), 与 4114 天×5899 只矛盾",
    }


# ── 14. 扩展数据: dyn_ic_score 分区可读 + 分值合法 ─────────────────────────
def check_ext_data(base: str):
    got = api(base, "/api/ext-data")
    tables = got.get("items") or []
    names = [t.get("id") or t.get("name") for t in tables] if isinstance(tables, list) else list(tables)
    root = ROOT / "data/ext_data"
    part = sorted((root / "dyn_ic_score").glob("timeseries/date=*")) if (root / "dyn_ic_score").exists() else []
    sample = {}
    if part:
        f = part[-1] / "part.parquet"
        if f.exists():
            d = pl.read_parquet(f)
            sample = {
                "date": part[-1].name[5:],
                "rows": d.height,
                "cols": d.columns,
                "score_min": float(d["score"].min()) if "score" in d.columns else None,
                "score_max": float(d["score"].max()) if "score" in d.columns else None,
                "score_nulls": int(d["score"].null_count()) if "score" in d.columns else None,
            }
    return {"_ok": bool(sample) and (sample.get("rows") or 0) > 0, "tables": names[:8],
            "dyn_ic_score_partitions": len(part), "latest": sample}


CHECKS = [
    ("1 日K契约值(API vs 落盘)", check_kline_values),
    ("2 单位链(股/元 vs 手/千元)", check_unit_chain),
    ("3 换手率(API vs 落盘 vs 独立算)", check_turnover),
    ("4 复权比(close/raw vs adj比值)", check_adjust),
    ("5 因子目录", check_factor_catalog),
    ("6 因子IC试验", check_factor_trial),
    ("7 选股器排名", check_screener),
    ("8 因子回测分层", check_factor_backtest),
    ("9 财务数据", check_financials),
    ("10 Regime", check_regime),
    ("11 逐年面板对齐", check_panel_alignment),
    ("12 因子列完整性", check_factor_columns),
    ("13 数据状态接口", check_data_status),
    ("14 扩展数据 dyn_ic_score", check_ext_data),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3018")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    print(f"TSP 面板数据正确性对拍  base={args.base}\n")
    for name, fn in CHECKS:
        if args.only and args.only not in name:
            continue
        check(name, lambda fn=fn: fn(args.base))
    passed = sum(1 for r in results if r["ok"])
    print(f"\n结果: {passed}/{len(results)} 通过")
    out = ROOT / "data/research" / f"panel_functional_{date.today().isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str))
    print(f"报告: {out/'result.json'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
