#!/usr/bin/env python
# ruff: noqa: B905, N806
"""R29：≥10 条候选策略的统一评估 + 多重比较校正。

口径（与 R5/R6/R8 完全一致，便于与既有基线对比）
------------------------------------------------
- 收益矩阵 `out/_cache_ret.npy`（1927 交易日 × 1337 标的，日收益，PIT 宇宙内）
- 成本 COST_RATE = (fees 0.0002 + slip 0.0005) × 2 = 往返 0.0014
- IS  = 2020-01-01 ~ 2024-12-31（只用于选参）
- OOS = 2025-01-01 ~ 2026-12-11（只用于判定）
- 5 个 offset 各跑一遍取均值（不取最优）
- 暴露 = min(多个闸门阶梯) 映射到 [0,1]，纯多头、无杠杆

每条候选只改**一个**假设（单变量），改动的假设写进 desc。
所有候选共用一个 IS/OOS 划分，因此 N 条候选 = N 次多重比较。

多重比较校正
------------
1. BH-FDR：对「候选 vs 基线」的日收益差做 t 检验，取 q=0.10 控制假发现率
2. Deflated Sharpe Ratio（Bailey & López de Prado）：把「试了 N 次」和
   收益分布的偏度/峰度一起折进去，给出「扣除选择偏差后仍然显著」的概率
3. 报告校正前后显著数，明确假阳性风险

用法: ../backend/.venv/bin/python scripts/r29_candidates.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE  # noqa: E402
from r5_weights import stock_vol  # noqa: E402

OUT = BRIDGE / "out"
OFFSETS = (0, 1, 2, 3, 4)
HOLD = 20
M_POS = 50
IS_RANGE = ("2020-01-01", "2024-12-31")
OOS_RANGE = ("2025-01-01", "2026-12-11")


# ───────────────────────── 基础工具 ─────────────────────────
def apply_st_mask(score: np.ndarray) -> np.ndarray:
    """R77h（㉕ ②）：ST 日（PIT 名称时间轴）的 score 置 NaN —— 适配层排除 ST。

    TSP 核心 `paper.limit_pct()` 识别不了 ST 5% 涨跌停（R57 E13）。核心不改 →
    在适配层把 ST 从宇宙排除，使该缺口在策略执行路径上不可达。
    可用 ST_EXCLUDE=0 关闭（默认开），便于对照。
    """
    import os

    p = OUT / "_cache_st_mask.npy"
    if os.environ.get("ST_EXCLUDE", "1") == "0" or not p.is_file():
        return score
    m = np.load(p)
    if m.shape != score.shape:
        return score
    out = score.copy()
    out[m] = np.nan
    return out


def load() -> dict:
    return {
        "ret": np.load(OUT / "_cache_ret.npy"),
        "dates": np.array([str(d) for d in np.load(OUT / "_cache_dates.npy")]),
        "breadth": np.load(OUT / "_r5_breadth.npy"),
        "mom60": np.load(OUT / "_r5_mom60.npy"),
        "score": apply_st_mask(np.load(OUT / "_score_icw_w20.npy")),
    }


def vol_matrix(ret: np.ndarray, n: int = 60) -> np.ndarray:
    return stock_vol(ret, n)


def window_mask(dates: np.ndarray, rng: tuple[str, str]) -> np.ndarray:
    return (dates >= rng[0]) & (dates <= rng[1])


def metrics_from_daily(d: np.ndarray) -> dict:
    """年化 / MDD / Sharpe / Calmar。d = 日收益序列。"""
    d = np.asarray(d, dtype="float64")
    if d.size == 0:
        return {"cagr": float("nan"), "mdd": float("nan"),
                "sharpe": float("nan"), "calmar": float("nan")}
    nav = np.cumprod(1.0 + d)
    nav = np.r_[1.0, nav]
    years = d.size / 242.0
    cagr = float(nav[-1] ** (1.0 / years) - 1.0) if nav[-1] > 0 else float("nan")
    peak = np.maximum.accumulate(nav)
    mdd = float(np.min(nav / peak - 1.0))
    sd = float(np.std(d, ddof=1))
    sharpe = float(np.mean(d) / sd * np.sqrt(242)) if sd > 0 else float("nan")
    calmar = float(cagr / abs(mdd)) if mdd < 0 else float("nan")
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe, "calmar": calmar}


def exposure_from_ladder(v: np.ndarray, hi: float, mid: float) -> np.ndarray:
    """单闸门阶梯：>=hi → 1.0；>=mid → 0.3；否则 0。"""
    out = np.zeros_like(v, dtype="float64")
    out[v >= mid] = 0.3
    out[v >= hi] = 1.0
    return out


def causal_ladder(v: np.ndarray, hi: float, mid: float) -> np.ndarray:
    """**因果版**阶梯：把当日算出的信号滞后 1 日再用。

    为什么必须滞后
    --------------
    `v[i]`（breadth / mom60）是用 close[i] 算出来的。而 simulate 把
    `exposure[i]` 乘在第 i 日收益 `close[i]/close[i-1]-1` 上 —— 也就是说，
    直接用它等于「先看当天收盘价，再决定当天要不要持仓」，是前视。

    实测反例（2026-12-25，扩展轴 2010-2026）：不滞后时 score_gate 拿到
    CAGR 32.14% / Sharpe 2.29 / MDD −17.4%，而 score_nogate 只有 −0.15%
    / −76.5%。闸门本身不可能凭空造出 32 个百分点的年化，唯一解释就是
    它偷看了当天收盘。滞后 1 日后该数字大幅回落（见 r30_expand_backtest）。

    这条不变量由 tests/test_r30_causal.py::test_ladder_must_be_lagged 锁定。
    """
    lad = exposure_from_ladder(v, hi, mid)
    out = np.zeros_like(lad)
    out[1:] = lad[:-1]
    return out


# ───────────────────────── 模拟器 ─────────────────────────
def simulate(ret, score, vol, offset, hold, m_pos, mode, exposure, sticky=1.0):
    """带暴露的加权 cohort 模拟，返回逐日组合收益。

    sticky：真正的滞回。每期先保留「仍在 top(m_pos*sticky) 内」的已持有标的，
    剩余空位才从 top(m_pos) 里补；这样持仓数始终 ≤ m_pos，只是换手更慢。
    （早期实现把候选池直接放大到 m_pos*sticky，那是改集中度而不是滞回。）
    """
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    held: list[int] = []
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])]
        k_hold = min(int(m_pos * sticky), order.size)
        keep_pool = set(order[:k_hold].tolist())

        # 1) 先保留仍在放宽阈值内的已持有标的
        keep = [s for s in held if s in keep_pool]
        # 2) 用 top(m_pos) 补满，且不超过 m_pos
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
            # 分数 / 波动：偏好「分数高且波动低」，与纯逆波动不同（分母含分数）
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), np.maximum(row[top], 1e-6) / v, np.nan)
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        else:
            raise ValueError(mode)
        s = w.sum()
        if not np.isfinite(s) or s <= 0:
            continue
        w = w / s
        end = min(t + 1 + hold, ny)
        blk = x[t + 1:end][:, top]
        e = exposure[t + 1:end]
        acc[t + 1:end] += (blk @ w) * e
        cnt[t + 1:end] += 1
        acc[t + 1] -= COST_RATE
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    # 暴露变动成本：闸门每天都在变，若只扣入场成本就等于「免费调仓」。
    # 与 r5_exposure 同口径：COST_RATE × |Δe|（保守：按完整往返收费）。
    # 不 prepend 0：首日建仓的成本已经由上面的 cohort 入场成本（-COST_RATE）收过，
    # 再收一次就是重复计费（曾使与 r5_weights.simulate_weighted 的逐位对拍失败）。
    # 只在**有持仓的日子**收费：空仓日没有可交易的仓位，收费会凭空造出负收益
    # （实测：分数尚未生成的年份策略全程空仓，却出现 −0.5%/年的成本噪声）。
    de = np.abs(np.diff(np.nan_to_num(exposure, nan=0.0),
                        prepend=np.nan_to_num(exposure, nan=0.0)[0]))
    return out - COST_RATE * de * (cnt > 0)


def run_candidate(cand: dict, data: dict, vol: np.ndarray) -> dict:
    """跑 5 offset × (IS, OOS)，返回均值指标与逐 offset 明细。"""
    ret, dates = data["ret"], data["dates"]
    score = cand["score"]
    exposure = cand["exposure"]
    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)

    is_runs, oos_runs, is_daily, oos_daily = [], [], [], []
    for off in OFFSETS:
        d = simulate(ret, score, vol, off, cand.get("hold", HOLD),
                     cand.get("m_pos", M_POS), cand.get("mode", "invvol"),
                     exposure, cand.get("sticky", 1.0))
        di, do = d[is_m], d[oos_m]
        is_runs.append(metrics_from_daily(di))
        oos_runs.append(metrics_from_daily(do))
        is_daily.append(di)
        oos_daily.append(do)

    def avg(runs, key):
        vals = [r[key] for r in runs if np.isfinite(r[key])]
        return float(np.mean(vals)) if vals else float("nan")

    return {
        "name": cand["name"],
        "desc": cand["desc"],
        "is": {k: avg(is_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos": {k: avg(oos_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos_calmar_min": float(min(r["calmar"] for r in oos_runs)),
        "is_daily_mean": np.mean(np.vstack(is_daily), axis=0),
        "oos_daily_mean": np.mean(np.vstack(oos_daily), axis=0),
        "exposure_mean": float(np.nanmean(exposure)),
    }


metrics_from_daily = metrics_from_daily


# ───────────────────────── 统计工具 ─────────────────────────
def tstat(x: np.ndarray) -> tuple[float, float]:
    """返回 (t, 双尾 p)（正态近似）。"""
    x = np.asarray(x, dtype="float64")
    x = x[np.isfinite(x)]
    n = x.size
    if n < 3:
        return float("nan"), 1.0
    sd = x.std(ddof=1)
    if sd <= 0:
        return float("nan"), 1.0
    t = x.mean() / (sd / np.sqrt(n))
    # 正态近似（n 数百，足够）
    from math import erfc, sqrt

    p = float(erfc(abs(t) / sqrt(2)))
    return float(t), p


def bh_fdr(pvals: list[float], q: float = 0.10) -> list[bool]:
    """Benjamini-Hochberg：返回每个假设是否在 q 水平下被拒绝。"""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    thresh = [q * (rank + 1) / m for rank in range(m)]
    kmax = -1
    for rank, idx in enumerate(order):
        if pvals[idx] <= thresh[rank]:
            kmax = rank
    out = [False] * m
    for rank, idx in enumerate(order):
        if rank <= kmax:
            out[idx] = True
    return out


def deflated_sharpe(returns: np.ndarray, n_trials: int, sr_benchmark: float = 0.0) -> dict:
    """Deflated Sharpe Ratio（Bailey & López de Prado 2014）。

    DSR = Φ( ((SR - SR0) * sqrt(T-1)) / sqrt(1 - γ3*SR + (γ4-1)/4*SR²) )
    其中 SR0 由 n_trials 次独立试验的最大期望 Sharpe 给出。
    """
    from math import erf, sqrt

    r = np.asarray(returns, dtype="float64")
    r = r[np.isfinite(r)]
    T = r.size
    if T < 30:
        return {"dsr": float("nan"), "sr": float("nan"), "sr0": float("nan"), "T": T}
    sd = r.std(ddof=1)
    if sd <= 0:
        return {"dsr": float("nan"), "sr": float("nan"), "sr0": float("nan"), "T": T}
    sr = float(r.mean() / sd)          # 非年化，与 DSR 公式一致
    z = r - r.mean()
    g3 = float(np.mean(z ** 3) / (sd ** 3)) if sd > 0 else 0.0
    g4 = float(np.mean(z ** 4) / (sd ** 4)) if sd > 0 else 3.0

    # E[max SR] over N trials（独立正态近似）
    from math import e

    gamma = 0.5772156649
    n = max(int(n_trials), 2)
    e_max = (1 - gamma) * _norm_ppf(1 - 1.0 / n) + gamma * _norm_ppf(1 - 1.0 / (n * e))
    sr0 = float(sr_benchmark) * e_max if sr_benchmark else e_max / sqrt(242)

    denom = sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    zz = (sr - sr0) * sqrt(T - 1) / denom
    dsr = 0.5 * (1 + erf(zz / sqrt(2)))
    return {"dsr": float(dsr), "sr": sr, "sr0": sr0, "T": T,
            "skew": g3, "kurt": g4}


def _norm_ppf(p: float) -> float:
    """标准正态分位（Acklam 近似，精度 1e-9 足够）。"""
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = (-2 * np.log(p)) ** 0.5
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - pl:
        q = (-2 * np.log(1 - p)) ** 0.5
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def main() -> int:
    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    breadth = data["breadth"]
    mom60 = data["mom60"]
    base_score = data["score"]

    # ── 候选定义：每条只改一个假设 ──
    exp_dual = np.minimum(
        causal_ladder(breadth, 0.65, 0.20),
        causal_ladder(mom60, 0.00, -0.10),
    )
    full = np.ones(ret.shape[0])

    cands: list[dict] = [
        {"name": "C00_baseline", "desc": "基线：ICW 复合分 + 逆波动 + 双闸门（对照，不计入多重比较）",
         "score": base_score, "exposure": exp_dual},
        {"name": "C01_no_exposure", "desc": "消融：去掉双闸门（满仓）",
         "score": base_score, "exposure": full},
        {"name": "C02_equal_weight", "desc": "改等权（去掉逆波动加权）",
         "score": base_score, "exposure": exp_dual, "mode": "equal"},
        {"name": "C03_riskscore_weight", "desc": "权重改 分数/波动（风险调整分，非纯逆波动）",
         "score": base_score, "exposure": exp_dual, "mode": "riskscore"},
        {"name": "C04_sticky_1p5", "desc": "滞回：已持有标的可跌到 top75 才卖（sticky=1.5）",
         "score": base_score, "exposure": exp_dual, "sticky": 1.5},
        {"name": "C05_sticky_2", "desc": "滞回：sticky=2.0（top100 才卖）",
         "score": base_score, "exposure": exp_dual, "sticky": 2.0},
        {"name": "C06_hold30", "desc": "持有期 30 日（降低换手）",
         "score": base_score, "exposure": exp_dual, "hold": 30},
        {"name": "C07_m30", "desc": "持仓数 30（集中度提高）",
         "score": base_score, "exposure": exp_dual, "m_pos": 30},
        {"name": "C08_m100", "desc": "持仓数 100（分散度提高）",
         "score": base_score, "exposure": exp_dual, "m_pos": 100},
        {"name": "C09_L250", "desc": "因子 IC 回看窗改 250（更慢的因子切换）",
         "score": np.load(OUT / "_score_icw_w20_L250.npy"), "exposure": exp_dual},
        {"name": "C10_L40", "desc": "因子 IC 回看窗改 40（更快的因子切换）",
         "score": np.load(OUT / "_score_icw_w20_L40.npy"), "exposure": exp_dual},
        {"name": "C11_w120", "desc": "因子计算窗口改 120（长窗因子）",
         "score": np.load(OUT / "_score_icw_w120.npy"), "exposure": exp_dual},
        {"name": "C12_ens4", "desc": "四窗口分数等权集成",
         "score": np.load(OUT / "_score_ens4.npy"), "exposure": exp_dual},
    ]

    results = []
    for c in cands:
        r = run_candidate(c, data, vol)
        r["counts_as_trial"] = c["name"] != "C00_baseline"
        results.append(r)
        print(f"{r['name']:22s} IS {r['is']['cagr']*100:7.2f}% / Calmar {r['is']['calmar']:6.3f} | "
              f"OOS {r['oos']['cagr']*100:7.2f}% / MDD {r['oos']['mdd']*100:6.2f}% / "
              f"Calmar {r['oos']['calmar']:6.3f} | 暴露 {r['exposure_mean']:.2f}")

    base = next(r for r in results if r["name"] == "C00_baseline")
    trials = [r for r in results if r["counts_as_trial"]]
    n_trials = len(trials)

    # ── 多重比较：候选 vs 基线的日收益差 ──
    pvals = []
    for r in trials:
        diff = r["oos_daily_mean"] - base["oos_daily_mean"]
        _, p = tstat(diff)
        pvals.append(p)
    sig_raw = [p <= 0.05 for p in pvals]
    sig_bh = bh_fdr(pvals, q=0.10)

    for r, p, s0, s1 in zip(trials, pvals, sig_raw, sig_bh):
        r["vs_base_oos_p"] = float(p)
        r["sig_raw_0.05"] = bool(s0)
        r["sig_bh_q0.10"] = bool(s1)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)

    summary = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "protocol": {
            "is": list(IS_RANGE), "oos": list(OOS_RANGE),
            "offsets": list(OFFSETS), "hold": HOLD, "m_pos": M_POS,
            "cost_roundtrip": COST_RATE,
            "note": "5 offset 取均值不取最优；IS 只选参、OOS 只判定；单变量改动",
        },
        "n_candidates": len(results),
        "n_trials_for_correction": n_trials,
        "baseline": {"name": base["name"], "is": base["is"], "oos": base["oos"]},
        "results": [
            {k: v for k, v in r.items() if k not in ("is_daily_mean", "oos_daily_mean")}
            for r in results
        ],
        "correction": {
            "bh_q": 0.10,
            "n_sig_raw_0.05": int(sum(sig_raw)),
            "n_sig_bh": int(sum(sig_bh)),
            "note": ("BH-FDR 控制 q=0.10；DSR 用 n_trials 次试验做 Deflated，"
                     "dsr<0.95 表示扣除选择偏差后不显著"),
        },
    }
    (OUT / "r29_candidates.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print()
    print(f"候选 {len(results)} 条（计入校正 {n_trials} 条）")
    print(f"vs 基线：原始 p<=0.05 显著 {sum(sig_raw)} 条；BH-FDR(q=0.10) 显著 {sum(sig_bh)} 条")
    best = max(trials, key=lambda r: r["oos"]["calmar"] if np.isfinite(r["oos"]["calmar"]) else -9)
    print(f"OOS Calmar 最高: {best['name']} = {best['oos']['calmar']:.3f} "
          f"(DSR={best['dsr']['dsr']:.3f})")
    print("WROTE out/r29_candidates.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
