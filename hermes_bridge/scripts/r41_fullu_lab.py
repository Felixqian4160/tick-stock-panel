#!/usr/bin/env python
# ruff: noqa: B905, N806, N812, RUF059, UP031
"""R41 方向 A：全宇宙重建 + 规模中性作为固定前置变换。按 PREREG_FULLU_R41.md 跑 H01–H10。

数据：out/_score_icw_w20_u0.npy（build_score.py --universe 0 重建，覆盖率 39.58%）
判据：预注册冻结（commit ae4e996e），N=10，BH-FDR q=0.10，DSR(n_trials=10)，
     OOS Calmar ≥13.30，MDD ≥−6.0210%（对 C00 判定）。
本轮专属闸门：
  ① beta 归因闸：与 C12_pure_size 的 Calmar 差 < 0.10 → 判「小市值 beta 解释」
  ② 成本闸：COST_RATE×4 下 Calmar < 1.0 → 判「不可交付（成本不支撑换手）」
  ③ 换手必须计量（simulate 的成本不随换手变化 → 成本被低估，必须披露）

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r41_fullu_lab.py
输出：hermes_bridge/out/r41_fullu_results.json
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

import r29_candidates as R29  # noqa: E402  需要改 COST_RATE 做成本敏感性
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
from r35_valuation_lab import nanmean_stack, restrict  # noqa: E402
from r40_neutral_lab import build_industry_matrix, ind_demean  # noqa: E402

BASE_COST = R29.COST_RATE          # 0.0014 往返
MIN_GROUP = 3


def load_col(files_glob: str, dates: np.ndarray, syms: np.ndarray, col: str) -> np.ndarray:
    """从 daily_basic 年分区取一列 → (T,N)。"""
    files = sorted(DATA.glob(files_glob))
    if not files:
        raise FileNotFoundError(files_glob)
    df = pl.concat([pl.read_parquet(f, columns=["date", "symbol", col]) for f in files],
                   how="diagonal_relaxed")
    df = df.with_columns(pl.col("date").cast(pl.String)).filter(
        pl.col("date").is_in(dates.tolist()) & pl.col("symbol").is_in(syms.tolist()))
    df = df.unique(subset=["date", "symbol"], keep="last")
    return mat_from_long(df, dates, syms, col)


def load_log_float_mv(dates: np.ndarray, syms: np.ndarray) -> np.ndarray:
    """`factor_values` 的 `log_float_mv` → (T,N)。

    **口径权威**：`build_score.py:load_close_mv` 定义 u150 宇宙时用的就是这一列。
    早期 R41 脚本误用 `r35_daily_basic.total_mv`（尺度/覆盖不同，59.75% vs 92.53%，
    逐日截面 Spearman 中位 0.905 但阈值不可比），导致 C11 对照交集为 0 而失效。
    规模相关的所有变换一律用本函数，不得混用 total_mv。
    """
    frames = []
    for y in range(2019, 2027):
        p = DATA / "factor_values" / f"{y}.parquet"
        if not p.is_file():
            continue
        frames.append(pl.read_parquet(p, columns=["symbol", "date", "log_float_mv"]))
    if not frames:
        raise FileNotFoundError("缺 factor_values")
    df = pl.concat(frames, how="diagonal_relaxed").with_columns(pl.col("date").cast(pl.String))
    df = df.filter(pl.col("date").is_in(dates.tolist())
                   & pl.col("symbol").is_in(syms.tolist()))
    df = df.unique(subset=["date", "symbol"], keep="last")
    return mat_from_long(df, dates, syms, "log_float_mv")


def turnover(score: np.ndarray, offset: int, hold: int, m_pos: int) -> tuple[float, float]:
    """相邻调仓期 top-m 的换手率（1 − 重叠率）与年化换手。

    与 simulate(sticky=1.0) 的选择逻辑一致：held 恒等于当期 top(m_pos)。
    """
    ny = score.shape[0]
    prev, ovs = None, []
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])]
        cur = set(order[: min(m_pos, order.size)].tolist())
        if prev and cur:
            ovs.append(len(cur & prev) / len(cur))
        prev = cur
    if not ovs:
        return float("nan"), float("nan")
    tno = 1.0 - float(np.mean(ovs))
    return tno, tno * (244.0 / hold)


def run_with_cost(cand: dict, data: dict, vol: np.ndarray, mult: float) -> dict:
    """按成本倍数跑一次（改模块级 COST_RATE 后恢复，避免污染其他调用）。"""
    old = R29.COST_RATE
    try:
        R29.COST_RATE = BASE_COST * mult
        return run_candidate(cand, data, vol)
    finally:
        R29.COST_RATE = old


def size_gate(score: np.ndarray, logmv: np.ndarray, frac: float) -> np.ndarray:
    """剔除市值最大的 frac 比例（逐日，候选池内取分位）。"""
    T, N = score.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        s, m = score[t], logmv[t]
        ok = np.isfinite(s) & np.isfinite(m)
        if ok.sum() < 10:
            continue
        thr = np.quantile(m[ok], 1.0 - frac)
        keep = ok & (m <= thr)
        out[t, keep] = s[keep]
    return out


def size_universe(score: np.ndarray, logmv: np.ndarray, u: int) -> np.ndarray:
    """只保留全市场最小市值 u 只 ∩ 有分（与 build_score.py 的 u150 同语义）。

    边界语义必须与参考实现一致：**当有 mv 的标的数 ≤ u 时不做过滤**（全部保留），
    而不是全部丢弃。`build_score.py:192` 的 `if m.sum() > a.universe:` 就是这个语义。
    早期 R41 写成 `<=` → `continue`，会把恰好 u 只的情形错杀成 0（由
    `test_size_universe_excludes_unscored` 锁定）。
    """
    T, N = score.shape
    out = np.full((T, N), np.nan)
    for t in range(T):
        col = logmv[t]
        m = np.isfinite(col)
        if not m.any():
            continue
        if m.sum() > u:
            thr = np.partition(col[m], u - 1)[u - 1]
            keep = np.isfinite(score[t]) & m & (col <= thr)
        else:
            keep = np.isfinite(score[t]) & m      # 不足 u 只 → 不过滤
        out[t, keep] = score[t][keep]
    return out


def diag_of(sc: np.ndarray) -> dict:
    """候选池诊断：覆盖率 / 每日候选中位 / 低于 m_pos 的天数。

    提到模块级（原先是 main() 内的嵌套函数）以便 R42 等下游脚本 import 复用。
    """
    fin = np.isfinite(sc)
    c = fin.sum(1)
    return {"score_coverage_pct": float(fin.mean() * 100),
            "cand_per_day_median": int(np.median(c)),
            "days_below_m_pos": int((c < M_POS).sum()),
            "n_days": len(c)}


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")          # C00（u150）
    u0_score = np.load(OUT / "_score_icw_w20_u0.npy")          # 全宇宙
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    logmv = load_log_float_mv(dates, syms)      # 口径权威：与 build_score.py 的 u150 同源
    trf = load_col("research/r35_daily_basic/year=*.parquet", dates, syms, "turnover_rate_f")
    vol = vol_matrix(ret, 60)
    ind, istats = build_industry_matrix(dates, syms)
    K = int(istats["n_industry"])
    print(f"logmv 覆盖 {np.isfinite(logmv).mean()*100:.2f}% | trf "
          f"{np.isfinite(trf).mean()*100:.2f}% | ind K={K} "
          f"覆盖 {np.isfinite(ind).mean()*100:.2f}%", flush=True)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    # ---------- 前置变换 ----------
    mv_rank = pct_rank(logmv)
    u0_rank = pct_rank(u0_score)
    size_neutral = restrict(u0_rank - mv_rank, np.isfinite(u0_rank) & np.isfinite(mv_rank))
    vol_rank = pct_rank(vol)
    trf_rank = pct_rank(trf)
    ind_dm = ind_demean(u0_score, ind, K)
    ind_rank = pct_rank(ind_dm)

    print("变换覆盖率：size_neutral %.2f%% | ind_rank %.2f%%"
          % (np.isfinite(size_neutral).mean() * 100, np.isfinite(ind_rank).mean() * 100),
          flush=True)

    data = {"ret": ret, "dates": dates}

    # ---------- 对照 ----------
    c00 = run_candidate({"name": "C00_baseline", "desc": "基线 u150（同 R29）",
                         "score": base_score, "exposure": exp_dual}, data, vol)
    c10 = run_candidate({"name": "C10_u0_raw", "desc": "全宇宙原分（无中性化）",
                         "score": u0_score, "exposure": exp_dual}, data, vol)
    c11 = run_candidate({"name": "C11_u0_u150", "desc": "全宇宙分再按 u150 裁剪",
                         "score": size_universe(u0_score, logmv, 150), "exposure": exp_dual}, data, vol)
    c12 = run_candidate({"name": "C12_pure_size", "desc": "纯规模（无 alpha）",
                         "score": restrict(-mv_rank, np.isfinite(mv_rank)), "exposure": exp_dual}, data, vol)
    for nm, r in (("C00", c00), ("C10", c10), ("C11", c11), ("C12", c12)):
        print(f"{nm} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f}", flush=True)

    # ---------- 十条假设 ----------
    cands = [
        {"name": "H01_size_neutral", "desc": "U0 + 规模中性",
         "score": size_neutral, "exposure": exp_dual},
        {"name": "H02_half_size", "desc": "U0 + 半规模中性",
         "score": restrict(0.5 * u0_rank + 0.5 * (u0_rank - mv_rank),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H03_size_vol", "desc": "U0 + 规模 + 波动中性",
         "score": restrict(nanmean_stack([u0_rank, -mv_rank, -vol_rank]),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H04_size_ind", "desc": "U0 + 规模 + 行业中性",
         "score": restrict(nanmean_stack([size_neutral, ind_rank]),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H05_size_gate", "desc": "U0 + 规模闸门（剔最大 50%）",
         "score": size_gate(u0_score, logmv, 0.5), "exposure": exp_dual},
        {"name": "H06_size_liq", "desc": "U0 + 规模 + 流动性中性",
         "score": restrict(nanmean_stack([size_neutral, -trf_rank]),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H07_u500_size", "desc": "u500 + 规模中性",
         "score": restrict(size_universe(size_neutral, logmv, 500),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
        {"name": "H08_pure_size_neutral", "desc": "纯规模中性（无 alpha，beta 对照）",
         "score": restrict(-mv_rank, np.isfinite(mv_rank)), "exposure": exp_dual},
        {"name": "H09_size_hold40", "desc": "U0 + 规模中性，hold=40",
         "score": size_neutral, "exposure": exp_dual, "hold": 40},
        {"name": "H10_triple", "desc": "U0 + 规模 + 波动 + 行业三重中性",
         "score": restrict(nanmean_stack([u0_rank, -mv_rank, -vol_rank, ind_rank]),
                           np.isfinite(size_neutral)), "exposure": exp_dual},
    ]

    results = []
    for c in cands:
        r = run_with_cost(c, data, vol, 1.0)
        r["diag"] = diag_of(c["score"])
        hold = c.get("hold", HOLD)
        tno, tannual = turnover(c["score"], OFFSETS[0], hold, c.get("m_pos", M_POS))
        r["turnover_pct"] = float(tno)
        r["annual_turnover"] = float(tannual)
        # 成本三档
        for mult in (1.0, 2.0, 4.0):
            rr = run_with_cost(c, data, vol, mult)
            r.setdefault("cost_calmar", {})[f"x{mult:g}"] = float(rr["oos"]["calmar"])
        r["attrib_delta_vs_C12"] = float(r["oos"]["calmar"] - c12["oos"]["calmar"])
        r["attrib_size_beta"] = bool(abs(r["attrib_delta_vs_C12"]) < 0.10)
        r["cost_viable"] = bool(r["cost_calmar"]["x4"] >= 1.0)
        results.append(r)
        print(f"{r['name']:22s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f} | 换手 {tno*100:5.1f}%/期 | "
              f"C×4 {r['cost_calmar']['x4']:6.3f} | 候选 {r['diag']['cand_per_day_median']:4d}"
              f"{' ← beta' if r['attrib_size_beta'] else ''}", flush=True)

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
        "prereg": "hermes_bridge/PREREG_FULLU_R41.md", "prereg_commit": "ae4e996e",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "m_pos": M_POS,
                     "cost_roundtrip": BASE_COST,
                     "baseline": "C00 (u150, _score_icw_w20.npy)"},
        "data": {"u0_meta": json.loads((OUT / "_score_icw_w20_u0.meta.json").read_text(encoding="utf-8")),
                 "logmv_cov_pct": float(np.isfinite(logmv).mean() * 100),
                 "trf_cov_pct": float(np.isfinite(trf).mean() * 100),
                 "n_industry": K,
                 "industry_cov_pct": float(np.isfinite(ind).mean() * 100),
                 "min_group": MIN_GROUP},
        "controls": {"C00": {"is": c00["is"], "oos": c00["oos"],
                             "oos_calmar_min": c00["oos_calmar_min"],
                             "diag": diag_of(base_score)},
                     "C10": {"oos": c10["oos"], "oos_calmar_min": c10["oos_calmar_min"],
                             "diag": diag_of(u0_score)},
                     "C11": {"oos": c11["oos"], "diag": diag_of(size_universe(u0_score, logmv, 150))},
                     "C12": {"oos": c12["oos"], "oos_calmar_min": c12["oos_calmar_min"],
                             "diag": diag_of(restrict(-mv_rank, np.isfinite(mv_rank)))}},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10, "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
        "caveats": ["simulate 的 COST_RATE 每个调仓日一次性扣、不随换手量变化 → "
                    "扩池后成本被低估，故以 cost_calmar.x4 为主判据",
                    "beta 归因闸：|ΔCalmar vs C12| < 0.10 判「小市值 beta 解释」",
                    "成本闸：COST_RATE×4 下 Calmar < 1.0 判「不可交付」"],
    }
    (OUT / "r41_fullu_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r41_fullu_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
