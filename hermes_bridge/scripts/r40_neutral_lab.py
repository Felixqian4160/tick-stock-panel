#!/usr/bin/env python
# ruff: noqa: B905, N803, N806, RUF059
"""R40 行业中性化与结构风险变换：按 PREREG_NEUTRAL_R40.md 跑 H01–H10。

数据：data/research/r39_analyst/part.parquet（PIT 行业）、r35_daily_basic（total_mv）
判据：预注册冻结（commit ed2ce268），N=10，BH-FDR q=0.10，DSR(n_trials=10)，
     OOS Calmar ≥13.30，MDD ≥−6.0210%
本轮专属闸门：
  ① 帕累托判定：MDD 改善但 CAGR 同比例下降 → 判「非帕累托改进（纯分散化）」
  ② 归因闸：与 C01_universe_only 差异 < 0.5% Calmar → 判「效应来自宇宙裁剪」

PIT：行业按「最近一份已生效研报」重建，生效时点 searchsorted(side="right")（报告日 T+1）。
     520/1284 只股票的行业标签随时间变化 → 用最新快照回填是前视。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r40_neutral_lab.py
输出：hermes_bridge/out/r40_neutral_results.json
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
from r34_external_lab import mat_from_long, pct_rank  # noqa: E402
from r35_valuation_lab import blend, nanmean_stack, restrict  # noqa: E402

MIN_GROUP = 3          # 行业内样本 < 3 → NaN（预注册 §7）
MOM_W = 20             # 行业动量窗口


# ---------------- PIT 行业矩阵 ----------------

def build_industry_matrix(dates: np.ndarray, syms: np.ndarray) -> tuple[np.ndarray, dict]:
    """返回 (T,N) 行业整数码矩阵；NaN = 无标签。

    PIT：行业标签取自「最近一份已生效研报」，生效索引 = searchsorted(dates, d, side="right")。
    """
    p = DATA / "research" / "r39_analyst" / "part.parquet"
    if not p.is_file():
        raise FileNotFoundError("先运行 r39_fetch_analyst.py")
    df = pl.read_parquet(p).filter(pl.col("industry") != "")

    dts = np.array([_date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}
    T, N = len(dates), len(syms)

    ind_names = sorted(df["industry"].unique().to_list())
    code = {v: k for k, v in enumerate(ind_names)}
    K = len(ind_names)
    M = np.full((T, N), np.nan)

    stats = {"same_day_multi_industry": 0, "symbols_with_label": 0}
    sub = df.sort(["symbol", "date"])
    for key, grp in sub.group_by(["symbol"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        dstr = grp["date"].to_numpy()
        icod = np.array([code[v] for v in grp["industry"].to_list()], dtype=float)
        rd = np.array([_date.fromisoformat(x[:10]) for x in dstr.tolist()])
        ei = np.searchsorted(dts, rd, side="right")   # 报告日 T+1 生效
        ok = ei < T
        if not ok.any():
            continue
        ei, icod = ei[ok], icod[ok]
        order = np.argsort(ei, kind="stable")
        ei, icod = ei[order], icod[order]
        # 同一生效日多份研报且行业不同 → 记数（取最后一条，存在任意性，须报告）
        dup = np.diff(ei) == 0
        if dup.any():
            diff_ind = (icod[1:] != icod[:-1]) & dup
            stats["same_day_multi_industry"] += int(diff_ind.sum())
        # 对每个 t：最近一个 ei <= t
        pos = np.searchsorted(ei, np.arange(T), side="right") - 1
        v = pos >= 0
        M[v, i] = icod[pos[v]]
        stats["symbols_with_label"] += 1
    stats["n_industry"] = K
    return M, stats


# ---------------- 行业算子 ----------------

def ind_demean(score: np.ndarray, ind: np.ndarray, K: int, min_n: int = MIN_GROUP) -> np.ndarray:
    """逐日、逐行业内去均值；组内样本 < min_n → NaN。"""
    T, N = score.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        s, ii = score[t], ind[t]
        ok = np.isfinite(s) & np.isfinite(ii)
        if not ok.any():
            continue
        idx = ii[ok].astype(np.int64)
        cnt = np.bincount(idx, minlength=K)
        sm = np.bincount(idx, weights=s[ok], minlength=K)
        mean = sm / np.maximum(cnt, 1)
        good = cnt[idx] >= min_n
        sel = ok.copy()
        sel[ok] = good
        out[t, sel] = s[sel] - mean[idx][good]
    return out


def ind_zscore(score: np.ndarray, ind: np.ndarray, K: int, min_n: int = MIN_GROUP) -> np.ndarray:
    """逐日、逐行业内 z-score；组内样本 < min_n 或 std=0 → NaN。"""
    T, N = score.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        s, ii = score[t], ind[t]
        ok = np.isfinite(s) & np.isfinite(ii)
        if not ok.any():
            continue
        idx = ii[ok].astype(np.int64)
        cnt = np.bincount(idx, minlength=K)
        sm = np.bincount(idx, weights=s[ok], minlength=K)
        sq = np.bincount(idx, weights=s[ok] ** 2, minlength=K)
        mean = sm / np.maximum(cnt, 1)
        var = sq / np.maximum(cnt, 1) - mean ** 2
        sd = np.sqrt(np.maximum(var, 0.0))
        good = (cnt[idx] >= min_n) & (sd[idx] > 1e-12)
        sel = ok.copy()
        sel[ok] = good
        out[t, sel] = (s[sel] - mean[idx][good]) / sd[idx][good]
    return out


def ind_rank(score: np.ndarray, ind: np.ndarray, min_n: int = MIN_GROUP) -> np.ndarray:
    """逐日、逐行业内百分位 rank（落在 (0,1]）；组内样本 < min_n → NaN。"""
    T, N = score.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        s, ii = score[t], ind[t]
        ok = np.isfinite(s) & np.isfinite(ii)
        if not ok.any():
            continue
        s2, ii2 = s[ok], ii[ok]
        order = np.lexsort((s2, ii2))
        ii_s = ii2[order]
        n = len(ii_s)
        block_start = np.searchsorted(ii_s, ii_s, side="left")
        cnt = np.bincount(ii_s.astype(np.int64), minlength=int(ii_s.max()) + 1)
        sizes = cnt[ii_s.astype(np.int64)]
        r = (np.arange(n) - block_start + 1) / sizes
        r = np.where(sizes >= min_n, r, np.nan)
        tmp = np.full(n, np.nan)
        tmp[order] = r
        out[t, ok] = tmp
    return out


def ind_mean_series(mat: np.ndarray, ind: np.ndarray, K: int) -> np.ndarray:
    """逐日按行业求均值 → (T,K)。"""
    T, _ = mat.shape
    out = np.full((T, K), np.nan)
    for t in range(T):
        v, ii = mat[t], ind[t]
        ok = np.isfinite(v) & np.isfinite(ii)
        if not ok.any():
            continue
        idx = ii[ok].astype(np.int64)
        cnt = np.bincount(idx, minlength=K)
        sm = np.bincount(idx, weights=v[ok], minlength=K)
        out[t] = np.where(cnt > 0, sm / np.maximum(cnt, 1), np.nan)
    return out


def broadcast_industry(panel_tk: np.ndarray, ind: np.ndarray) -> np.ndarray:
    """(T,K) 行业级序列 → (T,N) 个股级（按当日行业标签广播）。"""
    T, N = ind.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        ii = ind[t]
        ok = np.isfinite(ii)
        if ok.any():
            out[t, ok] = panel_tk[t, ii[ok].astype(np.int64)]
    return out


def industry_momentum(ret: np.ndarray, ind: np.ndarray, K: int, w: int = MOM_W) -> np.ndarray:
    """行业 20 日动量（个股级广播）：该行业成分股过去 w 日均日收益。

    因果：行业均值在 t 日只由 t 日的横截面构成；动量取 [t-w, t-1] 的均值（不含 t）。
    """
    T, _ = ret.shape
    ind_daily = ind_mean_series(ret, ind, K)          # (T,K) 当日行业均收益
    # 仅用 t-1 及之前 → 先 shift(1) 再滚动
    shifted = np.full_like(ind_daily, np.nan)
    shifted[1:] = ind_daily[:-1]
    cum = np.zeros_like(shifted)
    cnt = np.zeros_like(shifted)
    for k in range(K):
        col = shifted[:, k]
        v = np.isfinite(col)
        cum[:, k] = np.cumsum(np.where(v, col, 0.0))
        cnt[:, k] = np.cumsum(v.astype(float))
    mom = np.full((T, K), np.nan)
    for t in range(T):
        # 窗口 = shifted[t-w+1 .. t] = ind_daily[t-w .. t-1] → 恰好 w 天，且不含当日
        lo = max(0, t - w + 1)
        n = cnt[t] - (cnt[lo - 1] if lo > 0 else 0)
        s = cum[t] - (cum[lo - 1] if lo > 0 else 0)
        mom[t] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
    return broadcast_industry(mom, ind)


def load_size(dates: np.ndarray, syms: np.ndarray) -> np.ndarray:
    files = sorted((DATA / "research" / "r35_daily_basic").glob("year=*.parquet"))
    if not files:
        raise FileNotFoundError("缺 r35_daily_basic")
    df = pl.concat([pl.read_parquet(f, columns=["date", "symbol", "total_mv"])
                    for f in files], how="diagonal_relaxed")
    df = df.with_columns(pl.col("date").cast(pl.String)).filter(
        pl.col("date").is_in(dates.tolist()) & pl.col("symbol").is_in(syms.tolist()))
    df = df.unique(subset=["date", "symbol"], keep="last")
    mv = mat_from_long(df, dates, syms, "total_mv")
    return np.where(np.isfinite(mv) & (mv > 0), np.log(mv), np.nan)


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    ind, istats = build_industry_matrix(dates, syms)
    K = int(istats["n_industry"])
    print(f"industry: K={K} | 有标签股票={istats['symbols_with_label']} | "
          f"覆盖率={np.isfinite(ind).mean()*100:.2f}% | "
          f"同日多行业冲突={istats['same_day_multi_industry']}", flush=True)

    base_rank = pct_rank(base_score)
    uni_base = np.isfinite(base_rank)
    uni_ind = uni_base & np.isfinite(ind)
    print(f"宇宙：基线 {int(uni_base.sum())} 格 | 基线∩行业 {int(uni_ind.sum())} 格 "
          f"({uni_ind.sum()/max(uni_base.sum(),1)*100:.2f}%)", flush=True)

    size = load_size(dates, syms)
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    # ---- 算子 ----
    dm = ind_demean(base_score, ind, K)
    zs = ind_zscore(base_score, ind, K)
    rk = ind_rank(base_score, ind)
    ind_mom = industry_momentum(ret, ind, K)
    print(f"算子覆盖率：demean {np.isfinite(dm).mean()*100:.2f}% | "
          f"zscore {np.isfinite(zs).mean()*100:.2f}% | ind_rank {np.isfinite(rk).mean()*100:.2f}% | "
          f"ind_mom {np.isfinite(ind_mom).mean()*100:.2f}%", flush=True)

    size_r = pct_rank(size)
    vol_r = pct_rank(vol)

    cands = [
        {"name": "H01_ind_demean", "desc": "行业 demean",
         "score": restrict(dm, uni_ind), "exposure": exp_dual},
        {"name": "H02_ind_zscore", "desc": "行业 zscore",
         "score": restrict(zs, uni_ind), "exposure": exp_dual},
        {"name": "H03_ind_rank", "desc": "行业内 rank",
         "score": restrict(rk, uni_ind), "exposure": exp_dual},
        {"name": "H04_half_neutral", "desc": "半中性 0.5原分+0.5行业demean",
         "score": restrict(nanmean_stack([base_rank, pct_rank(dm)]), uni_ind), "exposure": exp_dual},
        {"name": "H05_ind_top10", "desc": "行业内 rank ≥0.9 闸门",
         "score": restrict(np.where(rk >= 0.9, base_score, np.nan), uni_ind), "exposure": exp_dual},
        {"name": "H06_ind_mom_50", "desc": "基线分 + 行业20日动量 50/50",
         "score": blend(base_score, ind_mom, 0.5), "exposure": exp_dual},
        {"name": "H07_pure_ind_mom", "desc": "纯行业动量（无个股 alpha）",
         "score": restrict(ind_mom, uni_ind), "exposure": exp_dual},
        {"name": "H08_size_neutral", "desc": "规模中性 −rank(log total_mv)",
         "score": restrict(base_rank - size_r, uni_ind), "exposure": exp_dual},
        {"name": "H09_ind_size", "desc": "行业 + 规模双重中性",
         "score": restrict(nanmean_stack([pct_rank(dm), -size_r]), uni_ind), "exposure": exp_dual},
        {"name": "H10_ind_size_vol", "desc": "行业 + 规模 + 波动三重中性",
         "score": restrict(nanmean_stack([pct_rank(dm), -size_r, -vol_r]), uni_ind), "exposure": exp_dual},
    ]

    data = {"ret": ret, "dates": dates}
    base_res = run_candidate({"name": "C00_baseline", "desc": "基线（同 R29 C00，原宇宙）",
                              "score": base_score, "exposure": exp_dual}, data, vol)
    _bp = np.isfinite(base_score).sum(1)
    base_diag = {"score_coverage_pct": float(np.isfinite(base_score).mean() * 100),
                 "cand_per_day_median": int(np.median(_bp)),
                 "days_below_m_pos": int((_bp < M_POS).sum()), "n_days": len(_bp)}
    print(f"C00 OOS {base_res['oos']['cagr']*100:.2f}% / MDD {base_res['oos']['mdd']*100:.2f}% "
          f"/ Calmar {base_res['oos']['calmar']:.3f} | 候选中位 {base_diag['cand_per_day_median']} "
          f"覆盖 {base_diag['score_coverage_pct']:.2f}%", flush=True)

    # 归因闸对照：基线分 × 裁剪宇宙（不计入 10 条假设）
    c01 = run_candidate({"name": "C01_universe_only", "desc": "基线分 × 裁剪宇宙（归因对照）",
                         "score": restrict(base_score, uni_ind), "exposure": exp_dual}, data, vol)
    print(f"C01 OOS {c01['oos']['cagr']*100:.2f}% / MDD {c01['oos']['mdd']*100:.2f}% "
          f"/ Calmar {c01['oos']['calmar']:.3f}", flush=True)

    results = []
    for c in cands:
        r = run_candidate(c, data, vol)
        r["attrib_delta_calmar_vs_C01"] = float(r["oos"]["calmar"] - c01["oos"]["calmar"])
        r["attrib_from_universe"] = bool(abs(r["attrib_delta_calmar_vs_C01"]) < 0.005)
        # 诊断：每日候选数与覆盖率 —— 区分「中性化」与「候选池被压小」
        sc = np.isfinite(c["score"])
        per_day = sc.sum(1)
        r["diag"] = {
            "score_coverage_pct": float(sc.mean() * 100),
            "cand_per_day_median": int(np.median(per_day)),
            "days_below_m_pos": int((per_day < M_POS).sum()),
            "n_days": len(per_day),
        }
        results.append(r)
        print(f"{r['name']:20s} OOS CAGR {r['oos']['cagr']*100:7.2f}% "
              f"MDD {r['oos']['mdd']*100:7.2f}% Calmar {r['oos']['calmar']:6.3f} "
              f"| ΔCalmar(C01) {r['attrib_delta_calmar_vs_C01']:+.3f}"
              f"{' ← 归因裁剪' if r['attrib_from_universe'] else ''} "
              f"| 候选中位 {r['diag']['cand_per_day_median']:3d} "
              f"覆盖 {r['diag']['score_coverage_pct']:.2f}%", flush=True)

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
        # 帕累托判定：MDD 改善但 CAGR 同比例（或更大比例）下降 → 非帕累托
        d_cagr = r["oos"]["cagr"] - base_res["oos"]["cagr"]
        d_mdd = abs(r["oos"]["mdd"]) - abs(base_res["oos"]["mdd"])
        r["pareto"] = {
            "d_cagr_pp": float(d_cagr * 100),
            "d_mdd_pp": float(d_mdd * 100),
            "mdd_improved": bool(d_mdd < 0),
            "cagr_kept": bool(d_cagr >= -0.005),
            "pure_diversification": bool(d_mdd < 0 and d_cagr < -0.005),
        }

    payload = {
        "prereg": "hermes_bridge/PREREG_NEUTRAL_R40.md",
        "prereg_commit": "ed2ce268",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "data": {"industry_source": "data/research/r39_analyst/part.parquet:industry",
                 "n_industry": K, "industry_coverage_pct": float(np.isfinite(ind).mean() * 100),
                 "symbols_with_label": istats["symbols_with_label"],
                 "same_day_multi_industry_conflicts": istats["same_day_multi_industry"],
                 "universe_baseline_cells": int(uni_base.sum()),
                 "universe_ind_cells": int(uni_ind.sum()),
                 "min_group": MIN_GROUP, "mom_window": MOM_W},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"],
                     "oos_calmar_min": base_res["oos_calmar_min"], "diag": base_diag},
        "control_C01_universe_only": {"is": c01["is"], "oos": c01["oos"],
                                      "oos_calmar_min": c01["oos_calmar_min"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r40_neutral_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r40_neutral_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
