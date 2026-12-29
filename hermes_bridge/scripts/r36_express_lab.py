#!/usr/bin/env python
# ruff: noqa: B905, N806
"""R36 业绩快报路线：按 PREREG_EXPRESS_R36.md 跑 H01–H10。

数据：data/research/r36_express/part.parquet（Tushare express，14,222 行，36 期）
口径：ann_date 因果对齐（searchsorted side="left"：ann_date 当天起生效）；
      yoy_net_profit = 去年同期修正后净利润 → ni_yoy = n_income / yoy_net_profit - 1
判据：预注册冻结，N=10，BH-FDR q=0.10，DSR(n_trials=10)，OOS Calmar ≥13.30，MDD ≥−6.02%

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r36_express_lab.py
输出：hermes_bridge/out/r36_express_results.json
"""
from __future__ import annotations

import datetime as _dt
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
    vol_matrix,
)
from r34_external_lab import mat_from_long, pct_rank  # noqa: E402
from r35_valuation_lab import blend, nanmean_stack, restrict  # noqa: E402


def event_mat(df: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
              col: str, date_col: str = "ann_date_d") -> np.ndarray:
    """按 ann_date 因果对齐成 (T, N) 矩阵：ann_date 当天起生效，直到下一条。

    对每个 symbol 取其事件序列，用 searchsorted(side="left") 把 ann_date
    映射到交易日轴，再在两个事件之间填值（最后一个事件填到末尾）。
    """
    dts = np.array([_dt.date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}
    T, N = len(dates), len(syms)
    M = np.full((T, N), np.nan)
    sub = df.drop_nulls(subset=[col]).sort(["symbol", date_col])
    for key, grp in sub.group_by(["symbol"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        ann = grp[date_col].to_numpy()
        v = grp[col].to_numpy().astype(float)
        idx = np.searchsorted(dts, ann, side="left")
        for k in range(len(idx)):
            lo = int(idx[k])
            hi = int(idx[k + 1]) if k + 1 < len(idx) else T
            if lo < T:
                M[max(lo, 0):hi, i] = v[k]
    return M


def event_window_mat(df: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
                     col: str, window: int = 20,
                     date_col: str = "ann_date_d") -> np.ndarray:
    """事件窗口信号：只在 ann_date 起 window 个交易日内有效，其余 NaN。

    （PREREG §3 H06/H07 要求「ann_date 后 20 个交易日内」；
    event_mat 是 asof 持续到下一份快报，不是窗口。）
    """
    dts = np.array([_dt.date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}
    T, N = len(dates), len(syms)
    M = np.full((T, N), np.nan)
    sub = df.drop_nulls(subset=[col]).sort(["symbol", date_col])
    for key, grp in sub.group_by(["symbol"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        ann = grp[date_col].to_numpy()
        v = grp[col].to_numpy().astype(float)
        idx = np.searchsorted(dts, ann, side="left")
        for k in range(len(idx)):
            lo = int(idx[k])
            hi = min(int(idx[k]) + window, T)
            if lo < T and lo < hi:
                M[lo:hi, i] = v[k]
    return M


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    ex = pl.read_parquet(DATA / "research" / "r36_express" / "part.parquet")
    ex = ex.with_columns(
        pl.when(pl.col("n_income").is_not_null() & pl.col("yoy_net_profit").is_not_null()
                & (pl.col("yoy_net_profit") > 0))
          .then(pl.col("n_income") / pl.col("yoy_net_profit") - 1.0)
          .otherwise(None).alias("ni_yoy")
    )
    print(f"express rows={ex.height} | ni_yoy 非空 {ex['ni_yoy'].is_not_null().sum()}", flush=True)

    roe_m = event_mat(ex, dates, syms, "diluted_roe")
    yoy_m = event_mat(ex, dates, syms, "ni_yoy")
    eps_m = event_mat(ex, dates, syms, "diluted_eps")

    # 加速度：ni_yoy − 上一期（按 end_date_d 排序）ni_yoy
    ex2 = ex.sort(["symbol", "end_date_d", "ann_date_d"])
    ex2 = ex2.with_columns(pl.col("ni_yoy").shift(1).over("symbol").alias("prev_ni_yoy"))
    ex2 = ex2.with_columns((pl.col("ni_yoy") - pl.col("prev_ni_yoy")).alias("accel"))
    accel_m = event_mat(ex2, dates, syms, "accel")

    # EP 用 daily_basic 的 close
    lk = pl.concat([pl.read_parquet(DATA / "research" / "r35_daily_basic" / f"year={y}.parquet",
                                    columns=["symbol", "date", "close"]) for y in range(2019, 2027)])
    close = mat_from_long(lk, dates, syms, "close")
    ep_q = np.where(np.isfinite(eps_m) & np.isfinite(close) & (close > 0), eps_m / close, np.nan)

    print("覆盖 %:", {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in
                       [("roe", roe_m), ("ni_yoy", yoy_m), ("eps", eps_m), ("accel", accel_m)]}, flush=True)

    expq = nanmean_stack([pct_rank(yoy_m), pct_rank(roe_m)])
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    base_rank = pct_rank(base_score)
    uni = np.isfinite(base_rank)

    yoy_win = event_window_mat(ex, dates, syms, "ni_yoy", window=20)
    roe_win = event_window_mat(ex, dates, syms, "diluted_roe", window=20)

    cands = [
        {"name": "H01_expq_50", "desc": "快报质量腿 50/50", "score": blend(base_score, expq, 0.5), "exposure": exp_dual},
        {"name": "H02_expq_25", "desc": "快报质量腿 25/75", "score": blend(base_score, expq, 0.75), "exposure": exp_dual},
        {"name": "H03_roe_50", "desc": "快报 ROE 腿 50/50", "score": blend(base_score, roe_m, 0.5), "exposure": exp_dual},
        {"name": "H04_niyoy_50", "desc": "快报净利同比腿 50/50", "score": blend(base_score, yoy_m, 0.5), "exposure": exp_dual},
        {"name": "H05_epq_50", "desc": "快报 EP 腿 50/50", "score": blend(base_score, ep_q, 0.5), "exposure": exp_dual},
        {"name": "H06_drift_niyoy", "desc": "快报事件漂移（净利同比）top-30",
         "score": yoy_win, "exposure": exp_dual, "m_pos": 30},
        {"name": "H07_drift_roe", "desc": "快报事件漂移（ROE）top-30",
         "score": roe_win, "exposure": exp_dual, "m_pos": 30},
        {"name": "H08_pure_expq", "desc": "纯快报打分（无价量）", "score": expq, "exposure": exp_dual},
        {"name": "H09_three_roe_yoy", "desc": "三腿等权 价量+ROE+净利同比",
         "score": restrict(nanmean_stack([base_rank, pct_rank(roe_m), pct_rank(yoy_m)]), uni),
         "exposure": exp_dual},
        {"name": "H10_accel_50", "desc": "快报加速度 50/50", "score": blend(base_score, accel_m, 0.5), "exposure": exp_dual},
    ]

    data = {"ret": ret, "dates": dates}
    vol = vol_matrix(ret, 60)
    base_res = run_candidate({"name": "C00_baseline", "desc": "基线（同 R29 C00）",
                              "score": base_score, "exposure": exp_dual}, data, vol)
    print(f"C00 OOS {base_res['oos']['cagr']*100:.2f}% / MDD {base_res['oos']['mdd']*100:.2f}% "
          f"/ Calmar {base_res['oos']['calmar']:.3f}", flush=True)

    results = []
    for c in cands:
        r = run_candidate(c, data, vol)
        results.append(r)
        print(f"{r['name']:22s} OOS CAGR {r['oos']['cagr']*100:7.2f}% "
              f"MDD {r['oos']['mdd']*100:7.2f}% Calmar {r['oos']['calmar']:6.3f}", flush=True)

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
        "prereg": "hermes_bridge/PREREG_EXPRESS_R36.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r36_express_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r36_express_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
