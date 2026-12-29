#!/usr/bin/env python
# ruff: noqa: B905, N803, N806, N812, RUF059, UP031
"""R42 方向 D：行业粗粒度（195 → 申万一级 31）。按 PREREG_SW_R42.md 跑 H01–H10。

数据：data/research/r42_sw_l1/part.parquet（Tushare SW2021 L1，5,896 行 / 31 行业）
基准：C00（u150）1.330；**本轮参照 C20 = R41·H01（u0 + 规模中性）2.074 / MDD −6.35%**
判据：预注册冻结（commit 686609f4），N=10，BH-FDR q=0.10，DSR≥0.95，Calmar≥13.30，
     MDD ≥ −6.0210%（对 C00）。

本轮专属闸门：
  ① 相对 C20 增量闸：|ΔCalmar vs C20| < 0.10 → 「行业维度无增量」
  ② beta 归因闸：|ΔCalmar vs C21_pure_sw_l1| < 0.10 → 「行业 beta 解释」
  ③ 成本闸：COST_RATE×4 下 Calmar < 1.0 → 「不可交付」

PIT 局限（不得省略）：SW L1 接口 out_date 全空 = 无退出历史，转行业前的区间无标签（NaN）。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r42_swlab.py
输出：hermes_bridge/out/r42_sw_results.json
"""
from __future__ import annotations

import json
import sys
from datetime import date as _date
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
from r35_valuation_lab import nanmean_stack, restrict  # noqa: E402
from r40_neutral_lab import broadcast_industry, ind_demean, ind_mean_series, ind_rank  # noqa: E402
from r41_fullu_lab import diag_of, load_log_float_mv, run_with_cost, turnover  # noqa: E402

MIN_GROUP = 3
MOM_W = 20
BASE_COST = R29.COST_RATE


