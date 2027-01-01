#!/usr/bin/env python
# ruff: noqa: B905, N803, N806, N812
"""R43 方向 C：稀疏腿事件化。按 PREREG_EVENT_R43.md 跑 H01–H10。

口径（全部按预注册冻结）：
  - 基础分 C20 = R41·H01（u0_rank − mv_rank，log_float_mv）
  - 事件 lag = 1（收盘后公布 → T+1 生效）；窗口 W = 20 交易日
  - 分位阈值用**扩展窗口历史**（只用 t 之前的事件值，min_n = 200）→ 禁全样本分位
  - 加分 +0.10；否决置 NaN
判据：Calmar ≥ 13.30；MDD ≥ −6.0210%；BH-FDR q=0.10；DSR(n=10) ≥ 0.95
六道闸：C20 增量闸 / 空事件对照闸 / 候选池闸 / 成本闸 / beta 归因闸 / 帕累托判定

不变量 I1–I6 见预注册 §6，全部由 tests/test_r43_event.py 锁定。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r43_event_lab.py
输出：hermes_bridge/out/r43_event_results.json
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
from r34_external_lab import mat_from_long, pct_rank  # noqa: E402
from r35_valuation_lab import restrict  # noqa: E402
from r40_neutral_lab import ind_demean  # noqa: E402
from r41_fullu_lab import diag_of, load_log_float_mv, run_with_cost, turnover  # noqa: E402
from r42_swlab import build_sw_industry  # noqa: E402

MIN_N = 200          # 扩展窗口分位最少样本数
W_EVENT = 20         # 事件有效窗口（交易日）
LAG = 1              # 事件 lag（收盘后公布 → T+1 生效）
BOOST = 0.10         # 加分幅度（u0_rank − mv_rank 值域 [−1,1] 上约 5% 分位宽）
BLK_DISC_VETO = -0.05
BLK_PREM_BOOST = 0.02
BASE_COST = R29.COST_RATE


# ───────────────────── 事件基础设施（I1/I2 因果） ─────────────────────
def lag_mat(M: np.ndarray, n: int) -> np.ndarray:
    """沿交易日轴滞后 n 步：lag_mat(M, n)[t] = M[t−n]。"""
    out = np.full_like(M, np.nan)
    if 0 < n < M.shape[0]:
        out[n:] = M[: M.shape[0] - n]
    return out


def expanding_q(M: np.ndarray, q: float, min_n: int = MIN_N) -> np.ndarray:
    """逐日扩展窗口分位：thr[t] 只用 **t 之前**（严格 < t）的事件值。

    禁止用全样本分位（那是前视）。样本不足 min_n 时返回 NaN（该日不触发）。
    """
    T, _ = M.shape
    ti, vi = np.nonzero(np.isfinite(M))
    if ti.size == 0:
        return np.full(T, np.nan)
    order = np.argsort(ti, kind="stable")
    ti = ti[order]
    vals = M[ti, vi[order]]
    thr = np.full(T, np.nan)
    for t in range(T):
        hi = int(np.searchsorted(ti, t, side="left"))
        if hi >= min_n:
            thr[t] = float(np.quantile(vals[:hi], q))
    return thr


def window_any(mask: np.ndarray, w: int = W_EVENT, lag: int = LAG) -> np.ndarray:
    """t 时刻，[t−lag−w+1, t−lag] 内是否出现过 True（布尔矩阵）。"""
    out = np.zeros(mask.shape, dtype=bool)
    T = mask.shape[0]
    for n in range(w):
        sh = lag + n
        if sh >= T:
            break
        out[sh:] |= mask[: T - sh]
    return out


def window_latest_val(M: np.ndarray, w: int = W_EVENT, lag: int = LAG) -> np.ndarray:
    """t 时刻窗口内**最近一次**事件的值（越近越优先），无事件为 NaN。"""
    out = np.full(M.shape, np.nan)
    T = M.shape[0]
    for n in range(w):
        sh = lag + n
        if sh >= T:
            break
        cand = np.full(M.shape, np.nan)
        cand[sh:] = M[: T - sh]
        take = np.isfinite(cand) & ~np.isfinite(out)
        out[take] = cand[take]
    return out


def apply_event(base: np.ndarray, boost_mask=None, veto_mask=None,
                boost: float = BOOST) -> np.ndarray:
    """把事件作用到基础分上：加分（仅在有分处）、否决（置 NaN，I3）。"""
    s = base.copy()
    if boost_mask is not None:
        s = np.where(boost_mask & np.isfinite(s), s + boost, s)
    if veto_mask is not None:
        s = np.where(veto_mask, np.nan, s)
    return s


def cs_zscore(M: np.ndarray) -> np.ndarray:
    """逐日横截面 z 分数（NaN 不参与）。"""
    out = np.full(M.shape, np.nan)
    for t in range(M.shape[0]):
        row = M[t]
        m = np.isfinite(row)
        if m.sum() < 3:
            continue
        v = row[m]
        sd = float(np.std(v))
        if sd > 0:
            out[t, m] = (v - float(np.mean(v))) / sd
    return out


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

    # ── 行为事件矩阵 ────────────────────────────────
    p = DATA / "research" / "r38_behavioral" / "part.parquet"
    if not p.is_file():
        print(f"缺 {p}：先跑 r38_fetch_behavioral.py")
        return 1
    beh = pl.read_parquet(p).with_columns(pl.col("date").cast(pl.String))
    lhb = mat_from_long(beh, dates, syms, "lhb_net_rate")
    inst = mat_from_long(beh, dates, syms, "inst_net")
    blk_vwap = mat_from_long(beh, dates, syms, "blk_vwap")
    beh = None

    fv = pl.concat([pl.read_parquet(DATA / "factor_values" / f"{y}.parquet",
                                    columns=["symbol", "date", "close"])
                    for y in range(2019, 2027)]).with_columns(pl.col("date").cast(pl.String))
    close = mat_from_long(fv, dates, syms, "close")
    fv = None
    # I5：blk_disc = blk_vwap / close − 1（元/元，无量纲）
    blk_disc = np.where(np.isfinite(blk_vwap) & np.isfinite(close) & (close > 0),
                        blk_vwap / close - 1.0, np.nan)

    cov = {k: round(float(np.isfinite(v).mean() * 100), 3)
           for k, v in (("lhb_net_rate", lhb), ("inst_net", inst), ("blk_disc", blk_disc))}
    print(f"事件覆盖率(缓存网格): {cov}", flush=True)

    logmv = load_log_float_mv(dates, syms)
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    # ── 基础分 ──────────────────────────────────────
    u0_rank = pct_rank(u0_score)
    mv_rank = pct_rank(logmv)
    c20_score = restrict(u0_rank - mv_rank, np.isfinite(u0_rank) & np.isfinite(mv_rank))
    ind, ist = build_sw_industry(dates, syms)
    c42_score = restrict(ind_demean(c20_score, ind, int(ist["n_industry"]), 3),
                         np.isfinite(c20_score))
    print(f"C20 覆盖 {np.isfinite(c20_score).mean()*100:.2f}% | "
          f"C42 覆盖 {np.isfinite(c42_score).mean()*100:.2f}%", flush=True)

    # ── 扩展窗口阈值（I2 因果） ──────────────────────
    q10 = expanding_q(lhb, 0.10)
    q90 = expanding_q(lhb, 0.90)
    inst_abs = np.where(np.isfinite(inst), np.abs(inst), np.nan)
    inst_q90 = expanding_q(inst, 0.90)
    inst_abs_q90 = expanding_q(inst_abs, 0.90)
    print(f"阈值可用天数: q10 {int(np.isfinite(q10).sum())}/{T}, "
          f"q90 {int(np.isfinite(q90).sum())}/{T}, "
          f"inst_abs_q90 {int(np.isfinite(inst_abs_q90).sum())}/{T}", flush=True)

    # 事件布尔（在事件当日按当日阈值判定；阈值只用更早事件）
    thr10 = np.broadcast_to(q10[:, None], (T, N))
    thr90 = np.broadcast_to(q90[:, None], (T, N))
    iabs90 = np.broadcast_to(inst_abs_q90[:, None], (T, N))
    i90 = np.broadcast_to(inst_q90[:, None], (T, N))

    e_lhb_sell = np.isfinite(lhb) & (lhb <= thr10)
    e_lhb_buy = np.isfinite(lhb) & (lhb >= thr90)
    e_blk_disc = np.isfinite(blk_disc) & (blk_disc <= BLK_DISC_VETO)
    e_blk_prem = np.isfinite(blk_disc) & (blk_disc >= BLK_PREM_BOOST)
    e_inst_sell = np.isfinite(inst) & (inst < 0) & (np.abs(inst) >= iabs90)
    e_inst_buy = np.isfinite(inst) & (inst >= i90)

    # 窗口化（lag=1, W=20）
    w_lhb_sell = window_any(e_lhb_sell)
    w_lhb_buy = window_any(e_lhb_buy)
    w_blk_disc = window_any(e_blk_disc)
    w_blk_prem = window_any(e_blk_prem)
    w_inst_sell = window_any(e_inst_sell)
    w_inst_buy = window_any(e_inst_buy)
    w_neg_all = w_lhb_sell | w_blk_disc | w_inst_sell
    print(f"窗口命中占比: lhb_sell {w_lhb_sell.mean()*100:.2f}% | lhb_buy {w_lhb_buy.mean()*100:.2f}% | "
          f"blk_disc {w_blk_disc.mean()*100:.2f}% | blk_prem {w_blk_prem.mean()*100:.2f}% | "
          f"inst_sell {w_inst_sell.mean()*100:.2f}% | inst_buy {w_inst_buy.mean()*100:.2f}% | "
          f"neg_all {w_neg_all.mean()*100:.2f}%", flush=True)

    # H10：窗口内最近一次 lhb 值的截面 z → tanh
    latest = window_latest_val(lhb)
    z = cs_zscore(latest)
    h10_score = np.where(np.isfinite(c20_score) & np.isfinite(z),
                         c20_score + BOOST * np.tanh(z), c20_score)

    data = {"ret": ret, "dates": dates}

    # ── 对照 ────────────────────────────────────────
    c00 = run_candidate({"name": "C00_baseline", "desc": "基线 u150",
                         "score": base_score, "exposure": exp_dual}, data, vol)
    c20 = run_candidate({"name": "C20_u0_size", "desc": "R41·H01（u0+规模中性）",
                         "score": c20_score, "exposure": exp_dual}, data, vol)
    c42 = run_candidate({"name": "C42_r42_h01", "desc": "R42·H01（+SW L1 行业）",
                         "score": c42_score, "exposure": exp_dual}, data, vol)
    # I6：空事件对照 —— 事件全 NaN，分数必须逐位等于 C20
    empty = np.zeros((T, N), dtype=bool)
    c21 = run_candidate({"name": "C21_empty_events", "desc": "空事件对照（应等于 C20）",
                         "score": apply_event(c20_score, empty, empty),
                         "exposure": exp_dual}, data, vol)
    for nm, r in (("C00", c00), ("C20", c20), ("C42", c42), ("C21", c21)):
        print(f"{nm:4s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f}", flush=True)
    print(f"I6 空事件对照 |C21−C20| = {abs(c21['oos']['calmar']-c20['oos']['calmar']):.2e}", flush=True)

    # ── 十假设 ──────────────────────────────────────
    cands = [
        {"name": "H01_lhb_sell_veto", "desc": "LHB 净卖出否决",
         "score": apply_event(c20_score, None, w_lhb_sell), "exposure": exp_dual},
        {"name": "H02_lhb_buy_boost", "desc": "LHB 净买入加分",
         "score": apply_event(c20_score, w_lhb_buy, None), "exposure": exp_dual},
        {"name": "H03_lhb_both", "desc": "LHB 双向",
         "score": apply_event(c20_score, w_lhb_buy, w_lhb_sell), "exposure": exp_dual},
        {"name": "H04_blk_disc_veto", "desc": "大宗深折价否决",
         "score": apply_event(c20_score, None, w_blk_disc), "exposure": exp_dual},
        {"name": "H05_blk_prem_boost", "desc": "大宗溢价加分",
         "score": apply_event(c20_score, w_blk_prem, None), "exposure": exp_dual},
        {"name": "H06_inst_sell_veto", "desc": "机构净卖出否决",
         "score": apply_event(c20_score, None, w_inst_sell), "exposure": exp_dual},
        {"name": "H07_inst_buy_boost", "desc": "机构净买入加分",
         "score": apply_event(c20_score, w_inst_buy, None), "exposure": exp_dual},
        {"name": "H08_neg_union_veto", "desc": "任一负事件否决（并集）",
         "score": apply_event(c20_score, None, w_neg_all), "exposure": exp_dual},
        {"name": "H09_lhb_both_blk", "desc": "LHB 双向 + 大宗否决",
         "score": apply_event(c20_score, w_lhb_buy, w_lhb_sell | w_blk_disc),
         "exposure": exp_dual},
        {"name": "H10_intensity_tanh", "desc": "强度 tanh 加权",
         "score": h10_score, "exposure": exp_dual},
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
        r["no_gain_vs_C20"] = bool(r["delta_vs_C20"] <= 0)
        r["pool_collapsed"] = bool(r["diag"]["cand_per_day_median"] < 50)
        r["cost_viable"] = bool(r["cost_calmar"]["x4"] >= 1.0)
        results.append(r)
        print(f"{r['name']:22s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f} | ΔC20 {r['delta_vs_C20']:+6.3f} "
              f"| 换手 {tno*100:5.1f}% | C×4 {r['cost_calmar']['x4']:6.3f} "
              f"| 候选 {r['diag']['cand_per_day_median']:4d}", flush=True)

    n_trials = len(results)
    pvals = [tstat(r["oos_daily_mean"] - c00["oos_daily_mean"])[1] for r in results]
    sig = bh_fdr(pvals, q=0.10)
    # ★ 关键：vs-C00 的 BH 检验无法区分「事件腿」与「基础分 C20」——
    #   所有假设都建在 C20 之上，共享 C20 相对 C00 的优势（实测 10/10 p≤0.05）。
    #   真正检验事件腿是否有增量，必须做 **vs-C20 的配对检验**。
    pv_c20 = [tstat(r["oos_daily_mean"] - c20["oos_daily_mean"])[1] for r in results]
    sig_c20 = bh_fdr(pv_c20, q=0.10)
    for r, pv, s, pc, sc in zip(results, pvals, sig, pv_c20, sig_c20):
        r["vs_base_oos_p"] = float(pv)
        r["sig_bh_q0.10"] = bool(s)
        r["vs_C20_oos_p"] = float(pc)
        r["sig_vs_C20_bh_q0.10"] = bool(sc)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)
        d_c = r["oos"]["cagr"] - c00["oos"]["cagr"]
        d_m = abs(r["oos"]["mdd"]) - abs(c00["oos"]["mdd"])
        r["pareto"] = {"d_cagr_pp": float(d_c * 100), "d_mdd_pp": float(d_m * 100),
                       "mdd_improved": bool(d_m < 0),
                       "pure_diversification": bool(d_m < 0 and d_c < -0.005)}

    payload = {
        "prereg": "hermes_bridge/PREREG_EVENT_R43.md", "prereg_commit": "d03b4e8c",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE), "offsets": list(OFFSETS),
                     "hold": HOLD, "m_pos": M_POS, "cost_roundtrip": BASE_COST,
                     "baseline": "C00 (u150)", "base_for_events": "C20 (= R41·H01)"},
        "event_params": {"lag": LAG, "window": W_EVENT, "min_n": MIN_N, "boost": BOOST,
                         "blk_disc_veto": BLK_DISC_VETO, "blk_prem_boost": BLK_PREM_BOOST,
                         "threshold": "扩展窗口历史分位（禁用全样本分位）"},
        "data": {"source": "data/research/r38_behavioral/part.parquet",
                 "coverage_pct": cov,
                 "units_self_verified": {
                     "blk": "vwap*vol/amount 中位 1.000000 (n=57126) → amount=万元, vol=万股, vwap=元/股",
                     "lhb_net_rate": "net_amount/amount 中位 0.003009 vs net_rate/100 0.003000 → 百分比",
                     "lhb_amount": "中位 5.87e8 → 元", "inst_net": "|中位| 2.56e7 → 元"}},
        "controls": {
            "C00": {"oos": c00["oos"], "oos_calmar_min": c00["oos_calmar_min"],
                    "diag": diag_of(base_score)},
            "C20": {"oos": c20["oos"], "oos_calmar_min": c20["oos_calmar_min"],
                    "diag": diag_of(c20_score)},
            "C42": {"oos": c42["oos"], "oos_calmar_min": c42["oos_calmar_min"]},
            "C21_empty_events": {"oos": c21["oos"], "oos_calmar_min": c21["oos_calmar_min"],
                                 "note": "I6：事件全 NaN，必须等于 C20"},
        },
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10, "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig)), "note": "BH-FDR q=0.10；DSR n_trials=10"},
        "gates": {"c20_gain_threshold": 0.0, "empty_event_tol": 0.02,
                  "pool_min_cand_median": 50, "cost_viable_x4_min_calmar": 1.0},
    }
    (OUT / "r43_event_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r43_event_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
