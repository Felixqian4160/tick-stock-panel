"""R9 原则①：收益上界推导（三层：B0 结构 / B1 宽度 / B2 现实）。

三个上界的性质（写死，不许在执行中改口径）：
  B0 结构上界 —— **恒真**。纯多头、无杠杆、w>=0 且行和 <=1
                 => r^p_t = sum_j w_j r_j <= (max_j r_j) * sum_j w_j <= max_j r_j。
                 它只受涨跌停约束，数值极大，**不排除 1554%**。
  B1 宽度上界 —— IR = IC * sqrt(M*252/hold)，IC 是相关系数故 IC <= 1 **恒真**；
                 但 CAGR <= IR * sigma_p 里的 sigma_p 是**实测/估计值**，
                 所以 B1 **不是严格上界**，只对给定 sigma_p 成立。
                 必须同时报告 sigma_p 临界值：sigma_p_crit = target / IR_ceiling。
  B2 现实上界 —— 把实测 IC 代入同一公式，得到「可得信息下」的天花板。

产物：out/r9_bounds.json（供 out/r9_bounds.md 引用）
用法：../backend/.venv/bin/python scripts/r9_bounds.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "out"

TARGET_CAGR_PCT = 1554.0     # 100 x 15.54% —— 对外一律用「百分数」作单位
BASELINE_CAGR_PCT = 15.54    # R7 定稿 1 倍
TOL = 1e-12

# 冻结口径（与 R7 定稿一致，不许改）
M_BASE, HOLD_BASE = 50, 20
COST_RT = 0.0014


def structural_bound_holds(ret: np.ndarray, w: np.ndarray) -> bool:
    """B0：非负权重、行和 <=1 => 组合日收益 <= 当日个股最大收益。"""
    ret = np.asarray(ret, dtype=float)
    w = np.asarray(w, dtype=float)
    if ret.shape != w.shape:
        raise ValueError(f"ret{w.shape} 与 w{ret.shape} 形状不一致")
    if (w < -TOL).any():
        return False                      # 负权重 = 做空，不满足前提
    if (np.nansum(w, axis=1) > 1.0 + TOL).any():
        return False                      # 行和 >1 = 杠杆，不满足前提
    port = np.nansum(w * ret, axis=1)
    with np.errstate(all="ignore"):
        mx = np.nanmax(np.where(np.isfinite(ret), ret, -np.inf), axis=1)
    mx = np.where(np.isfinite(mx), mx, 0.0)
    return bool(np.all(port <= mx + TOL))


def oracle_cagr(ret: np.ndarray) -> float:
    """完美预知·每日单票 oracle 的 CAGR = prod(1 + max_j r_j)^(252/T) - 1。"""
    ret = np.asarray(ret, dtype=float)
    with np.errstate(all="ignore"):
        mx = np.nanmax(np.where(np.isfinite(ret), ret, -np.inf), axis=1)
    mx = np.where(np.isfinite(mx), mx, 0.0)
    if mx.size == 0:
        return float("nan")
    nav = float(np.prod(1.0 + mx))
    yrs = mx.size / 252.0
    return nav ** (1.0 / yrs) - 1.0 if (yrs > 0 and nav > 0) else float("nan")


def ir_ceiling(ic: float, m_pos: int, hold: int) -> float:
    """IR <= IC * sqrt(M*252/hold)。IC 是相关系数 => IC in [0,1] 是恒真约束。"""
    if not (0.0 <= ic <= 1.0):
        raise ValueError(f"IC 是相关系数，必须落在 [0,1]，收到 {ic}")
    if m_pos <= 0 or hold <= 0:
        raise ValueError(f"m_pos/hold 必须为正，收到 {m_pos}/{hold}")
    return float(ic * np.sqrt(m_pos * 252.0 / hold))


def b1_cagr(ic: float, m_pos: int, hold: int, sigma_p: float) -> float:
    """B1 的 CAGR 上界 = IR_ceiling * sigma_p（线性依赖 sigma_p，故非严格上界）。

    返回小数（0.258 = 25.8%）。
    """
    if sigma_p < 0:
        raise ValueError(f"sigma_p 不能为负，收到 {sigma_p}")
    return ir_ceiling(ic, m_pos, hold) * float(sigma_p)


def critical_sigma_p(target_cagr_pct: float, ic: float, m_pos: int, hold: int) -> float:
    """B1 越过 target 所需的 sigma_p 临界值（target 以百分数给出：1554.0 -> 15.54）。"""
    return float(target_cagr_pct) / 100.0 / ir_ceiling(ic, m_pos, hold)


def required_sharpe(cagr_pct: float, sigma_p: float) -> float:
    """达到该 CAGR 所需 Sharpe = CAGR / sigma_p（CAGR 以百分数给出）。"""
    if sigma_p <= 0:
        raise ValueError(f"sigma_p 必须为正，收到 {sigma_p}")
    return (cagr_pct / 100.0) / float(sigma_p)


def required_daily_return(cagr_pct: float) -> float:
    """CAGR -> 所需每日净收益：(1+CAGR)^(1/252) - 1。"""
    return float(1.0 + cagr_pct / 100.0) ** (1.0 / 252.0) - 1.0


def _rank_ic(a: np.ndarray, b: np.ndarray) -> float:
    """两组数的 rank（Spearman）相关系数。"""
    ra = a.argsort().argsort().astype(float)
    rb = b.argsort().argsort().astype(float)
    ra -= ra.mean()
    rb -= rb.mean()
    den = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / den) if den > 0 else float("nan")


def ic_measures(score: np.ndarray, ret: np.ndarray, m_pos: int = 50,
                hold: int = 20, lag: int = 21) -> dict:
    """三种 IC 口径（必须同时报，不得只挑一个）。

    linear : 全截面 rank IC —— 度量**单调**关系。已知该因子族对全池是 U 型，
             线性 IC 接近 0 甚至为负，**不能**用来给尾部策略定上界。
    tail   : 仅在打分 top-m_pos 内算 rank IC —— 尾部分布口径，与策略实际吃的区间一致。
    excess : top-M 等权组合相对**全截面等权**的每期（hold 日）超额收益均值。
    """
    ny = score.shape[0]
    lin: list[float] = []
    tl: list[float] = []
    ex: list[float] = []
    for t in range(0, ny - lag - hold):
        s = score[t]
        fwd = np.nansum(ret[t + lag:t + lag + hold], axis=0)
        ok = np.isfinite(s) & np.isfinite(fwd)
        if ok.sum() < 30:
            continue
        a, b = s[ok], fwd[ok]
        lin.append(_rank_ic(a, b))
        k = int(min(m_pos, a.size))
        top = np.argsort(-a)[:k]                       # 打分最高的 k 只
        rest = np.ones(a.size, dtype=bool)
        rest[top] = False
        if k >= 10 and rest.sum() >= 10:
            tl.append(_rank_ic(a[top], b[top]))
            ex.append(float(b[top].mean() - b.mean()))
    f = lambda v: float(np.nanmean(v)) if v else float("nan")   # noqa: E731
    return {"ic_linear": f(lin), "ic_tail": f(tl), "excess_topm_per_hold": f(ex),
            "n_periods": len(lin)}


def _sigma_by_m(ret: np.ndarray, score: np.ndarray, m_grid, hold: int, n_draw: int = 20) -> dict:
    """不同持仓数 M 下的组合年化波动（随机抽样等权组合，取中位）。"""
    ns = ret.shape[1]
    x = np.nan_to_num(ret, nan=0.0)
    rng = np.random.default_rng(7)
    out: dict[int, float] = {}
    for m in m_grid:
        mm = int(min(m, ns))
        vals = []
        for _ in range(n_draw):
            cols = rng.choice(ns, size=mm, replace=False)
            port = x[:, cols].mean(axis=1)          # 直接取均值，不分配 ny×ns 矩阵
            vals.append(float(np.std(port, ddof=1) * np.sqrt(252.0)))
        out[int(m)] = float(np.median(vals))
    return out


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")

    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import audit_r7 as audit

    audit.DATES = dates
    vol = audit.stock_vol_indep(ret, 60)

    # ── B0：结构上界（恒真，但不排除 1554%）──
    b0 = oracle_cagr(ret)

    # ── 冻结口径下的 sigma_p 与 B1 ──
    _w0, _cd0 = audit.build_weight_matrix(score, 0, M_BASE, vol, "invvol")
    ports = [audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, M_BASE, vol, "invvol"))
             for k in audit.OFFSETS]
    blend = np.mean(np.vstack(ports), axis=0)
    sigma_base = float(np.std(blend, ddof=1) * np.sqrt(252.0))

    ir1 = ir_ceiling(1.0, M_BASE, HOLD_BASE)
    b1 = b1_cagr(1.0, M_BASE, HOLD_BASE, sigma_base)
    sigma_crit = critical_sigma_p(TARGET_CAGR_PCT, 1.0, M_BASE, HOLD_BASE)

    # ── B1 在可行网格上的最大值 ──
    m_grid = (20, 30, 40, 50, 60, 80, 100, 200, 500, 1000)
    hold_grid = (5, 10, 15, 20, 25, 30, 40)
    sig = _sigma_by_m(ret, score, m_grid, HOLD_BASE)
    grid = []
    for m in m_grid:
        for h in hold_grid:
            ir = ir_ceiling(1.0, m, h)
            grid.append({"m_pos": m, "hold": h, "ir_ceiling": ir,
                         "sigma_p": sig[int(m)], "b1_cagr": ir * sig[int(m)],
                         "cagr_ceiling_pct": ir * sig[int(m)] * 100.0})
    grid.sort(key=lambda r: -r["b1_cagr"])
    b1_max = grid[0]

    # ── B2：实测 IC 代入（两种口径，尾部口径才适用） ──
    icm = ic_measures(score, ret, m_pos=M_BASE, hold=HOLD_BASE, lag=21)
    ic_lin = min(max(icm["ic_linear"], 0.0), 1.0)
    ic_tail = min(max(icm["ic_tail"], 0.0), 1.0)
    b2_linear = b1_cagr(ic_lin, M_BASE, HOLD_BASE, sigma_base)
    b2_base = b1_cagr(ic_tail, M_BASE, HOLD_BASE, sigma_base)
    b2_max = max((ir_ceiling(ic_tail, r["m_pos"], r["hold"]) * r["sigma_p"]) for r in grid)
    # 尾部超额口径的现实锚：每期超额 × 每年期数（不复利，保守）
    excess_ann = icm["excess_topm_per_hold"] * (252.0 / HOLD_BASE)

    # ── 目标换算 ──
    sh_req = required_sharpe(TARGET_CAGR_PCT, sigma_base)
    ic_req_base = sh_req / ir1                     # 冻结口径下需要的 IC
    daily_req = required_daily_return(TARGET_CAGR_PCT)

    # ── 判定（§1.1 修订规则，写死）──
    if b1_max["b1_cagr"] * 100.0 < TARGET_CAGR_PCT:
        verdict, action = "R-不可达", "目标修订为「逼近 B2_max」，并写入「100x 不可达」的证明"
    elif b2_max * 100.0 < TARGET_CAGR_PCT:
        verdict, action = "R-结构可达但现实不可达", "目标修订为「逼近 B2_max」，并论证容量/成本/多重检验"
    else:
        verdict, action = "R-可达", "需给出该配置的完整逐笔证据后才允许保留 1554% 目标"

    res = {
        "target_cagr_pct": TARGET_CAGR_PCT,
        "baseline_cagr_pct": BASELINE_CAGR_PCT,
        "required_daily_return_pct": daily_req * 100,
        "B0_structural_oracle_cagr_pct": b0 * 100,
        "B0_excludes_target": bool(b0 * 100 < TARGET_CAGR_PCT),
        "B1": {"ir_ceiling_ic1": ir1, "sigma_p_measured": sigma_base,
               "cagr_ceiling_pct": b1 * 100,
               "sigma_p_critical_for_target": sigma_crit,
               "sigma_p_multiple_needed": sigma_crit / sigma_base,
               "is_strict_bound": False,
               "note": "B1 线性依赖 sigma_p（实测/估计），只有 IC<=1 是恒真约束"},
        "B1_grid_max": {**b1_max, "cagr_ceiling_pct": b1_max["b1_cagr"] * 100},
        "B2": {"ic_linear": icm["ic_linear"], "ic_tail": icm["ic_tail"],
               "n_periods": icm["n_periods"],
               "cagr_ceiling_linear_pct": b2_linear * 100,
               "cagr_ceiling_tail_pct": b2_base * 100,
               "cagr_ceiling_max_pct": b2_max * 100,
               "excess_topm_per_hold": icm["excess_topm_per_hold"],
               "excess_annualized_pct": excess_ann * 100,
               "note": "linear 口径度量全截面单调性，对 U 型尾部分布不适用，仅作对照"},
        "required": {"sharpe_at_sigma_base": sh_req,
                     "ic_needed_at_base_config": ic_req_base,
                     "ic_is_valid_correlation": bool(ic_req_base <= 1.0)},
        "verdict": verdict,
        "action": action,
        "grid_top10": grid[:10],
    }
    (OUT / "r9_bounds.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"[B0 结构上界] 完美预知·每日单票 oracle CAGR = {b0 * 100:,.1f}%"
          f"（严格恒真，但远大于 {TARGET_CAGR_PCT:.0f}% ⇒ 不排除 100x）")
    print(f"[B1 宽度上界] M={M_BASE}/hold={HOLD_BASE}: IR_ceiling(IC=1) = {ir1:.2f}, "
          f"sigma_p = {sigma_base * 100:.2f}% → CAGR ≤ {b1 * 100:.1f}%")
    print(f"              sigma_p 临界值 = {sigma_crit * 100:.1f}%（需放大 "
          f"{sigma_crit / sigma_base:.1f}x 才越过 {TARGET_CAGR_PCT:.0f}%）⇒ B1 非严格上界")
    print(f"[B1 网格最大] M={b1_max['m_pos']}/hold={b1_max['hold']}: "
          f"IR={b1_max['ir_ceiling']:.1f}, sigma={b1_max['sigma_p'] * 100:.2f}% "
          f"→ CAGR ≤ {b1_max['cagr_ceiling_pct']:.1f}%")
    print(f"[B2 现实上界] IC_linear = {icm['ic_linear']:.4f}（全截面，U 型不适用）/"
          f" IC_tail = {icm['ic_tail']:.4f}（top-{M_BASE} 内）"
          f" → 基线 {b2_base * 100:.1f}% / 网格最大 {b2_max * 100:.1f}%")
    print(f"              top-{M_BASE} 每期超额 = {icm['excess_topm_per_hold'] * 100:+.3f}%"
          f" → 年化锚 {excess_ann * 100:+.2f}%（{icm['n_periods']} 期）")
    print(f"[目标换算] {TARGET_CAGR_PCT:.0f}% 需每日 {daily_req * 100:+.3f}%、"
          f"Sharpe {sh_req:.1f}、IC {ic_req_base:.2f}（IC≤1 ⇒ 合法={ic_req_base <= 1.0}）")
    print(f"[判定] {verdict} → {action}")
    print(f"[out] {OUT / 'r9_bounds.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
