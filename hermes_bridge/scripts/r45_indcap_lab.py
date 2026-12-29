#!/usr/bin/env python
# ruff: noqa: B905, N806, N812, RUF059
"""R45 — 方向 D-2：行业权重上限（industry weight cap）。

预注册：`PREREG_INDCAP_R45.md`（§1–§7 冻结于跑实验之前，单独 commit）。

**为什么不是重复 R42**：R42 的 `ind_dm` 改的是**分数**（行业内 demean）；
本轮改的是**权重**（分数与选股都不变，只把某个行业的总权重压到 cap 以下）。
R43 的追加诊断（`PREREG_EVENT_R43.md` §11.1）显示 2025-09-01→09-04 的 3 天回撤里
**电子一个行业占 38.7%** —— 这正是「权重上限」要处理的形态。

机制（预注册 §4 冻结）：
  A 权重层水填式上限：太大行业缩到 cap，省出的质量按比例还给「未触顶」行业，迭代至收敛
  B 权重层 + 不重分配：缺口留现金（Σw < 1）
  C 选股层 refill：行业超 cap 就不再选入，空位用次高分其他行业补
  D 行业等权：每个行业总权重 1/K，行业内 invvol

只读产物，不改任何基线。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r45_indcap_lab.py
输出：hermes_bridge/out/r45_indcap_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
sys.path.insert(0, str(HERE / "scripts"))

import r29_candidates as R29  # noqa: E402
from r29_candidates import (  # noqa: E402
    COST_RATE,
    HOLD,
    IS_RANGE,
    M_POS,
    OFFSETS,
    OOS_RANGE,
    bh_fdr,
    causal_ladder,
    deflated_sharpe,
    metrics_from_daily,
    run_candidate,
    tstat,
    vol_matrix,
    window_mask,
)
from r34_external_lab import pct_rank  # noqa: E402
from r35_valuation_lab import restrict  # noqa: E402
from r40_neutral_lab import ind_demean  # noqa: E402
from r41_fullu_lab import diag_of, load_log_float_mv, turnover  # noqa: E402
from r42_swlab import build_sw_industry  # noqa: E402

BASE_COST = R29.COST_RATE          # 0.0014 往返
GROUP_UNKNOWN = -1.0               # NaN 行业归入「未知」一组，同样受 cap 约束（预注册 §4）


# ───────────────────────── 机制 A/B：权重层上限 ─────────────────────────
def ind_cap_weights(w: np.ndarray, ind_k: np.ndarray, cap: float,
                    redistribute: bool = True) -> tuple[np.ndarray, dict]:
    """水填式行业权重上限。

    w        : (k,) 已归一化到 Σ=1
    ind_k    : (k,) 行业编号；NaN → 归入 GROUP_UNKNOWN
    cap      : 单行业权重上限；`cap >= 1` 表示不约束（用于 I2 空 cap 对照）
    redistribute : True = 缺口按比例还给未触顶行业；False = 缺口留现金

    返回 (w2, info)。info 含 bound / infeasible / n_groups。
    不变量：redistribute=True 时 Σw2 == 1（误差 <1e-9）；False 时 Σw2 <= 1。
    """
    g = np.where(np.isfinite(ind_k), ind_k, GROUP_UNKNOWN)
    info = {"bound": False, "infeasible": False, "n_groups": int(np.unique(g).size)}
    if not np.isfinite(cap) or cap >= 1.0:
        return w, info

    w = np.asarray(w, dtype="float64").copy()
    groups = np.unique(g)

    # 可行性：组数 × cap < 1 → 不可能在 Σ=1 下满足全部上限 → 全部压到 cap，余额留现金
    if redistribute and groups.size * cap < 1.0 - 1e-9:
        info["infeasible"] = True
        info["bound"] = True
        for gg in groups:
            idx = np.flatnonzero(g == gg)
            s = w[idx].sum()
            if s > cap:
                w[idx] *= cap / s
        return w, info

    for _ in range(100):
        sums = np.array([w[g == gg].sum() for gg in groups])
        over = sums > cap + 1e-12
        if not over.any():
            break
        info["bound"] = True
        freed = 0.0
        under = np.ones(w.size, dtype=bool)
        for gg, s, o in zip(groups, sums, over):
            if not o:
                continue
            idx = np.flatnonzero(g == gg)
            freed += float(s - cap)
            w[idx] *= cap / s
            under[idx] = False
        if not redistribute:
            # 缺口留现金：不再分配
            continue
        rest = np.flatnonzero(under)
        if rest.size == 0:
            break
        rs = float(w[rest].sum())
        if rs > 0:
            w[rest] += freed * (w[rest] / rs)
        else:
            w[rest] += freed / rest.size
    return w, info


# ───────────────────────── 机制 D：行业等权 ─────────────────────────
def ind_equal_weights(w_raw: np.ndarray, ind_k: np.ndarray) -> np.ndarray:
    """每个行业总权重 1/K（K = 当期出现的行业数），行业内按原始权重比例。

    w_raw 只需相对大小（调用方传入未归一化的 invvol 权重）。
    """
    g = np.where(np.isfinite(ind_k), ind_k, GROUP_UNKNOWN)
    groups = np.unique(g)
    K = groups.size
    out = np.zeros(w_raw.size)
    for gg in groups:
        idx = np.flatnonzero(g == gg)
        s = w_raw[idx].sum()
        if not np.isfinite(s) or s <= 0:
            out[idx] = (1.0 / K) / idx.size
        else:
            out[idx] = (1.0 / K) * (w_raw[idx] / s)
    return out


# ───────────────────────── 带 cap 的 cohort 模拟 ─────────────────────────
def simulate_cap(ret, score, vol, offset, hold, m_pos, mode, exposure,
                 ind=None, cap=None, redistribute=True, refill=False,
                 ind_eq=False, sticky=1.0):
    """`r29.simulate` 的 cap 版：选股/暴露/成本口径逐行保持一致。

    与 `simulate` 的差异只在权重（或 refill 时的选股）。默认参数下（cap=None）
    必须与 `simulate` **逐位**相同 —— 这是 I2/I6 的断言。
    """
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    held: list[int] = []
    st = {"sum_w": [], "bound": 0, "infeasible": 0, "n_groups": [], "max_share": []}

    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])]

        if refill:
            # 机制 C：选股层 cap —— 行业超 cap 就不再选入，空位用次高分其他行业补
            max_cnt = max(1, int(cap * m_pos))
            keep, cc = [], {}
            for s in order:
                if len(keep) >= m_pos:
                    break
                gg = ind[t][s] if ind is not None else GROUP_UNKNOWN
                gg = gg if np.isfinite(gg) else GROUP_UNKNOWN
                if cc.get(gg, 0) >= max_cnt:
                    continue
                keep.append(int(s))
                cc[gg] = cc.get(gg, 0) + 1
            top = np.array(keep[:m_pos], dtype="int64")
        else:
            k_hold = min(int(m_pos * sticky), order.size)
            keep_pool = set(order[:k_hold].tolist())
            keep = [s for s in held if s in keep_pool]
            for s in order[: min(m_pos, order.size)]:
                if len(keep) >= m_pos:
                    break
                if s not in keep:
                    keep.append(s)
            top = np.array(keep[:m_pos], dtype="int64")
        held = top.tolist()
        if top.size == 0:
            continue

        if mode == "equal":
            w = np.ones(top.size)
        elif mode == "invvol":
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        elif mode == "riskscore":
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), np.maximum(row[top], 1e-6) / v, np.nan)
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        else:
            raise ValueError(mode)
        s = w.sum()
        if not np.isfinite(s) or s <= 0:
            continue

        if ind_eq and ind is not None:
            w = ind_equal_weights(w, ind[t][top])
            sw = float(w.sum())
            if not np.isfinite(sw) or sw <= 0:
                continue
            w = w / sw          # 行业等权后再归一（Σ=1）
            st["n_groups"].append(int(np.unique(np.where(np.isfinite(ind[t][top]),
                                                         ind[t][top], GROUP_UNKNOWN)).size))
            st["max_share"].append(float(max(
                sum(w[np.where(np.isfinite(ind[t][top]), ind[t][top], GROUP_UNKNOWN) == gg].tolist())
                for gg in np.unique(np.where(np.isfinite(ind[t][top]), ind[t][top], GROUP_UNKNOWN)))))
        else:
            w = w / s
            if cap is not None and ind is not None:
                w, info = ind_cap_weights(w, ind[t][top], cap, redistribute=redistribute)
                if info["bound"]:
                    st["bound"] += 1
                if info["infeasible"]:
                    st["infeasible"] += 1
                st["n_groups"].append(info["n_groups"])
                gk = np.where(np.isfinite(ind[t][top]), ind[t][top], GROUP_UNKNOWN)
                st["max_share"].append(float(max(
                    w[gk == gg].sum() for gg in np.unique(gk))))

        st["sum_w"].append(float(w.sum()))
        end_i = min(t + 1 + hold, ny)
        blk = x[t + 1:end_i][:, top]
        e = exposure[t + 1:end_i]
        acc[t + 1:end_i] += (blk @ w) * e
        cnt[t + 1:end_i] += 1
        acc[t + 1] -= COST_RATE

    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    de = np.abs(np.diff(np.nan_to_num(exposure, nan=0.0),
                        prepend=np.nan_to_num(exposure, nan=0.0)[0]))
    st_out = {
        "sum_w_mean": float(np.mean(st["sum_w"])) if st["sum_w"] else float("nan"),
        "sum_w_min": float(np.min(st["sum_w"])) if st["sum_w"] else float("nan"),
        "cap_bound_frac": float(st["bound"] / len(st["sum_w"])) if st["sum_w"] else 0.0,
        "cap_infeasible_frac": float(st["infeasible"] / len(st["sum_w"])) if st["sum_w"] else 0.0,
        "n_groups_p50": float(np.median(st["n_groups"])) if st["n_groups"] else float("nan"),
        "max_share_p50": float(np.median(st["max_share"])) if st["max_share"] else float("nan"),
        "max_share_max": float(np.max(st["max_share"])) if st["max_share"] else float("nan"),
        "n_rebal": len(st["sum_w"]),
    }
    return out - COST_RATE * de * (cnt > 0), st_out


def run_candidate_cap(cand: dict, data: dict, vol: np.ndarray) -> dict:
    """跑 5 offset × (IS, OOS)，与 `run_candidate` 同结构，额外回传 cap 统计。"""
    ret, dates = data["ret"], data["dates"]
    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    is_runs, oos_runs, is_daily, oos_daily = [], [], [], []
    stats = []
    for off in OFFSETS:
        d, st = simulate_cap(ret, cand["score"], vol, off, cand.get("hold", HOLD),
                             cand.get("m_pos", M_POS), cand.get("mode", "invvol"),
                             cand["exposure"], ind=cand.get("ind"), cap=cand.get("cap"),
                             redistribute=cand.get("redistribute", True),
                             refill=cand.get("refill", False),
                             ind_eq=cand.get("ind_eq", False),
                             sticky=cand.get("sticky", 1.0))
        di, do = d[is_m], d[oos_m]
        is_runs.append(metrics_from_daily(di))
        oos_runs.append(metrics_from_daily(do))
        is_daily.append(di)
        oos_daily.append(do)
        stats.append(st)

    def avg(runs, key):
        vals = [r[key] for r in runs if np.isfinite(r[key])]
        return float(np.mean(vals)) if vals else float("nan")

    return {
        "name": cand["name"], "desc": cand["desc"],
        "is": {k: avg(is_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos": {k: avg(oos_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos_calmar_min": float(min(r["calmar"] for r in oos_runs)),
        "oos_runs": oos_runs,
        "is_daily_mean": np.mean(np.vstack(is_daily), axis=0),
        "oos_daily_mean": np.mean(np.vstack(oos_daily), axis=0),
        "exposure_mean": float(np.nanmean(cand["exposure"])),
        "cap_stats": {
            "sum_w_mean": float(np.mean([s["sum_w_mean"] for s in stats])),
            "sum_w_min": float(np.min([s["sum_w_min"] for s in stats])),
            "cap_bound_frac": float(np.mean([s["cap_bound_frac"] for s in stats])),
            "cap_infeasible_frac": float(np.mean([s["cap_infeasible_frac"] for s in stats])),
            "n_groups_p50": float(np.median([s["n_groups_p50"] for s in stats])),
            "max_share_p50": float(np.median([s["max_share_p50"] for s in stats])),
            "max_share_max": float(np.max([s["max_share_max"] for s in stats])),
        },
    }


def run_with_cost_cap(cand: dict, data: dict, vol: np.ndarray, mult: float) -> dict:
    old = R29.COST_RATE
    try:
        R29.COST_RATE = BASE_COST * mult
        return run_candidate_cap(cand, data, vol)
    finally:
        R29.COST_RATE = old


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

    logmv = load_log_float_mv(dates, syms)
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    u0_rank, mv_rank = pct_rank(u0_score), pct_rank(logmv)
    c20_score = restrict(u0_rank - mv_rank, np.isfinite(u0_rank) & np.isfinite(mv_rank))
    ind, ist = build_sw_industry(dates, syms)
    print(f"C20 覆盖 {np.isfinite(c20_score).mean()*100:.2f}% | SW L1 {ist['n_industry']} 类",
          flush=True)
    c42_score = restrict(ind_demean(c20_score, ind, int(ist["n_industry"]), 3),
                         np.isfinite(c20_score))

    data = {"ret": ret, "dates": dates}

    # ── 对照 ──
    c00 = run_candidate({"name": "C00_baseline", "desc": "基线 u150",
                         "score": base_score, "exposure": exp_dual}, data, vol)
    c20 = run_candidate({"name": "C20_u0_size", "desc": "R41·H01（u0+规模中性）",
                         "score": c20_score, "exposure": exp_dual}, data, vol)
    c42r = run_candidate({"name": "C42_r42_h01", "desc": "R42·H01（+SW L1 行业 demean）",
                          "score": c42_score, "exposure": exp_dual}, data, vol)
    # I6：空 cap 对照（cap=None → 必须逐位等于 C20）
    c23 = run_candidate_cap({"name": "C23_empty_cap", "desc": "空 cap 对照（应等于 C20）",
                             "score": c20_score, "exposure": exp_dual,
                             "ind": ind, "cap": None}, data, vol)
    for nm, r in (("C00", c00), ("C20", c20), ("C42", c42r), ("C23", c23)):
        print(f"{nm:4s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f}", flush=True)
    i6 = abs(c23["oos"]["calmar"] - c20["oos"]["calmar"])
    print(f"I6 空 cap 对照 |C23−C20| = {i6:.2e}", flush=True)

    # ── 十条假设（预注册 §4 冻结）──
    cands = [
        {"name": "H01_cap30", "desc": "权重层 cap 0.30（重分配）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.30},
        {"name": "H02_cap25", "desc": "权重层 cap 0.25（重分配）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.25},
        {"name": "H03_cap20", "desc": "权重层 cap 0.20（重分配，主假设）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.20},
        {"name": "H04_cap15", "desc": "权重层 cap 0.15（重分配）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.15},
        {"name": "H05_cap10", "desc": "权重层 cap 0.10（重分配，极端）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.10},
        {"name": "H06_cap20_cash", "desc": "cap 0.20 不重分配（缺口留现金）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.20,
         "redistribute": False},
        {"name": "H07_cap20_c42", "desc": "cap 0.20 套在 C42 基础分上",
         "score": c42_score, "exposure": exp_dual, "ind": ind, "cap": 0.20},
        {"name": "H08_cap20_refill", "desc": "选股层 cap 0.20（refill）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.20, "refill": True},
        {"name": "H09_cap25_refill", "desc": "选股层 cap 0.25（refill）",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "cap": 0.25, "refill": True},
        {"name": "H10_ind_eq", "desc": "行业等权（每行业 1/K）+ 行业内 invvol",
         "score": c20_score, "exposure": exp_dual, "ind": ind, "ind_eq": True},
    ]

    results = []
    for c in cands:
        r = run_with_cost_cap(c, data, vol, 1.0)
        r["diag"] = diag_of(c["score"])
        tno, tann = turnover(c["score"], OFFSETS[0], HOLD, M_POS)
        r["turnover_pct"], r["annual_turnover"] = float(tno), float(tann)
        for mult in (1.0, 2.0, 4.0):
            rr = run_with_cost_cap(c, data, vol, mult)
            r.setdefault("cost_calmar", {})[f"x{mult:g}"] = float(rr["oos"]["calmar"])
        r["delta_vs_C20"] = float(r["oos"]["calmar"] - c20["oos"]["calmar"])
        r["pool_collapsed"] = bool(r["diag"]["cand_per_day_median"] < 50)
        r["cost_viable"] = bool(r["cost_calmar"]["x4"] >= 1.0)
        r["mdd_ok"] = bool(r["oos"]["mdd"] >= c00["oos"]["mdd"])
        results.append(r)
        print(f"{r['name']:20s} OOS {r['oos']['cagr']*100:6.2f}% MDD {r['oos']['mdd']*100:6.2f}% "
              f"Calmar {r['oos']['calmar']:6.3f} | ΔC20 {r['delta_vs_C20']:+6.3f} "
              f"| 换手 {tno*100:5.1f}% | C×4 {r['cost_calmar']['x4']:6.3f} "
              f"| binds {r['cap_stats']['cap_bound_frac']*100:5.1f}% "
              f"| Σw {r['cap_stats']['sum_w_mean']:.4f}", flush=True)

    n_trials = len(results)
    pv_c00 = [tstat(r["oos_daily_mean"] - c00["oos_daily_mean"])[1] for r in results]
    pv_c20 = [tstat(r["oos_daily_mean"] - c20["oos_daily_mean"])[1] for r in results]
    sig_c00, sig_c20 = bh_fdr(pv_c00, q=0.10), bh_fdr(pv_c20, q=0.10)
    for r, p0, s0, p2, s2 in zip(results, pv_c00, sig_c00, pv_c20, sig_c20):
        r["vs_base_oos_p"] = float(p0)
        r["sig_bh_q0.10"] = bool(s0)
        r["vs_C20_oos_p"] = float(p2)
        r["sig_vs_C20_bh_q0.10"] = bool(s2)
        r["primary_effective"] = bool(s2 and r["delta_vs_C20"] > 0)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)
        d_c = r["oos"]["cagr"] - c20["oos"]["cagr"]
        d_m = abs(r["oos"]["mdd"]) - abs(c20["oos"]["mdd"])
        r["pareto"] = {"d_cagr_pp": float(d_c * 100), "d_mdd_pp": float(d_m * 100),
                       "mdd_improved": bool(d_m < 0),
                       "pure_diversification": bool(d_m < 0 and d_c < -0.005)}

    payload = {
        "prereg": "hermes_bridge/PREREG_INDCAP_R45.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE), "offsets": list(OFFSETS),
                     "hold": HOLD, "m_pos": M_POS, "cost_roundtrip": BASE_COST,
                     "baseline": "C00 (u150)", "base_for_cap": "C20 (= R41·H01)"},
        "primary_criterion": "vs C20 配对检验（ΔCalmar>0 且 p<0.05 且 BH q=0.10 通过）",
        "vs_base_is_reference_only": True,
        "mechanism": {"unknown_group": GROUP_UNKNOWN,
                      "note": "NaN 行业归入「未知」一组，同样受 cap 约束"},
        "controls": {
            "C00": {"oos": c00["oos"], "oos_calmar_min": c00["oos_calmar_min"],
                    "diag": diag_of(base_score)},
            "C20": {"oos": c20["oos"], "oos_calmar_min": c20["oos_calmar_min"],
                    "diag": diag_of(c20_score)},
            "C42": {"oos": c42r["oos"], "oos_calmar_min": c42r["oos_calmar_min"]},
            "C23_empty_cap": {"oos": c23["oos"], "oos_calmar_min": c23["oos_calmar_min"],
                              "note": "I6：cap=None 必须等于 C20"},
        },
        "i6_abs_diff": float(i6),
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean", "oos_runs")}
                    for r in results],
        "correction": {"bh_q": 0.10, "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pv_c00)),
                       "n_sig_bh_vs_c00": int(sum(sig_c00)),
                       "n_sig_bh_vs_c20": int(sum(sig_c20)),
                       "n_primary_effective": int(sum(r["primary_effective"] for r in results)),
                       "note": "主判据 = vs-C20；vs-C00 仅参考（R43 §8.3 已证共享基准假象）"},
        "gates": {"empty_cap_tol": 0.02, "pool_min_cand_median": 50,
                  "cost_viable_x4_min_calmar": 1.0, "mdd_hard": float(c00["oos"]["mdd"])},
    }
    (OUT / "r45_indcap_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r45_indcap_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