def build_sw_industry(dates: np.ndarray, syms: np.ndarray) -> tuple[np.ndarray, dict]:
    """SW L1 行业矩阵 (T,N)。in_date 之后生效（T+1 保守）。

    PIT 局限：out_date 全空 → 转行业前的区间无标签（NaN），属保守方向、不产生前视。
    """
    p = DATA / "research" / "r42_sw_l1" / "part.parquet"
    if not p.is_file():
        raise FileNotFoundError("先运行 scripts/r42_fetch_sw.py")
    df = pl.read_parquet(p, columns=["ts_code", "l1_name", "in_date"])
    names = sorted(df["l1_name"].unique().to_list())
    code = {v: k for k, v in enumerate(names)}
    K = len(names)
    dts = np.array([_date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}
    T, N = len(dates), len(syms)
    M = np.full((T, N), np.nan)

    n_lab = 0
    for key, grp in df.group_by(["ts_code"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        nm = grp["l1_name"].to_list()
        ind = np.array([code[v] for v in nm], dtype=float)
        raw = [str(x) for x in grp["in_date"].to_list()]
        dd = []
        for x in raw:
            x = x.replace("-", "")
            try:
                dd.append(_date.fromisoformat(f"{x[:4]}-{x[4:6]}-{x[6:8]}"))
            except Exception:  # noqa: BLE001
                dd.append(None)
        keep = np.array([d is not None for d in dd])
        if not keep.any():
            continue
        ei = np.searchsorted(dts, np.array([d for d in dd if d is not None]), side="right")
        ind = ind[keep]
        ok = ei < T
        if not ok.any():
            continue
        ei, ind = ei[ok], ind[ok]
        order = np.argsort(ei, kind="stable")
        ei, ind = ei[order], ind[order]
        pos = np.searchsorted(ei, np.arange(T), side="right") - 1
        v = pos >= 0
        M[v, i] = ind[pos[v]]
        n_lab += 1
    return M, {"n_industry": K, "symbols_labeled": n_lab,
               "coverage_pct": float(np.isfinite(M).mean() * 100)}


def sw_momentum(ret: np.ndarray, ind: np.ndarray, K: int, w: int = MOM_W) -> np.ndarray:
    """行业 w 日均收益（个股级广播）；只用 t-1 及之前（与 R40 同口径）。"""
    T, _ = ret.shape
    daily = ind_mean_series(ret, ind, K)
    shifted = np.full_like(daily, np.nan)
    shifted[1:] = daily[:-1]
    cum = np.zeros_like(shifted)
    cnt = np.zeros_like(shifted)
    for k in range(K):
        col = shifted[:, k]
        v = np.isfinite(col)
        cum[:, k] = np.cumsum(np.where(v, col, 0.0))
        cnt[:, k] = np.cumsum(v.astype(float))
    mom = np.full((T, K), np.nan)
    for t in range(T):
        lo = max(0, t - w + 1)
        n = cnt[t] - (cnt[lo - 1] if lo > 0 else 0)
        s = cum[t] - (cum[lo - 1] if lo > 0 else 0)
        mom[t] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
    return broadcast_industry(mom, ind)


def ind_gate(score: np.ndarray, rank_in_ind: np.ndarray, q: float = 0.5) -> np.ndarray:
    """行业内闸门：只保留行业内 rank ≥ q 的标的。"""
    return np.where(np.isfinite(rank_in_ind) & (rank_in_ind >= q), score, np.nan)


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")        # C00 u150
    u0_score = np.load(OUT / "_score_icw_w20_u0.npy")        # 全宇宙
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    logmv = load_log_float_mv(dates, syms)
    ind, istats = build_sw_industry(dates, syms)
    K = int(istats["n_industry"])
    vol = vol_matrix(ret, 60)
    print(f"SW L1: K={K} | 有标签股票 {istats['symbols_labeled']} | "
          f"覆盖 {istats['coverage_pct']:.2f}%", flush=True)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    mv_rank = pct_rank(logmv)
    u0_rank = pct_rank(u0_score)
    size_neutral = restrict(u0_rank - mv_rank, np.isfinite(u0_rank) & np.isfinite(mv_rank))
    vol_rank = pct_rank(vol)

    ind_mom = sw_momentum(ret, ind, K)
    ind_mom_rank = pct_rank(ind_mom)
    ind_dm = ind_demean(u0_score, ind, K, MIN_GROUP)
    ind_dm_rank = pct_rank(ind_dm)
    in_ind_rank = ind_rank(u0_score, ind)
    ind_dm_of_size = ind_demean(size_neutral, ind, K, MIN_GROUP)
    ind_dm_size5 = ind_demean(size_neutral, ind, K, 5)
    base_ind_dm = ind_demean(base_score, ind, K, MIN_GROUP)
    print("变换覆盖：ind_dm %.2f%% | size_neutral %.2f%% | ind_dm(size) %.2f%% | "
          "in_ind_rank %.2f%%" % (np.isfinite(ind_dm).mean() * 100,
                                  np.isfinite(size_neutral).mean() * 100,
                                  np.isfinite(ind_dm_of_size).mean() * 100,
                                  np.isfinite(in_ind_rank).mean() * 100), flush=True)

    data = {"ret": ret, "dates": dates}

    # ---------- 对照 ----------
    c00 = run_candidate({"name": "C00_baseline", "desc": "基线 u150",
                         "score": base_score, "exposure": exp_dual}, data, vol)
    c20 = run_candidate({"name": "C20_u0_size_neutral", "desc": "R41·H01（u0+规模中性）",
                         "score": size_neutral, "exposure": exp_dual}, data, vol)
    c21 = run_candidate({"name": "C21_pure_sw_l1", "desc": "纯行业（−rank 行业20日动量）",
                         "score": restrict(-ind_mom_rank, np.isfinite(ind_mom_rank)),
                         "exposure": exp_dual}, data, vol)
    for nm, r in (("C00", c00), ("C20", c20), ("C21", c21)):
        print(f"{nm:5s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f}", flush=True)

    # ---------- 十假设 ----------
    cands = [
        {"name": "H01_size_ind", "desc": "u0+规模+SW L1 行业 demean",
         "score": restrict(ind_dm_of_size, np.isfinite(ind_dm_of_size)), "exposure": exp_dual},
        {"name": "H02_size_ind_rank", "desc": "u0+规模+SW L1 行业内 rank",
         "score": restrict(pct_rank(ind_dm_of_size), np.isfinite(ind_dm_of_size)), "exposure": exp_dual},
        {"name": "H03_ind_only", "desc": "u0+SW L1 行业 demean（无规模）",
         "score": restrict(ind_dm, np.isfinite(ind_dm)), "exposure": exp_dual},
        {"name": "H04_size_ind_vol", "desc": "u0+规模+行业+波动",
         "score": restrict(nanmean_stack([pct_rank(ind_dm_of_size), -vol_rank]),
                           np.isfinite(ind_dm_of_size)), "exposure": exp_dual},
        {"name": "H05_size_ind_hold40", "desc": "u0+规模+行业，hold=40",
         "score": restrict(ind_dm_of_size, np.isfinite(ind_dm_of_size)), "exposure": exp_dual,
         "hold": 40},
        {"name": "H06_ind_gate", "desc": "u0+规模+行业内闸门（剔最低 50%）",
         "score": restrict(ind_gate(size_neutral, in_ind_rank, 0.5),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H07_size_ind_g5", "desc": "u0+规模+行业，min_group=5",
         "score": restrict(ind_dm_size5, np.isfinite(ind_dm_size5)), "exposure": exp_dual},
        {"name": "H08_u150_ind", "desc": "C00(u150)+SW L1 行业 demean",
         "score": restrict(base_ind_dm, np.isfinite(base_ind_dm)), "exposure": exp_dual},
        {"name": "H09_size_ind_half", "desc": "行业 rank 与个股分各 50%",
         "score": restrict(nanmean_stack([u0_rank, ind_dm_rank]), np.isfinite(ind_dm_rank)),
         "exposure": exp_dual},
        {"name": "H10_size_ind_indmom", "desc": "u0+规模+行业−行业动量",
         "score": restrict(nanmean_stack([pct_rank(ind_dm_of_size), -ind_mom_rank]),
                           np.isfinite(ind_dm_of_size)), "exposure": exp_dual},
    ]

    results = []
    for c in cands:
        r = run_with_cost(c, data, vol, 1.0)
        r["diag"] = diag_of(c["score"])
        hold = c.get("hold", HOLD)
        tno, tannual = turnover(c["score"], OFFSETS[0], hold, c.get("m_pos", M_POS))
        r["turnover_pct"] = float(tno)
        r["annual_turnover"] = float(tannual)
        for mult in (1.0, 2.0, 4.0):
            rr = run_with_cost(c, data, vol, mult)
            r.setdefault("cost_calmar", {})[f"x{mult:g}"] = float(rr["oos"]["calmar"])
        r["delta_vs_C20"] = float(r["oos"]["calmar"] - c20["oos"]["calmar"])
        r["ind_no_gain"] = bool(abs(r["delta_vs_C20"]) < 0.10)
        r["delta_vs_C21"] = float(r["oos"]["calmar"] - c21["oos"]["calmar"])
        r["attrib_ind_beta"] = bool(abs(r["delta_vs_C21"]) < 0.10)
        r["cost_viable"] = bool(r["cost_calmar"]["x4"] >= 1.0)
        results.append(r)
        print(f"{r['name']:20s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f} | ΔC20 {r['delta_vs_C20']:+6.3f} "
              f"| 换手 {tno*100:5.1f}% | C×4 {r['cost_calmar']['x4']:6.3f} "
              f"| 候选 {r['diag']['cand_per_day_median']:4d}", flush=True)

    n_trials = len(results)
    pvals = [tstat(r["oos_daily_mean"] - c00["oos_daily_mean"])[1] for r in results]
    sig = bh_fdr(pvals, q=0.10)
    for r, p, s in zip(results, pvals, sig):
        r["vs_base_oos_p"] = float(p)
        r["sig_bh_q0.10"] = bool(s)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)
        d_c = r["oos"]["cagr"] - c00["oos"]["cagr"]
        d_m = abs(r["oos"]["mdd"]) - abs(c00["oos"]["mdd"])
        r["pareto"] = {"d_cagr_pp": float(d_c * 100), "d_mdd_pp": float(d_m * 100),
                       "mdd_improved": bool(d_m < 0),
                       "pure_diversification": bool(d_m < 0 and d_c < -0.005)}

    payload = {
        "prereg": "hermes_bridge/PREREG_SW_R42.md", "prereg_commit": "686609f4",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE), "offsets": list(OFFSETS),
                     "hold": HOLD, "m_pos": M_POS, "cost_roundtrip": BASE_COST,
                     "baseline": "C00 (u150)", "reference": "C20 (= R41·H01)"},
        "data": {"source": "Tushare index_classify(SW2021 L1) + index_member_all",
                 "n_industry": K, "symbols_labeled": istats["symbols_labeled"],
                 "coverage_pct": istats["coverage_pct"],
                 "min_group": MIN_GROUP, "mom_window": MOM_W,
                 "pit_limitation": "out_date 全空 = 无退出历史；转行业前区间无标签（NaN），保守方向"},
        "controls": {
            "C00": {"oos": c00["oos"], "oos_calmar_min": c00["oos_calmar_min"],
                    "diag": diag_of(base_score)},
            "C20": {"oos": c20["oos"], "oos_calmar_min": c20["oos_calmar_min"],
                    "diag": diag_of(size_neutral)},
            "C21": {"oos": c21["oos"], "oos_calmar_min": c21["oos_calmar_min"]},
        },
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10, "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig)), "note": "BH-FDR q=0.10；DSR n_trials=10"},
        "gates": {"ind_no_gain_threshold": 0.10, "ind_beta_threshold": 0.10,
                  "cost_viable_x4_min_calmar": 1.0},
    }
    (OUT / "r42_sw_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r42_sw_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
