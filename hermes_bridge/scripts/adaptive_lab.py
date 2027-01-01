"""第四轮：基准实测 + 自适应实验引擎（风险控制 / 择时 / 组合构建 / 因子组合）。

只读 TSP（parquet），不写任何 TSP 数据。
运行: backend/.venv/bin/python scripts/adaptive_lab.py --stage benchmark|base|overlay
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
PROJECT = BRIDGE.parent
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics, simulate  # noqa: E402
from regime_core import (  # noqa: E402
    HOLD,
    IS_END,
    IS_START,
    LAG,
    OOS_END,
    OOS_START,
    YEARS,
    Panel,
    _ranks,
    build_panel,
    load_market,
    market_features,
)

OUT = BRIDGE / "out"
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 20
SMALL_UNIVERSE = 150


def now() -> str:
    return datetime.now(UTC).astimezone().isoformat()


def wj(name: str, obj) -> None:
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[out] {name}")


def _fmt(r: dict) -> str:
    def f(x):
        return f"{x:+.4f}" if isinstance(x, float) else "  n/a "

    return (f"IS {f(r['is_cagr'])} OOS {f(r['oos_cagr'])} MDD {f(r['oos_mdd'])} "
            f"Sharpe {f(r['oos_sharpe'])} fit {f(r['fitness'])}")


def _mean(v):
    a = [x for x in v if x is not None and x == x]
    return float(np.mean(a)) if a else None


# ── 基准 ────────────────────────────────────────────────
def load_pool_mask(dates: np.ndarray, symbols: list[str]) -> np.ndarray:
    """因子覆盖的 813 池（panel_w60 出现过的 symbol），基准与策略必须同宇宙。"""
    files = sorted((PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w60").glob("*.parquet"))
    pool: set[str] = set()
    for f in files:
        pool.update(pl.read_parquet(f, columns=["symbol"])["symbol"].unique().to_list())
    return np.array([s in pool for s in symbols])


def stage_benchmark() -> None:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    symbols = list(np.load(OUT / "_cache_symbols.npy")) if (OUT / "_cache_symbols.npy").is_file() else None
    if symbols is None:
        mkt = load_market(YEARS)
        symbols = sorted(mkt["symbol"].unique().to_list())
        np.save(OUT / "_cache_symbols.npy", np.array(symbols))
    pool = load_pool_mask(dates, symbols)
    hit_all = np.zeros_like(ret, dtype=bool)
    hit_all[:, pool] = True
    print(f"[基准] 宇宙 = 因子覆盖池 {pool.sum()} 只（总 {pool.size}）")
    per = {"full": [], "is": [], "oos": []}
    phases = []
    for k in OFFSETS:
        port, _ = simulate(ret, hit_all, k, HOLD, 10 ** 9, tranche=HOLD)
        mf = metrics(port, dates, IS_START, OOS_END)
        mi = metrics(port, dates, IS_START, IS_END)
        mo = metrics(port, dates, OOS_START, OOS_END)
        per["full"].append(mf)
        per["is"].append(mi)
        per["oos"].append(mo)
        phases.append({"offset": k, "full_cagr": mf["cagr"], "oos_cagr": mo["cagr"],
                       "oos_mdd": mo["mdd"], "oos_sharpe": mo["sharpe"]})
    oos_cagr = _mean([x["cagr"] for x in per["oos"]])
    out = {
        "generated_at": now(),
        "definition": "close 逐标的收益等权全池（813 只），每 20 日全仓调仓，5 相位均值，含成本 0.0014 往返",
        "cost": {"fees": 0.0002, "slippage_bps": 5, "round_trip": 0.0014},
        "is": [IS_START, IS_END], "oos": [OOS_START, OOS_END],
        "full_mean": {k: _mean([x[k] for x in per["full"]]) for k in ("cagr", "mdd", "sharpe")},
        "is_mean": {k: _mean([x[k] for x in per["is"]]) for k in ("cagr", "mdd", "sharpe")},
        "oos_mean": {k: _mean([x[k] for x in per["oos"]]) for k in ("cagr", "mdd", "sharpe")},
        "per_offset": phases,
        "gate": {
            "oos_cagr_min": oos_cagr + 0.05,
            "oos_mdd_max": 0.15,
            "oos_sharpe_min": 1.0,
            "note": "门禁 = 本基准 OOS 年化 + 5pp；不使用上一轮 15.08% 均价口径",
        },
    }
    wj("benchmark.json", out)
    print(f"[基准] OOS CAGR {oos_cagr:.4f} | OOS MDD {out['oos_mean']['mdd']:.4f} "
          f"| 门禁 CAGR > {oos_cagr + 0.05:.4f}")


# ── 分数矩阵 ────────────────────────────────────────────
def _trailing_abs_ic(ic: np.ndarray, lookback: int = 120) -> np.ndarray:
    """trailing 平均 |IC|，严格滞后 LAG=21 日。"""
    a = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(a, axis=0)
    out = np.full_like(a, np.nan)
    n = a.shape[0]
    for t in range(n):
        end = t - LAG
        if end <= 0:
            continue
        start = max(0, end - lookback)
        out[t] = (cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)) / max(end - start, 1)
    return out


def load_mv(dates: np.ndarray, symbols: list[str]) -> np.ndarray:
    """log_float_mv 不在 load_market 的固定列里，单独从 factor_values 读。"""
    from regime_core import FV_DIR
    ny, ns = len(dates), len(symbols)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    mv = np.full((ny, ns), np.nan)
    for y in YEARS:
        f = FV_DIR / f"{y}.parquet"
        if not f.is_file():
            continue
        df = pl.read_parquet(f, columns=["symbol", "date", "log_float_mv"])
        for s, d, v in df.iter_rows():
            i, j = di.get(str(d)), si.get(s)
            if i is not None and j is not None and v is not None:
                mv[i, j] = float(v)
    return mv


def build_scores(panel: Panel, mv: np.ndarray, kind: str) -> np.ndarray:
    """返回 (n_dates, n_sym) 分数矩阵，NaN 表示不可选。"""
    ny, ns = panel.close.shape
    di = {str(d): i for i, d in enumerate(panel.dates)}
    score = np.full((ny, ns), np.nan)

    if kind == "eq_all":
        for day, (sidx, rb) in panel.ranks_at.items():
            i = di.get(day)
            if i is None:
                continue
            score[i, sidx] = np.nanmean(rb, axis=1)
    elif kind == "small":
        for i in range(ny):
            col = mv[i]
            ok = ~np.isnan(col)
            if ok.sum() < 60:
                continue
            r = _ranks(np.where(ok, -col, np.nan).reshape(-1, 1))[:, 0]
            score[i, ok] = r[ok]
    elif kind == "icw_small":
        absic = _trailing_abs_ic(panel.ic, 120)
        for day, (sidx, rb) in panel.ranks_at.items():
            i = di.get(day)
            if i is None:
                continue
            w = absic[i]
            if np.all(np.isnan(w)):
                sel = slice(None)
                ww = np.ones(len(panel.factors))
            else:
                order = np.argsort(-np.nan_to_num(w, nan=0.0))[:25]
                sel = order
                ww = w[sel]
            sub = rb[:, sel]
            wsum = np.nansum(ww)
            if wsum <= 0:
                continue
            score[i, sidx] = np.nansum(sub * ww[None, :], axis=1) / wsum
    else:
        raise ValueError(kind)

    # 小市值宇宙限制：每个日期只保留 150 只最小市值
    if kind in ("small", "icw_small"):
        for i in range(ny):
            col = mv[i]
            ok = np.flatnonzero(~np.isnan(col))
            if ok.size <= SMALL_UNIVERSE:
                continue
            thr = np.partition(col[ok], SMALL_UNIVERSE - 1)[SMALL_UNIVERSE - 1]
            drop = ok[col[ok] > thr]
            score[i, drop] = np.nan
    return score


# ── 选股 + 组合 ─────────────────────────────────────────
def holdings_from_score(score: np.ndarray, offset: int, m_pos: int = M_POS) -> np.ndarray:
    ny, ns = score.shape
    hit = np.zeros((ny, ns), dtype=bool)
    for t in range(0, ny - 1):
        if (t - offset) % HOLD != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        hit[t, top] = True
    return hit


def overlay_weights(port: np.ndarray, cfg: dict, ctx: dict) -> np.ndarray:
    """由因果信息构造暴露度序列 w[t]（作用于 t+1 收益）。"""
    n = port.size
    w = np.ones(n)
    if not cfg:
        return w

    kind = cfg.get("kind")
    if kind == "vol_target":
        target = cfg["target"]
        vol = ctx["vol20"]          # 已按 20 日滚动、滞后 1 日
        with np.errstate(divide="ignore", invalid="ignore"):
            w = np.where(vol > 0, target / vol, 0.0)
        w = np.clip(w, 0.0, 1.0)
    elif kind == "dd_ladder":
        dd = ctx["dd"]
        a, b = cfg["dd_a"], cfg["dd_b"]
        w = np.where(dd > b, 0.25, np.where(dd > a, 0.5, 1.0))
    elif kind == "breadth":
        br = ctx["breadth"]
        w = np.where(br > cfg["thr"], 1.0, cfg.get("off", 0.0))
    elif kind == "vol_target_trend":
        vol = ctx["vol20"]
        with np.errstate(divide="ignore", invalid="ignore"):
            wv = np.clip(np.where(vol > 0, cfg["target"] / vol, 0.0), 0.0, 1.0)
        w = np.where(ctx["breadth"] > cfg["thr"], wv, 0.0)
    return w


def _ctx(port: np.ndarray, breadth: np.ndarray) -> dict:
    """因果上下文：策略自身波动/回撤 + 市场宽度，全部滞后 1 日。"""
    n = port.size
    vol = np.full(n, np.nan)
    for t in range(21, n):
        seg = port[t - 20:t]
        sd = np.std(seg, ddof=1)
        vol[t] = sd * np.sqrt(252) if sd > 0 else np.nan
    nav = np.cumprod(1 + np.nan_to_num(port))
    peak = np.maximum.accumulate(nav)
    dd = 1 - nav / np.maximum(peak, 1e-9)
    # 把 t 日的信息滞后到 t+1 使用（通过 apply_exposure 已经滞后一日，这里再取前一日）
    return {
        "vol20": np.r_[np.nan, vol[:-1]],
        "dd": np.r_[0.0, dd[:-1]],
        "breadth": np.r_[np.nan, breadth[:-1]],
    }


_HIT_CACHE: dict = {}


def evaluate(score: np.ndarray, ret: np.ndarray, dates: np.ndarray,
             breadth: np.ndarray, cfg: dict, m_pos: int = M_POS,
             tag: str = "") -> dict:
    per = {"is": [], "oos": [], "full": []}
    for k in OFFSETS:
        ck = (tag, m_pos, k)
        if ck not in _HIT_CACHE:
            _HIT_CACHE[ck] = holdings_from_score(score, k, m_pos)
        hit = _HIT_CACHE[ck]
        port, _ = simulate(ret, hit, k, HOLD, 10 ** 9, tranche=HOLD)
        w = overlay_weights(port, cfg, _ctx(port, breadth))
        # 暴露度变化也计入成本
        dw = np.abs(np.diff(np.r_[1.0, w]))
        port_o = apply_exposure(port, w) - COST_RATE * dw
        per["is"].append(metrics(port_o, dates, IS_START, IS_END))
        per["oos"].append(metrics(port_o, dates, OOS_START, OOS_END))
        per["full"].append(metrics(port_o, dates, IS_START, OOS_END))
    out = {
        "is_cagr": _mean([x["cagr"] for x in per["is"]]),
        "is_mdd": _mean([x["mdd"] for x in per["is"]]),
        "is_sharpe": _mean([x["sharpe"] for x in per["is"]]),
        "oos_cagr": _mean([x["cagr"] for x in per["oos"]]),
        "oos_mdd": _mean([x["mdd"] for x in per["oos"]]),
        "oos_sharpe": _mean([x["sharpe"] for x in per["oos"]]),
        "full_cagr": _mean([x["cagr"] for x in per["full"]]),
        "full_mdd": _mean([x["mdd"] for x in per["full"]]),
    }
    out["fitness"] = (out["oos_cagr"] or 0) - 0.5 * max(0.0, abs(out["oos_mdd"] or 0) - 0.15)
    out["per_offset"] = [
        {"offset": k, "oos_cagr": per["oos"][i]["cagr"], "oos_mdd": per["oos"][i]["mdd"],
         "oos_sharpe": per["oos"][i]["sharpe"]} for i, k in enumerate(OFFSETS)
    ]
    return out


def load_all():
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    mkt = load_market(YEARS)
    feat = market_features(mkt, 60)
    bmap = {str(r["date"]): r["breadth"] for r in feat.iter_rows(named=True)}
    breadth = np.array([bmap.get(str(d), np.nan) for d in dates], dtype=float)
    return ret, dates, mkt, breadth


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["benchmark", "scores", "overlay", "round2", "confirm"])
    ap.add_argument("--window", type=int, default=120)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stage == "benchmark":
        stage_benchmark()
        return 0

    ret, dates, mkt, breadth = load_all()
    symbols = sorted(mkt["symbol"].unique().to_list())
    if a.stage == "scores":
        panel = build_panel(a.window, dates, symbols, mkt)
        mv = load_mv(dates, symbols)
        res = {}
        for kind in ("eq_all", "small", "icw_small"):
            sc = build_scores(panel, mv, kind)
            np.save(OUT / f"_score_{kind}.npy", sc)
            for mpos in (20, 30):
                r = evaluate(sc, ret, dates, breadth, {}, mpos)
                res[f"{kind}_m{mpos}"] = {k: r[k] for k in
                                          ("is_cagr", "oos_cagr", "oos_mdd", "oos_sharpe", "fitness")}
                print(f"  {kind:10} m={mpos}: " + _fmt(r))
        wj("adaptive_scores.json", {"generated_at": now(), "window": a.window, "results": res})
        return 0

    # confirm：定稿配置的逐相位 + 两套对照 (a)(b)
    if a.stage == "confirm":
        sel_name, sel_m = "m50_br55_off40", 50
        cfg = {"kind": "breadth", "thr": 0.55, "off": 0.40}
        sc = np.load(OUT / "_score_icw_small.npy")
        main = evaluate(sc, ret, dates, breadth, cfg, sel_m, tag="icw")
        # (b) 消融 1：去掉核心组件「宽度择时」
        abl_timing = evaluate(sc, ret, dates, breadth, {}, sel_m, tag="icw")
        # (b) 消融 2：去掉核心组件「|IC| 加权复合分」（换成全因子等权）
        sc_eq = np.load(OUT / "_score_eq_all.npy")
        abl_score = evaluate(sc_eq, ret, dates, breadth, cfg, sel_m, tag="eqall")
        # (a) 等权全池（同条件：同成本/同 5 相位/同期间）
        bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
        gate = bench["gate"]["oos_cagr_min"]
        b_oos = bench["oos_mean"]

        def ok(r):
            return (r["oos_cagr"] or 0) > gate and abs(r["oos_mdd"] or 9) <= 0.15 and (r["oos_sharpe"] or 0) > 1.0

        rows = [
            {"tag": "strategy", "name": sel_name, **{k: main[k] for k in
             ("is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe", "full_cagr", "full_mdd", "fitness")}},
            {"tag": "a_equal_pool", "name": "equal_weight_pool_813",
             "is_cagr": bench["is_mean"]["cagr"], "is_mdd": bench["is_mean"]["mdd"],
             "oos_cagr": b_oos["cagr"], "oos_mdd": b_oos["mdd"], "oos_sharpe": b_oos["sharpe"],
             "full_cagr": bench["full_mean"]["cagr"], "full_mdd": bench["full_mean"]["mdd"]},
            {"tag": "b_no_timing", "name": "m50_none", **{k: abl_timing[k] for k in
             ("is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe", "full_cagr", "full_mdd", "fitness")}},
            {"tag": "b_no_icw", "name": "eq_all+br55_off40", **{k: abl_score[k] for k in
             ("is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe", "full_cagr", "full_mdd", "fitness")}},
        ]
        for r in rows:
            r["fitness"] = (r["oos_cagr"] or 0) - 0.5 * max(0.0, abs(r["oos_mdd"] or 0) - 0.15)
        best_abl = max((rows[2], rows[3]), key=lambda r: r["fitness"])
        out = {
            "generated_at": now(),
            "config": {"score": "icw_small(W=120, K=25, L=120, lag=21, universe=150 smallest)",
                       "overlay": cfg, "m_pos": sel_m, "hold": HOLD,
                       "cost": 0.0014, "offsets": list(OFFSETS)},
            "gate": {"oos_cagr_min": gate, "oos_mdd_max": 0.15, "oos_sharpe_min": 1.0},
            "table": rows,
            "per_offset_oos": main["per_offset"],
            "beats_a": (main["oos_cagr"] or 0) > (b_oos["cagr"] or 0),
            "beats_b_cagr": (main["oos_cagr"] or 0) > (best_abl["oos_cagr"] or 0),
            "beats_b_fitness": rows[0]["fitness"] > (best_abl["fitness"] or -9),
            "beats_b": rows[0]["fitness"] > (best_abl["fitness"] or -9),
            "comparison_basis": "适应度 = OOS CAGR − 0.5·max(0, |OOS MDD| − 0.15)（用户定义）；"
                                "同时披露纯 CAGR 口径，两者不一致时以适应度为准并显式标注",
            "meets_all_targets": bool(ok(main)),
            "verdict": ("达标" if ok(main) and (main["oos_cagr"] or 0) > (b_oos["cagr"] or 0)
                        and rows[0]["fitness"] > (best_abl["fitness"] or -9) else "未达标"),
        }
        wj("result_final.json", out)
        for r in rows:
            print(f"  {r['tag']:16} {r['name']:24} OOS {r['oos_cagr']:+.4f} MDD {r['oos_mdd']:+.4f} "
                  f"Sh {r['oos_sharpe'] if r['oos_sharpe'] is None else round(r['oos_sharpe'],3)}")
        print(f"  gate CAGR>{gate:.4f} | beats_a={out['beats_a']} beats_b(适应度)={out['beats_b_fitness']} "
              f"beats_b(纯CAGR)={out['beats_b_cagr']} | 达标={out['meets_all_targets']} → {out['verdict']}")
        print(f"  适应度: strategy {rows[0]['fitness']:.4f} vs ablation {best_abl['fitness']:.4f}")
        return 0

    # round2：围绕「波动目标 × 宽度」的精细网格（提高暴露度以补足 CAGR）
    if a.stage == "round2":
        sc = np.load(OUT / "_score_icw_small.npy")
        rows = []
        for m in (30, 40, 50):
            for tv in (0.18, 0.22, 0.26, 0.30, 0.36):
                for thr in (0.55, 0.60, 0.65):
                    cfg = {"kind": "vol_target_trend", "target": tv, "thr": thr}
                    r = evaluate(sc, ret, dates, breadth, cfg, m, tag="icw")
                    r.update({"name": f"m{m}_vt{int(tv*100)}_br{int(thr*100)}", "m_pos": m, "cfg": cfg})
                    r["is_fitness"] = (r["is_cagr"] or 0) - 0.5 * max(0.0, abs(r["is_mdd"] or 0) - 0.15)
                    rows.append(r)
                    print(f"  {r['name']:22} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} "
                          f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh {r['oos_sharpe']:+.3f}")
            for thr in (0.55, 0.60):
                for off in (0.30, 0.40, 0.50, 0.60):
                    cfg = {"kind": "breadth", "thr": thr, "off": off}
                    r = evaluate(sc, ret, dates, breadth, cfg, m, tag="icw")
                    r.update({"name": f"m{m}_br{int(thr*100)}_off{int(off*100)}", "m_pos": m, "cfg": cfg})
                    r["is_fitness"] = (r["is_cagr"] or 0) - 0.5 * max(0.0, abs(r["is_mdd"] or 0) - 0.15)
                    rows.append(r)
                    print(f"  {r['name']:22} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} "
                          f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh {r['oos_sharpe']:+.3f}")
        rows_sorted = sorted(rows, key=lambda x: -(x["is_fitness"] or -9))
        feas = [r for r in rows_sorted if abs(r["is_mdd"] or 9) <= 0.15]
        with (OUT / "adaptive_round2.csv").open("w", newline="", encoding="utf-8") as f:
            keys = ["name", "m_pos", "is_cagr", "is_mdd", "is_sharpe", "is_fitness",
                    "oos_cagr", "oos_mdd", "oos_sharpe", "fitness"]
            wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            wr.writeheader()
            wr.writerows(rows_sorted)
        wj("adaptive_round2.json", {
            "generated_at": now(), "n_configs": len(rows),
            "is_constrained_best": ({k: feas[0][k] for k in
                                     ("name", "m_pos", "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")}
                                    if feas else None),
            "unconstrained_best_is": {k: rows_sorted[0][k] for k in
                                      ("name", "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")},
            "top10_is_constrained": [{k: r[k] for k in ("name", "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")}
                                     for r in feas[:10]],
        })
        return 0

    # overlay 阶段：完整方法族网格，IS 选优、OOS 只报告
    sc = np.load(OUT / "_score_icw_small.npy")
    grid = []
    for m in (20, 30, 40):
        grid.append((f"m{m}_none", m, {}))
        for tv in (0.10, 0.12, 0.15, 0.18, 0.20):
            grid.append((f"m{m}_vol{int(tv*100)}", m, {"kind": "vol_target", "target": tv}))
        grid.append((f"m{m}_dd8_12", m, {"kind": "dd_ladder", "dd_a": 0.08, "dd_b": 0.12}))
        grid.append((f"m{m}_dd10_15", m, {"kind": "dd_ladder", "dd_a": 0.10, "dd_b": 0.15}))
        for thr in (0.40, 0.50, 0.60):
            grid.append((f"m{m}_br{int(thr*100)}", m, {"kind": "breadth", "thr": thr, "off": 0.0}))
            grid.append((f"m{m}_br{int(thr*100)}h", m, {"kind": "breadth", "thr": thr, "off": 0.5}))
        for tv in (0.12, 0.15, 0.18):
            for thr in (0.45, 0.55):
                grid.append((f"m{m}_vt{int(tv*100)}_br{int(thr*100)}", m,
                             {"kind": "vol_target_trend", "target": tv, "thr": thr}))

    rows = []
    for name, m, cfg in grid:
        r = evaluate(sc, ret, dates, breadth, cfg, m, tag="icw")
        r["name"], r["m_pos"], r["cfg"] = name, m, cfg
        r["is_fitness"] = (r["is_cagr"] or 0) - 0.5 * max(0.0, abs(r["is_mdd"] or 0) - 0.15)
        rows.append(r)
        print(f"  {name:22} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} "
              f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh {r['oos_sharpe']:+.3f} "
              f"fitIS {r['is_fitness']:+.4f}")

    rows_sorted = sorted(rows, key=lambda x: -(x["is_fitness"] or -9))
    with (OUT / "adaptive_overlay.csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["name", "m_pos", "is_cagr", "is_mdd", "is_sharpe", "is_fitness",
                "oos_cagr", "oos_mdd", "oos_sharpe", "fitness", "full_cagr", "full_mdd"]
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows_sorted)
    best_is = rows_sorted[0]
    wj("adaptive_overlay.json", {
        "generated_at": now(),
        "benchmark_gate_oos_cagr": 0.1109,
        "selected_by_is": {k: best_is[k] for k in
                           ("name", "m_pos", "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")},
        "selected_cfg": best_is["cfg"],
        "top_by_is": [{k: r[k] for k in ("name", "is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")}
                      for r in rows_sorted[:10]],
        "n_configs": len(rows),
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())