#!/usr/bin/env python
# ruff: noqa: B905, N806, RUF059
"""R37 业绩预告路线：按 PREREG_FORECAST_R37.md 跑 H01–H10。

数据：data/research/r37_forecast/part.parquet（6,288 行 / 587 只 / 16 列）
口径：ann_date 因果对齐（searchsorted side="left"：公告当天起生效）
判据：预注册冻结，N=10，BH-FDR q=0.10，DSR(n_trials=10)，OOS Calmar ≥13.30，MDD ≥−6.02%

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r37_forecast_lab.py
输出：hermes_bridge/out/r37_forecast_results.json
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
    vol_matrix,
)
from r34_external_lab import mat_from_long, pct_rank  # noqa: E402
from r35_valuation_lab import blend, nanmean_stack, restrict  # noqa: E402
from r36_express_lab import event_mat, event_window_mat  # noqa: E402

# PREREG §3 写死的类型序数（不得事后调整）
TYPE_SCORE = {
    "预增": 3, "扭亏": 3, "略增": 2, "续盈": 1, "减亏": 1, "不确定": 0,
    "略减": -1, "预减": -2, "增亏": -2, "首亏": -3, "续亏": -3,
}


def revision_events(fc: pl.DataFrame) -> pl.DataFrame:
    """预告修正方向：同一 (symbol, end_date_d) 的最新 pc_mid − 首次 pc_mid。

    只在同一 (symbol, end_date_d) 有 ≥2 个 ann_date 时定义（否则无法定义修正）。
    事件时点取该组最晚的 ann_date_d。
    """
    return (fc.group_by(["symbol", "end_date_d"])
              .agg(pl.col("pc_mid").sort_by("ann_date_d").first().alias("pc_first"),
                   pl.col("pc_mid").sort_by("ann_date_d").last().alias("pc_last"),
                   pl.col("ann_date_d").max().alias("ann_date_d"),
                   pl.len().alias("n"))
              .filter((pl.col("n") >= 2) & pl.col("pc_last").is_not_null()
                      & pl.col("pc_first").is_not_null())
              .with_columns((pl.col("pc_last") - pl.col("pc_first")).alias("rev"))
              .sort(["symbol", "ann_date_d"]))


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    fc = pl.read_parquet(DATA / "research" / "r37_forecast" / "part.parquet")
    fc = fc.with_columns(
        ((pl.col("p_change_min") + pl.col("p_change_max")) / 2.0).alias("pc_mid"),
        ((pl.col("net_profit_min") + pl.col("net_profit_max")) / 2.0).alias("np_mid"),
        pl.col("type").replace_strict(TYPE_SCORE, default=None).alias("type_score"),
    ).sort(["symbol", "ann_date_d", "end_date_d"])
    fc = fc.unique(subset=["symbol", "ann_date_d"], keep="last")   # 同日多条取 end_date 最大
    print(f"forecast rows={fc.height} | pc_mid 非空 {fc['pc_mid'].is_not_null().sum()}", flush=True)

    # 预告修正方向：同一 (symbol, end_date_d) 的最新 − 首次
    g = revision_events(fc)
    print(f"修正样本 rows={g.height} | 涉及标的 {g['symbol'].n_unique()}", flush=True)

    pc_m = event_mat(fc, dates, syms, "pc_mid")
    ts_m = event_mat(fc, dates, syms, "type_score")
    np_m = event_mat(fc, dates, syms, "np_mid")
    rev_m = event_mat(g, dates, syms, "rev")
    pc_win = event_window_mat(fc, dates, syms, "pc_mid", window=20)

    # 预告净利 / 流通市值
    db = pl.concat([pl.read_parquet(DATA / "research" / "r35_daily_basic" / f"year={y}.parquet",
                                    columns=["symbol", "date", "close", "circ_mv"])
                    for y in range(2019, 2027)])
    cmv = mat_from_long(db, dates, syms, "circ_mv")
    np_to_mv = np.where(np.isfinite(np_m) & np.isfinite(cmv) & (cmv > 0), np_m / cmv, np.nan)

    # 估值腿（复用 R35 口径：EP/BP/SP 等权分）
    db2 = pl.concat([pl.read_parquet(DATA / "research" / "r35_daily_basic" / f"year={y}.parquet",
                                     columns=["symbol", "date", "pe_ttm", "pb", "ps_ttm"])
                     for y in range(2019, 2027)])
    pe2 = mat_from_long(db2, dates, syms, "pe_ttm")
    ep = np.where(np.isfinite(pe2) & (pe2 > 0), 1.0 / np.maximum(pe2, 1e-9), np.nan)
    bp_raw = mat_from_long(db2, dates, syms, "pb")
    bp = np.where(np.isfinite(bp_raw) & (bp_raw > 0), 1.0 / np.maximum(bp_raw, 1e-9), np.nan)
    sp_raw = mat_from_long(db2, dates, syms, "ps_ttm")
    sp = np.where(np.isfinite(sp_raw) & (sp_raw > 0), 1.0 / np.maximum(sp_raw, 1e-9), np.nan)
    val = nanmean_stack([pct_rank(ep), pct_rank(bp), pct_rank(sp)])

    print("覆盖 %:", {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in
                       [("pc_mid", pc_m), ("type_score", ts_m), ("np_to_mv", np_to_mv),
                        ("rev", rev_m), ("val", val)]}, flush=True)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    base_rank = pct_rank(base_score)
    uni = np.isfinite(base_rank)

    cands = [
        {"name": "H01_pcmid_50", "desc": "预告幅度腿 50/50",
         "score": blend(base_score, pc_m, 0.5), "exposure": exp_dual},
        {"name": "H02_pcmid_25", "desc": "预告幅度腿 25/75",
         "score": blend(base_score, pc_m, 0.75), "exposure": exp_dual},
        {"name": "H03_type_50", "desc": "预告类型腿 50/50",
         "score": blend(base_score, ts_m, 0.5), "exposure": exp_dual},
        {"name": "H04_drift_pc", "desc": "预告事件漂移 top-30（20 日窗口）",
         "score": pc_win, "exposure": exp_dual, "m_pos": 30},
        {"name": "H05_pure_pc", "desc": "纯预告幅度（无价量）", "score": pc_m, "exposure": exp_dual},
        {"name": "H06_pure_type", "desc": "纯预告类型（无价量）", "score": ts_m, "exposure": exp_dual},
        {"name": "H07_nptomv_50", "desc": "预告净利/市值 50/50",
         "score": blend(base_score, np_to_mv, 0.5), "exposure": exp_dual},
        {"name": "H08_three_pc_type", "desc": "三腿 价量+幅度+类型",
         "score": restrict(nanmean_stack([base_rank, pct_rank(pc_m), pct_rank(ts_m)]), uni),
         "exposure": exp_dual},
        {"name": "H09_pc_val", "desc": "预告+估值（无价量）",
         "score": blend(pc_m, val, 0.5), "exposure": exp_dual},
        {"name": "H10_rev_50", "desc": "预告修正方向 50/50",
         "score": blend(base_score, rev_m, 0.5), "exposure": exp_dual},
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
        print(f"{r['name']:20s} OOS CAGR {r['oos']['cagr']*100:7.2f}% "
              f"MDD {r['oos']['mdd']*100:7.2f}% Calmar {r['oos']['calmar']:6.3f}", flush=True)

    n_trials = len(results)
    pvals = [tstat(r["oos_daily_mean"] - base_res["oos_daily_mean"])[1] for r in results]
    sig_bh = bh_fdr(pvals, q=0.10)
    for r, p, s in zip(results, pvals, sig_bh):
        r["vs_base_oos_p"] = float(p)
        r["sig_bh_q0.10"] = bool(s)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)

    payload = {
        "prereg": "hermes_bridge/PREREG_FORECAST_R37.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "data": {"forecast_rows": fc.height, "rev_rows": g.height,
                 "coverage": {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in
                              [("pc_mid", pc_m), ("type_score", ts_m),
                               ("np_to_mv", np_to_mv), ("rev", rev_m)]}},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r37_forecast_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r37_forecast_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
