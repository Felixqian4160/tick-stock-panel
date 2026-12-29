#!/usr/bin/env python
# ruff: noqa: B905, N803, N806, RUF059
"""R38 行为数据路线：按 PREREG_BEHAVIORAL_R38.md 跑 H01–H10。

数据：data/research/r38_behavioral/part.parquet（龙虎榜 / 机构席位 / 两融 / 大宗交易）
口径：
  - 全部按 trade_date 当日收盘后可得；收益 t+1 起（同 R29）
  - 龙虎榜 net_rate 单位 = %（实测 −47.83 ~ +30.35，中位 0.515）
  - 两融变化率 = rzye[t] / rzye[t−20] − 1（交易日轴，缺失不插值）
  - 大宗折价 = 成交加权均价 / 当日收盘 − 1
判据：预注册冻结，N=10，BH-FDR q=0.10，DSR(n_trials=10)，OOS Calmar ≥13.30，MDD ≥−6.02%

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r38_behavioral_lab.py
输出：hermes_bridge/out/r38_behavioral_results.json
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


def lag_mat(M: np.ndarray, n: int) -> np.ndarray:
    """沿交易日轴滞后 n 步（NaN 不插值）：lag_mat(M,20)[t] = M[t-20]。"""
    out = np.full_like(M, np.nan)
    if n < M.shape[0]:
        out[n:] = M[: M.shape[0] - n]
    return out


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    p = DATA / "research" / "r38_behavioral" / "part.parquet"
    if not p.is_file():
        print(f"缺 {p}：先跑 r38_fetch_behavioral.py")
        return 1
    beh = pl.read_parquet(p).with_columns(pl.col("date").cast(pl.String))
    print(f"behavioral rows={beh.height} cols={len(beh.columns)}", flush=True)
    print("  列:", list(beh.columns), flush=True)

    # ── 行为量 → 矩阵 ────────────────────────────────
    lhb_rate = mat_from_long(beh, dates, syms, "lhb_net_rate")
    inst_net = mat_from_long(beh, dates, syms, "inst_net")
    mg_rzye = mat_from_long(beh, dates, syms, "mg_rzye")
    mg_rzmre = mat_from_long(beh, dates, syms, "mg_rzmre")
    blk_vwap = mat_from_long(beh, dates, syms, "blk_vwap")
    blk_amount = mat_from_long(beh, dates, syms, "blk_amount")

    # 价量基础列（用于分母与折价）
    fv_cols = ["symbol", "date", "close", "amount"]
    fv = pl.concat([pl.read_parquet(DATA / "factor_values" / f"{y}.parquet", columns=fv_cols)
                    for y in range(2019, 2027)])
    close = mat_from_long(fv.with_columns(pl.col("date").cast(pl.String)), dates, syms, "close")
    amount = mat_from_long(fv.with_columns(pl.col("date").cast(pl.String)), dates, syms, "amount")

    # 流通市值（用 R35 daily_basic 的 circ_mv）
    db = pl.concat([pl.read_parquet(DATA / "research" / "r35_daily_basic" / f"year={y}.parquet",
                                    columns=["symbol", "date", "circ_mv"])
                    for y in range(2019, 2027)]).with_columns(pl.col("date").cast(pl.String))
    circ_mv = mat_from_long(db, dates, syms, "circ_mv")

    # ── 派生量 ──────────────────────────────────────
    inst_net_rate = np.where(np.isfinite(inst_net) & np.isfinite(amount) & (amount > 0),
                             inst_net / amount, np.nan)
    mg_prev = lag_mat(mg_rzye, 20)
    mg_chg20 = np.where(np.isfinite(mg_rzye) & np.isfinite(mg_prev) & (mg_prev > 0),
                        mg_rzye / mg_prev - 1.0, np.nan)
    mg_buy_share = np.where(np.isfinite(mg_rzmre) & np.isfinite(amount) & (amount > 0),
                            mg_rzmre / amount, np.nan)
    blk_disc = np.where(np.isfinite(blk_vwap) & np.isfinite(close) & (close > 0),
                        blk_vwap / close - 1.0, np.nan)
    blk_amt_share = np.where(np.isfinite(blk_amount) & np.isfinite(circ_mv) & (circ_mv > 0),
                             blk_amount / circ_mv, np.nan)

    print("覆盖 %:", {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in
                       [("lhb_rate", lhb_rate), ("inst_net_rate", inst_net_rate),
                        ("mg_chg20", mg_chg20), ("mg_buy_share", mg_buy_share),
                        ("blk_disc", blk_disc), ("blk_amt_share", blk_amt_share)]}, flush=True)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    base_rank = pct_rank(base_score)
    uni = np.isfinite(base_rank)

    # H02：龙虎榜事件 —— 当日上榜者中 net_rate 分位 top-30，事件后 20 交易日有效
    lhb_win = np.full_like(lhb_rate, np.nan)
    rk = pct_rank(lhb_rate)
    for t in range(T):
        m = np.isfinite(rk[t])
        if not m.any():
            continue
        v = np.where(m, rk[t], -np.inf)
        k = min(30, int(m.sum()))
        sel = np.argsort(-v)[:k]
        lhb_win[t, sel[m[sel]]] = 1.0
    # 事件窗口：把 1.0 向后延续 20 个交易日
    lhb_evt = np.full_like(lhb_win, np.nan)
    for n in range(20):
        sh = lag_mat(lhb_win, n) if n else lhb_win
        lhb_evt = np.where(np.isfinite(sh), 1.0, lhb_evt)
    lhb_evt = np.where(np.isfinite(lhb_evt), 1.0, np.nan)

    cands = [
        {"name": "H01_lhb_rate_50", "desc": "龙虎榜净买入率 50/50",
         "score": blend(base_score, lhb_rate, 0.5), "exposure": exp_dual},
        {"name": "H02_lhb_event", "desc": "龙虎榜事件 top-30（20 日窗口）",
         "score": lhb_evt, "exposure": exp_dual, "m_pos": 30},
        {"name": "H03_inst_net_50", "desc": "机构席位净买入 50/50",
         "score": blend(base_score, inst_net, 0.5), "exposure": exp_dual},
        {"name": "H04_inst_rate_50", "desc": "机构席位净买入率 50/50",
         "score": blend(base_score, inst_net_rate, 0.5), "exposure": exp_dual},
        {"name": "H05_mg_chg20_50", "desc": "两融余额 20 日变化 50/50",
         "score": blend(base_score, mg_chg20, 0.5), "exposure": exp_dual},
        {"name": "H06_mg_buy_50", "desc": "融资买入占比 50/50",
         "score": blend(base_score, mg_buy_share, 0.5), "exposure": exp_dual},
        {"name": "H07_pure_mg", "desc": "纯两融变化（无价量）", "score": mg_chg20,
         "exposure": exp_dual},
        {"name": "H08_blk_disc_50", "desc": "大宗折价率 50/50（折价越大分越低）",
         "score": blend(base_score, -blk_disc, 0.5), "exposure": exp_dual},
        {"name": "H09_blk_amt_50", "desc": "大宗金额占市值 50/50",
         "score": blend(base_score, blk_amt_share, 0.5), "exposure": exp_dual},
        {"name": "H10_three", "desc": "三腿 价量+机构净买入率+两融变化",
         "score": restrict(nanmean_stack([base_rank, pct_rank(inst_net_rate),
                                          pct_rank(mg_chg20)]), uni),
         "exposure": exp_dual},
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
    pvals = [tstat(r["oos_daily_mean"] - base_res["oos_daily_mean"])[1] for r in results]
    sig_bh = bh_fdr(pvals, q=0.10)
    for r, pv, s in zip(results, pvals, sig_bh):
        r["vs_base_oos_p"] = float(pv)
        r["sig_bh_q0.10"] = bool(s)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)

    payload = {
        "prereg": "hermes_bridge/PREREG_BEHAVIORAL_R38.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "data": {"behavioral_rows": beh.height,
                 "coverage": {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in
                              [("lhb_rate", lhb_rate), ("inst_net_rate", inst_net_rate),
                               ("mg_chg20", mg_chg20), ("mg_buy_share", mg_buy_share),
                               ("blk_disc", blk_disc), ("blk_amt_share", blk_amt_share)]}},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(pv <= 0.05 for pv in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r38_behavioral_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r38_behavioral_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
