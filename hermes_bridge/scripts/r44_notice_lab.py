#!/usr/bin/env python
# ruff: noqa: B905, N806, N812
"""R44 方向 B：公告事件。按 PREREG_NOTICE_R44.md 跑 H01–H10。

数据：data/research/r44_notice/year=*.parquet（akshare stock_notice_report，全历史可回填）
基础分：C20 = R41·H01（u0_rank − log_float_mv_rank），Calmar 2.0744 / MDD −6.3483%

★ 主判据（修正 R43 的漏洞）：**vs C20 的配对检验**
  R43 只写「BH-FDR q=0.10」未写基准 → vs-C00 的 10/10「显著」是共享基础分假象。
  本脚本同时输出两个基准，但只有 vs-C20 决定「事件腿是否有效」。

不变量 I1–I7 见预注册 §6，由 tests/test_r44_notice.py 锁定。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r44_notice_lab.py
输出：hermes_bridge/out/r44_notice_results.json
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

import r29_candidates as R29  # noqa: E402
from r29_candidates import (  # noqa: E402
    HOLD,
    IS_RANGE,
    M_POS,
    OFFSETS,
    OOS_RANGE,
    bh_fdr,
    causal_ladder,
    deflated_sharpe,
    run_candidate,
    tstat,
    vol_matrix,
)
from r34_external_lab import pct_rank  # noqa: E402
from r35_valuation_lab import restrict  # noqa: E402
from r40_neutral_lab import ind_demean  # noqa: E402
from r41_fullu_lab import diag_of, load_log_float_mv, run_with_cost, turnover  # noqa: E402
from r42_swlab import build_sw_industry  # noqa: E402
from r43_event_lab import (  # noqa: E402
    BOOST,
    LAG,
    W_EVENT,
    apply_event,
    window_any,
)

BASE_COST = R29.COST_RATE

# ── §2 冻结的 ntype 分组（精确匹配，I5） ──────────────────
G_REDUCE = {"股东/实际控制人股份减持"}
G_INCREASE = {"股东/实际控制人股份增持"}
G_PLEDGE = {"股份质押、冻结"}
G_INQUIRY = {"问询函", "关注函", "重组问询函", "年报问询函", "半年报问询函",
             "上交所股票监管关注", "深交所股票监管函", "上交所股票监管工作函", "警示函公告"}
G_PUNISH = {"处罚", "违法违规", "上交所股票通报批评", "深交所股票通报批评",
            "重大事故损失", "资金占用"}
G_REPORT = {"业绩预告", "业绩快报"}
G_BUYBACK = {"回购进展情况", "回购实施公告", "回购预案", "回购报告书", "回购方案修订"}
G_CONTRACT = {"重大合同", "签订协议", "对外项目投资"}
G_NEG_ALL = G_REDUCE | G_PLEDGE | G_INQUIRY | G_PUNISH

# §4 标题关键词（I7：正负双向都测）
KW_POS = ("预增", "增长", "上升", "扭亏", "盈利")
KW_NEG = ("预减", "下降", "亏损", "首亏", "续亏", "下滑")


def build_notice_matrices(dates: np.ndarray, syms: np.ndarray):
    """返回 (事件矩阵 dict, 统计)。事件矩阵形状 (T,N)，True 表示当日有该事件。

    I2：事件日一律取 `notice_date`（披露口径），**不用 `query_date`**（抓取口径）。
    """
    files = sorted((DATA / "research" / "r44_notice").glob("year=*.parquet"))
    if not files:
        raise FileNotFoundError("缺 data/research/r44_notice/year=*.parquet：先跑 r44_fetch_notice.py")
    df = pl.concat([pl.read_parquet(f, columns=["symbol", "ntype", "title", "notice_date"])
                    for f in files])
    print(f"公告 {df.height} 行 | {len(files)} 个年度文件", flush=True)

    ti = {d: i for i, d in enumerate(dates.tolist())}
    si = {s: i for i, s in enumerate(syms.tolist())}
    T, N = len(dates), len(syms)

    names = ["reduce", "increase", "pledge", "inquiry", "punish",
             "report_pos", "report_neg", "buyback", "contract", "neg_all"]
    M = {k: np.zeros((T, N), dtype=bool) for k in names}
    miss_date = 0
    used = 0

    nt = df["ntype"].to_list()
    tl = df["title"].to_list()
    nd = df["notice_date"].to_list()
    sy = df["symbol"].to_list()
    for k in range(len(nt)):
        t = ti.get(str(nd[k])[:10])
        j = si.get(sy[k])
        if t is None or j is None:
            miss_date += 1
            continue
        used += 1
        typ = str(nt[k])
        ttl = str(tl[k] or "")
        if typ in G_REDUCE:
            M["reduce"][t, j] = True
        if typ in G_INCREASE:
            M["increase"][t, j] = True
        if typ in G_PLEDGE:
            M["pledge"][t, j] = True
        if typ in G_INQUIRY:
            M["inquiry"][t, j] = True
        if typ in G_PUNISH:
            M["punish"][t, j] = True
        if typ in G_BUYBACK:
            M["buyback"][t, j] = True
        if typ in G_CONTRACT:
            M["contract"][t, j] = True
        if typ in G_REPORT:
            if any(w in ttl for w in KW_POS):
                M["report_pos"][t, j] = True
            if any(w in ttl for w in KW_NEG):
                M["report_neg"][t, j] = True
        if typ in G_NEG_ALL:
            M["neg_all"][t, j] = True

    stats = {
        "rows_total": int(df.height), "rows_used": used, "rows_dropped_date": miss_date,
        "n_ntype": int(df["ntype"].n_unique()),
        "event_cells": {k: int(v.sum()) for k, v in M.items()},
        "event_pct": {k: round(float(v.mean() * 100), 3) for k, v in M.items()},
        "files": [f.name for f in files],
    }
    return M, stats


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    u0_score = np.load(OUT / "_score_icw_w20_u0.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    M, mstats = build_notice_matrices(dates, syms)
    print(f"事件格数: {mstats['event_cells']}", flush=True)
    print(f"覆盖率%: {mstats['event_pct']}", flush=True)

    logmv = load_log_float_mv(dates, syms)
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    u0_rank = pct_rank(u0_score)
    mv_rank = pct_rank(logmv)
    c20_score = restrict(u0_rank - mv_rank, np.isfinite(u0_rank) & np.isfinite(mv_rank))
    ind, ist = build_sw_industry(dates, syms)
    c42_score = restrict(ind_demean(c20_score, ind, int(ist["n_industry"]), 3),
                         np.isfinite(c20_score))
    print(f"C20 覆盖 {np.isfinite(c20_score).mean()*100:.2f}%", flush=True)

    # I1：lag=1 的窗口掩码
    w = {k: window_any(v, w=W_EVENT, lag=LAG) for k, v in M.items()}
    print(f"窗口命中%: { {k: round(float(v.mean()*100), 2) for k, v in w.items()} }", flush=True)

    data = {"ret": ret, "dates": dates}

    c00 = run_candidate({"name": "C00_baseline", "desc": "基线 u150",
                         "score": base_score, "exposure": exp_dual}, data, vol)
    c20 = run_candidate({"name": "C20_u0_size", "desc": "R41·H01（u0+规模中性）",
                         "score": c20_score, "exposure": exp_dual}, data, vol)
    c42r = run_candidate({"name": "C42_r42_h01", "desc": "R42·H01（+SW L1 行业）",
                          "score": c42_score, "exposure": exp_dual}, data, vol)
    # I6：空事件对照
    empty = np.zeros((T, N), dtype=bool)
    c22 = run_candidate({"name": "C22_empty_events", "desc": "空事件对照（应等于 C20）",
                         "score": apply_event(c20_score, empty, empty),
                         "exposure": exp_dual}, data, vol)
    for nm, r in (("C00", c00), ("C20", c20), ("C42", c42r), ("C22", c22)):
        print(f"{nm:4s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f}", flush=True)
    print(f"I6 空事件对照 |C22−C20| = "
          f"{abs(c22['oos']['calmar']-c20['oos']['calmar']):.2e}", flush=True)

    cands = [
        {"name": "H01_reduce_veto", "desc": "减持否决",
         "score": apply_event(c20_score, None, w["reduce"]), "exposure": exp_dual},
        {"name": "H02_increase_boost", "desc": "增持加分",
         "score": apply_event(c20_score, w["increase"], None), "exposure": exp_dual},
        {"name": "H03_pledge_veto", "desc": "质押冻结否决",
         "score": apply_event(c20_score, None, w["pledge"]), "exposure": exp_dual},
        {"name": "H04_inquiry_veto", "desc": "问询监管否决",
         "score": apply_event(c20_score, None, w["inquiry"]), "exposure": exp_dual},
        {"name": "H05_punish_veto", "desc": "处罚违规否决",
         "score": apply_event(c20_score, None, w["punish"]), "exposure": exp_dual},
        {"name": "H06_report_pos_boost", "desc": "业绩预告正向加分",
         "score": apply_event(c20_score, w["report_pos"], None), "exposure": exp_dual},
        {"name": "H07_report_neg_veto", "desc": "业绩预告负向否决",
         "score": apply_event(c20_score, None, w["report_neg"]), "exposure": exp_dual},
        {"name": "H08_buyback_boost", "desc": "回购加分",
         "score": apply_event(c20_score, w["buyback"], None), "exposure": exp_dual},
        {"name": "H09_contract_boost", "desc": "重大合同加分",
         "score": apply_event(c20_score, w["contract"], None), "exposure": exp_dual},
        {"name": "H10_neg_union_veto", "desc": "负向并集否决",
         "score": apply_event(c20_score, None, w["neg_all"]), "exposure": exp_dual},
    ]

    results = []
    for c in cands:
        r = run_with_cost(c, data, vol, 1.0)
        r["diag"] = diag_of(c["score"])
        tno, tann = turnover(c["score"], OFFSETS[0], HOLD, M_POS)
        r["turnover_pct"] = float(tno)
        r["annual_turnover"] = float(tann)
        for mult in (1.0, 2.0, 4.0):
            rr = run_with_cost(c, data, vol, mult)
            r.setdefault("cost_calmar", {})[f"x{mult:g}"] = float(rr["oos"]["calmar"])
        r["delta_vs_C20"] = float(r["oos"]["calmar"] - c20["oos"]["calmar"])
        r["pool_collapsed"] = bool(r["diag"]["cand_per_day_median"] < 50)
        r["cost_viable"] = bool(r["cost_calmar"]["x4"] >= 1.0)
        results.append(r)
        print(f"{r['name']:22s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f} | ΔC20 {r['delta_vs_C20']:+6.3f} "
              f"| 换手 {tno*100:5.1f}% | C×4 {r['cost_calmar']['x4']:6.3f} "
              f"| 候选 {r['diag']['cand_per_day_median']:4d}", flush=True)

    n_trials = len(results)
    # ★ 双基准：主判据 = vs C20（配对），参考 = vs C00
    pv_c00 = [tstat(r["oos_daily_mean"] - c00["oos_daily_mean"])[1] for r in results]
    pv_c20 = [tstat(r["oos_daily_mean"] - c20["oos_daily_mean"])[1] for r in results]
    sig_c00 = bh_fdr(pv_c00, q=0.10)
    sig_c20 = bh_fdr(pv_c20, q=0.10)
    for r, p0, s0, p2, s2 in zip(results, pv_c00, sig_c00, pv_c20, sig_c20):
        r["vs_base_oos_p"] = float(p0)
        r["sig_bh_q0.10"] = bool(s0)              # 仅参考（R43 已证为假象来源）
        r["vs_C20_oos_p"] = float(p2)
        r["sig_vs_C20_bh_q0.10"] = bool(s2)        # ★ 主判据
        r["primary_effective"] = bool(s2 and r["delta_vs_C20"] > 0)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)
        d_c = r["oos"]["cagr"] - c00["oos"]["cagr"]
        d_m = abs(r["oos"]["mdd"]) - abs(c00["oos"]["mdd"])
        r["pareto"] = {"d_cagr_pp": float(d_c * 100), "d_mdd_pp": float(d_m * 100),
                       "mdd_improved": bool(d_m < 0),
                       "pure_diversification": bool(d_m < 0 and d_c < -0.005)}

    payload = {
        "prereg": "hermes_bridge/PREREG_NOTICE_R44.md", "prereg_commit": "0a69d0ad",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE), "offsets": list(OFFSETS),
                     "hold": HOLD, "m_pos": M_POS, "cost_roundtrip": BASE_COST,
                     "baseline": "C00 (u150)", "base_for_events": "C20 (= R41·H01)"},
        "primary_criterion": "vs C20 配对检验（ΔCAGR>0 且 p<0.05 且 BH q=0.10 通过）",
        "vs_base_is_reference_only": True,
        "event_params": {"lag": LAG, "window": W_EVENT, "boost": BOOST,
                         "match": "ntype 精确匹配", "date_col": "notice_date"},
        "data": {"source": "akshare stock_notice_report(symbol='全部', date=YYYYMMDD)",
                 "stats": mstats,
                 "ntype_groups": {"reduce": sorted(G_REDUCE), "increase": sorted(G_INCREASE),
                                  "pledge": sorted(G_PLEDGE), "inquiry": sorted(G_INQUIRY),
                                  "punish": sorted(G_PUNISH), "report": sorted(G_REPORT),
                                  "buyback": sorted(G_BUYBACK), "contract": sorted(G_CONTRACT)},
                 "keywords": {"pos": list(KW_POS), "neg": list(KW_NEG)}},
        "controls": {
            "C00": {"oos": c00["oos"], "oos_calmar_min": c00["oos_calmar_min"],
                    "diag": diag_of(base_score)},
            "C20": {"oos": c20["oos"], "oos_calmar_min": c20["oos_calmar_min"],
                    "diag": diag_of(c20_score)},
            "C42": {"oos": c42r["oos"], "oos_calmar_min": c42r["oos_calmar_min"]},
            "C22_empty_events": {"oos": c22["oos"], "oos_calmar_min": c22["oos_calmar_min"],
                                 "note": "I6：事件全空，必须等于 C20"},
        },
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10, "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pv_c00)),
                       "n_sig_bh_vs_c00": int(sum(sig_c00)),
                       "n_sig_bh_vs_c20": int(sum(sig_c20)),
                       "n_primary_effective": int(sum(r["primary_effective"] for r in results)),
                       "note": "主判据 = vs-C20；vs-C00 仅参考（R43 §8.3 已证其为共享基础分假象）"},
        "gates": {"empty_event_tol": 0.02, "pool_min_cand_median": 50,
                  "cost_viable_x4_min_calmar": 1.0},
    }
    (OUT / "r44_notice_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r44_notice_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
