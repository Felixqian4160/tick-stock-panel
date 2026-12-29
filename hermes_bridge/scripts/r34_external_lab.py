#!/usr/bin/env python
# ruff: noqa: B905, E702, N803, N806, RUF059
"""R34 外部数据路线：按 PREREG_EXTERNAL_DATA_R34.md 跑 H01–H10。

纪律
----
- 判据在 PREREG 里已冻结；本脚本**只做实现**，不做选参。
- 每条假设都是「相对基线 C00 的单变量改动」：baseline 的
  score=_score_icw_w20.npy / exposure=双闸门 / mode=invvol / hold=20 / m_pos=50，
  其余全不动（除非该假设定义里就改了那一项）。
- 财务一律 **report_date 因果对齐**（polars join_asof backward），
  shares 用 announce_date。同 (symbol, report_date) 多 period_end 时取最新。
- 收益矩阵沿用 R29 的 `_cache_ret.npy`（1927 × 1337）与同一 simulate()。

用法
----
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python \
      hermes_bridge/scripts/r34_external_lab.py
输出：hermes_bridge/out/r34_external_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    HOLD,
    IS_RANGE,
    OFFSETS,
    OOS_RANGE,
    bh_fdr,
    causal_ladder,
    deflated_sharpe,
    run_candidate,
    tstat,
)

DEP = {"metrics": ["roe", "gross_margin", "net_margin", "operating_cash_to_revenue",
                   "current_ratio", "quick_ratio", "debt_to_asset_ratio",
                   "revenue_yoy", "net_income_yoy", "basic_eps", "bps"],
       "income": ["net_income_attributable"],
       "balance_sheet": ["total_equity"],
       "cash_flow": ["net_operating_cash_flow"],
       "shares": ["float_shares"]}


# ───────────────────── 数据装载 ─────────────────────
def load_base() -> dict:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    return {
        "ret": ret, "dates": dates, "symbols": syms,
        "score": np.load(OUT / "_score_icw_w20.npy"),
        "breadth": np.load(OUT / "_r5_breadth.npy"),
        "mom60": np.load(OUT / "_r5_mom60.npy"),
    }


def load_panel(dates: np.ndarray, syms: np.ndarray) -> pl.DataFrame:
    """(date, symbol) → close / log_float_mv，用于价值腿与市值。"""
    import datetime as _dt
    frames = []
    for y in range(2019, 2027):
        p = DATA / "factor_values" / f"{y}.parquet"
        if p.is_file():
            frames.append(pl.read_parquet(p, columns=["symbol", "date", "close", "log_float_mv"]))
    pan = pl.concat(frames)
    dset = {_dt.date.fromisoformat(x) for x in dates.tolist()}
    pan = pan.filter(pl.col("date").is_in(list(dset)) & pl.col("symbol").is_in(syms.tolist()))
    return pan.unique(subset=["date", "symbol"], keep="last")


def asof_financials(pan: pl.DataFrame) -> pl.DataFrame:
    """把 5 张财务表按 report_date 因果对齐到 (date, symbol)。

    - 去重：同 (symbol, report_date) 保留最大 period_end 的一行
    - 对齐：对每个 (symbol, date) 取「report_date <= date 的最近一条」
    - shares 没有 report_date，用 announce_date
    """
    out = pan
    for tbl, cols in DEP.items():
        p = DATA / "financials" / tbl / "part.parquet"
        if not p.is_file():
            for c in cols:
                out = out.with_columns(pl.lit(None, dtype=pl.Float64).alias(c))
            continue
        f = pl.read_parquet(p)
        dcol = "announce_date" if tbl == "shares" else "report_date"
        f = f.with_columns(pl.col(dcol).str.to_date("%Y-%m-%d").alias("_d"))
        keep = ["symbol", "_d", "period_end"] + [c for c in cols if c in f.columns]
        f = f.select(keep)
        f = (f.sort(["symbol", "_d", "period_end"])
               .unique(subset=["symbol", "_d"], keep="last")
               .rename({"_d": "f_date"})
               .drop("period_end"))
        f = f.filter(pl.col("f_date") >= pl.date(2018, 1, 1))
        out = out.sort(["symbol", "date"]).join_asof(
            f.sort(["symbol", "f_date"]), left_on="date", right_on="f_date",
            by="symbol", strategy="backward")
        out = out.drop("f_date")   # 否则下一轮 join_asof 会撞名 f_date_right
    return out


def mat_from_long(df: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
                  col: str) -> np.ndarray:
    di = {d: i for i, d in enumerate(dates)}
    si = {s: i for i, s in enumerate(syms)}
    x = df.select(["date", "symbol", col]).drop_nulls()
    x = x.with_columns(pl.col("date").cast(pl.String))
    rows = np.fromiter((di.get(d, -1) for d in x["date"].to_list()), dtype=np.int64,
                       count=x.height)
    cols = np.fromiter((si.get(s, -1) for s in x["symbol"].to_list()), dtype=np.int64,
                       count=x.height)
    v = x[col].to_numpy().astype(np.float64)
    ok = (rows >= 0) & (cols >= 0)
    m = np.full((len(dates), len(syms)), np.nan)
    m[rows[ok], cols[ok]] = v[ok]
    return m


def pct_rank(M: np.ndarray) -> np.ndarray:
    """逐日横截面百分位 rank（(0,1]，NaN 保持 NaN）。"""
    T, N = M.shape
    out = np.full(M.shape, np.nan)
    for t in range(T):
        row = M[t]
        ok = np.isfinite(row)
        k = int(ok.sum())
        if k < 2:
            continue
        v = row[ok]
        order = np.argsort(v, kind="stable")
        r = np.empty(k)
        r[order] = np.arange(k) / (k - 1)
        out[t, ok] = r + 1e-9
    return out


def combine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """两条腿等权合成：各自当日横截面 pct rank 后取均值；两者都 NaN 才 NaN。"""
    ra, rb = pct_rank(a), pct_rank(b)
    return np.where(np.isfinite(ra) & np.isfinite(rb), 0.5 * ra + 0.5 * rb,
                    np.where(np.isfinite(ra), ra, rb))


# ───────────────────── 主线闸门 / PIT 宇宙 / PEAD ─────────────────────
def mainline_series(dates: np.ndarray) -> dict:
    """mainline_history → 每日 limit_up_count / max_boards → 滚动 252 日分位。"""
    m = pl.read_parquet(DATA / "mainline_history" / "part.parquet",
                        columns=["date", "limit_up_count", "max_boards"])
    g = (m.group_by("date")
          .agg(pl.col("limit_up_count").max().alias("lu"), pl.col("max_boards").max().alias("mb"))
          .sort("date"))
    g = g.with_columns(pl.col("date").cast(pl.String).str.to_date("%Y-%m-%d").alias("d"))
    ser = g.filter(pl.col("d") >= pl.date(2018, 1, 1)).select(["d", "lu", "mb"])

    # 对齐到交易日轴，缺失前值填充
    axis = pl.DataFrame({"date": [__import__("datetime").date.fromisoformat(x) for x in dates]})
    a = axis.join(ser, left_on="date", right_on="d", how="left").sort("date")
    a = a.with_columns([pl.col(c).forward_fill().backward_fill().fill_null(0.0) for c in ("lu", "mb")])

    out = {}
    for c in ("lu", "mb"):
        v = a[c].to_numpy().astype(float)
        pct = np.full(len(v), np.nan)
        for i in range(len(v)):
            lo = max(0, i - 251)
            win = v[lo:i + 1] if i > 0 else v[:1]
            pct[i] = float((win <= v[i]).mean()) if len(win) else 0.5
        out[c] = pct
    return out


def pit_universe_mask(dates: np.ndarray, syms: np.ndarray) -> np.ndarray:
    """universe_pit 成分股 → (T, N) bool。用 snapshot_date <= date 的最近快照。"""
    u = pl.read_parquet(DATA / "universe_pit" / "constituents.parquet",
                        columns=["snapshot_date", "symbol"])
    u = u.with_columns(pl.col("snapshot_date").str.to_date("%Y%m%d").alias("snap"))
    snaps = (u.select("snap").unique().sort("snap")).to_series().to_list()
    sym_list = syms.tolist()
    si = {s: i for i, s in enumerate(sym_list)}
    dts = np.array([__import__("datetime").date.fromisoformat(x) for x in dates])
    snap_arr = np.array(snaps)
    idx = np.searchsorted(snap_arr, dts, side="right") - 1

    # 每个快照的成员集合
    snap_members: dict = {}
    for snap, grp in u.group_by("snap"):
        snap_members[snap[0]] = {si[s] for s in grp["symbol"].to_list() if s in si}

    mask = np.zeros((len(dates), len(syms)), dtype=bool)
    for i, k in enumerate(idx):
        if k >= 0:
            m = snap_members.get(snap_arr[k])
            if m:
                mask[i, list(m)] = True
    return mask


def pead_signal(pan_fin: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
                yoy_col: str = "net_income_yoy", window: int = 20) -> np.ndarray:
    """report_date 之后的 window 个交易日内，有效信号 = 该期 net_income_yoy 的横截面分位。

    因果：窗口从「report_date 之后的第一个交易日」开始（报告日在收盘后才可得）。
    """
    f = pl.read_parquet(DATA / "financials" / "metrics" / "part.parquet",
                        columns=["symbol", "period_end", "report_date", yoy_col])
    f = f.with_columns(pl.col("report_date").str.to_date("%Y-%m-%d").alias("rd"))
    # 不变量：同一格被多期覆盖时「最新一期胜出」——这依赖下面循环按 rd 升序执行。
    # polars.unique() **不保证输出顺序**（实测 H08 因此在 2.63/2.45/2.30% 间漂移），
    # 所以去重后必须显式 sort；否则结果不可复现。
    f = (f.sort(["symbol", "rd", "period_end"])
          .unique(subset=["symbol", "rd"], keep="last", maintain_order=True)
          .sort(["symbol", "rd"])
          .select(["symbol", "rd", yoy_col]))
    f = f.filter((pl.col("rd") >= pl.date(2018, 1, 1)) & pl.col(yoy_col).is_not_null())

    # 每个报告日在时间轴上的下一个交易日（严格 > rd）
    dts = np.array([__import__("datetime").date.fromisoformat(x) for x in dates])
    i0 = np.searchsorted(dts, f["rd"].to_numpy(), side="right")
    si = {s: i for i, s in enumerate(syms.tolist())}
    s_idx = np.array([si.get(s, -1) for s in f["symbol"].to_list()])
    v = f[yoy_col].to_numpy().astype(float)

    T, N = len(dates), len(syms)
    sig = np.full((T, N), np.nan)
    ok = (s_idx >= 0) & np.isfinite(v) & (i0 < T)
    for a, b, val in zip(i0[ok], s_idx[ok], v[ok]):
        lo = int(a)
        hi = min(int(a) + window, T)
        if lo < hi:
            # 同一格可能被多期覆盖：取最新一期（赋值覆盖即可）
            sig[lo:hi, int(b)] = val
    return sig


# ───────────────────── 主流程 ─────────────────────
def blend(a: np.ndarray, b: np.ndarray, wa: float = 0.5) -> np.ndarray:
    """按 pct rank 合成；**宇宙一致性**：a 为 NaN → 结果必须 NaN（不得被 b 扩宇宙）。

    历史 bug：旧实现在 a 为 NaN 时回退取 b，把 baseline 宇宙（每日 ~41 只）
    扩到 ~1249 只，导致 H01/H02 结果失真且权重不同的两条假设给出同值。
    由 tests/test_r34_external.py::test_blend_must_not_expand_universe 锁定。
    """
    ra, rb = pct_rank(a), pct_rank(b)
    ok = np.isfinite(ra)
    out = np.full(ra.shape, np.nan)
    both = ok & np.isfinite(rb)
    only_a = ok & ~np.isfinite(rb)
    out[both] = wa * ra[both] + (1 - wa) * rb[both]
    out[only_a] = ra[only_a]
    return out


def restrict_score(score: np.ndarray, universe: np.ndarray) -> np.ndarray:
    """把 score 限制在 universe 内（外面全部 NaN）。"""
    return np.where(universe, score, np.nan)


def main() -> int:
    base = load_base()
    ret, dates, syms = base["ret"], base["dates"], base["symbols"]
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]} | syms {N}", flush=True)

    pan = load_panel(dates, syms)
    fin = asof_financials(pan)
    print("财务 asof 完成，行数", fin.height, flush=True)

    close = mat_from_long(fin, dates, syms, "close")
    lfmv = mat_from_long(fin, dates, syms, "log_float_mv")
    mv = np.exp(lfmv)   # 比例尺度对横截面 rank 无影响

    def g(col: str) -> np.ndarray:
        return mat_from_long(fin, dates, syms, col)

    roe = g("roe"); gm = g("gross_margin"); nm = g("net_margin")
    ocr = g("operating_cash_to_revenue"); cr = g("current_ratio"); qr = g("quick_ratio")
    d2a = g("debt_to_asset_ratio"); rev_yoy = g("revenue_yoy"); ni_yoy = g("net_income_yoy")
    eps = g("basic_eps"); bps = g("bps"); cfo = g("net_operating_cash_flow")

    quality = np.nanmean(np.stack([
        pct_rank(roe), pct_rank(gm), pct_rank(nm), pct_rank(ocr),
        pct_rank(cr), pct_rank(-d2a)]), axis=0)
    value = np.nanmean(np.stack([
        pct_rank(eps / close), pct_rank(bps / close), pct_rank(cfo / mv)]), axis=0)
    growth = np.nanmean(np.stack([pct_rank(rev_yoy), pct_rank(ni_yoy)]), axis=0)
    safety = np.nanmean(np.stack([
        pct_rank(-d2a), pct_rank(cr), pct_rank(qr)]), axis=0)
    print("腿完成：quality/value/growth/safety", flush=True)

    base_score = base["score"]
    exp_dual = np.minimum(causal_ladder(base["breadth"], 0.65, 0.20),
                          causal_ladder(base["mom60"], 0.00, -0.10))

    # H06 主线闸门
    ml = mainline_series(dates)
    exp_ml = np.minimum(
        np.minimum(causal_ladder(ml["lu"], 0.65, 0.20), causal_ladder(ml["mb"], 0.65, 0.20)),
        exp_dual)
    print(f"H06 主线闸门暴露均值 {np.nanmean(exp_ml):.3f} vs 双闸门 {np.nanmean(exp_dual):.3f}", flush=True)

    # H07 PIT 宇宙
    pit_mask = pit_universe_mask(dates, syms)
    score_pit = np.where(pit_mask, base_score, np.nan)

    # H08 PEAD
    pead = pead_signal(fin, dates, syms)
    print(f"H08 PEAD 有效格 {int(np.isfinite(pead).sum())}", flush=True)

    # blend / restrict_score 已提升到模块级（供回归测试直接导入）

    cands = [
        {"name": "H01_quality_50", "desc": "质量腿 50/50 合成（0.5 价量 + 0.5 质量）",
         "score": blend(base_score, quality, 0.5), "exposure": exp_dual},
        {"name": "H02_quality_25", "desc": "质量腿 25/75 合成（0.75 价量 + 0.25 质量）",
         "score": blend(base_score, quality, 0.75), "exposure": exp_dual},
        {"name": "H03_value_leg", "desc": "价值腿 50/50 合成（EP/BM/CFO-MV）",
         "score": blend(base_score, value, 0.5), "exposure": exp_dual},
        {"name": "H04_growth_leg", "desc": "成长腿 50/50 合成（revenue_yoy / net_income_yoy）",
         "score": blend(base_score, growth, 0.5), "exposure": exp_dual},
        {"name": "H05_safety_leg", "desc": "财务安全腿 50/50 合成",
         "score": blend(base_score, safety, 0.5), "exposure": exp_dual},
        {"name": "H06_mainline_gate", "desc": "主线强度作择时闸门（不改选股）",
         "score": base_score, "exposure": exp_ml},
        {"name": "H07_pit_universe", "desc": "PIT 成分股宇宙（CSI300+CSI500 快照）",
         "score": score_pit, "exposure": exp_dual},
        {"name": "H08_pead", "desc": "PEAD 事件腿（report_date 后 20 交易日，top-30）",
         "score": pead, "exposure": exp_dual, "m_pos": 30},
        {"name": "H09_pure_financial", "desc": "纯财务打分（质量+价值+成长 等权，无价量）",
         "score": np.nanmean(np.stack([quality, value, growth]), axis=0), "exposure": exp_dual},
        {"name": "H10_three_legs", "desc": "三腿等权（1/3 价量 + 1/3 质量 + 1/3 价值）",
         "score": restrict_score(np.nanmean(np.stack([pct_rank(base_score), quality, value]), axis=0),
                           np.isfinite(base_score)),
         "exposure": exp_dual},
    ]

    data = {"ret": ret, "dates": dates}
    from r29_candidates import vol_matrix
    vol = vol_matrix(ret, 60)

    # 基线：同 R29 的 C00
    base_cand = {"name": "C00_baseline", "desc": "基线（同 R29 C00）",
                 "score": base_score, "exposure": exp_dual}
    base_res = run_candidate(base_cand, data, vol)
    print(f"C00 OOS {base_res['oos']['cagr']*100:.2f}% / MDD {base_res['oos']['mdd']*100:.2f}% "
          f"/ Calmar {base_res['oos']['calmar']:.3f}", flush=True)

    results = []
    for c in cands:
        r = run_candidate(c, data, vol)
        results.append(r)
        print(f"{r['name']:20s} OOS CAGR {r['oos']['cagr']*100:7.2f}% "
              f"MDD {r['oos']['mdd']*100:7.2f}% Calmar {r['oos']['calmar']:6.3f}", flush=True)

    # ── 多重比较：n_trials = 10（预注册） ──
    n_trials = len(results)
    pvals = []
    for r in results:
        _, p = tstat(r["oos_daily_mean"] - base_res["oos_daily_mean"])
        pvals.append(p)
    sig_bh = bh_fdr(pvals, q=0.10)

    for r, p, s in zip(results, pvals, sig_bh):
        r["vs_base_oos_p"] = float(p)
        r["sig_bh_q0.10"] = bool(s)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)

    payload = {
        "prereg": "hermes_bridge/PREREG_EXTERNAL_DATA_R34.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD,
                     "baseline": "C00 (同 R29)"},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r34_external_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r34_external_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
