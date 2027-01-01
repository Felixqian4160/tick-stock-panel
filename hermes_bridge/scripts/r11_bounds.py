#!/usr/bin/env python3
"""R11 ①：收益 ×10 的可行性上界分析（目标 OOS CAGR ≥ 190%）。

冻结口径：
  1 倍 = TSP 生产引擎 OOS 19.00%（custom_hb_r7_full + 等权，symbols=1337）
  10 倍 = 190%
本脚本只做**上界**，不改判据、不伪造数字。

三层上界（严格程度递减）：
  B0 结构上界  —— 完美预知每日单票 oracle。**恒真**，但极宽松，通常不排除任何目标。
  B1 宽度上界  —— IR ≤ IC·sqrt(M·252/hold)（IC≤1 恒真）× sigma_p。
                  **B1 依赖 sigma_p 实测值，不是严格上界**，必须给出 sigma_p 临界值。
  B2 现实上界  —— 把实测 IC 代进 B1。tail 口径才适用于尾部策略。

用法: ../backend/.venv/bin/python scripts/r11_bounds.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent
OUT = BRIDGE / "out"
sys.path.insert(0, str(HERE))

import r9_bounds as rb  # noqa: E402

TARGET_CAGR_PCT = 190.0     # 10 x 19.00% —— 单位一律「百分数」
BASELINE_CAGR_PCT = 19.00   # TSP 生产引擎 OOS 1 倍
M_BASE, HOLD_BASE = 50, 20


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")

    import audit_r7 as audit

    audit.DATES = dates
    vol = audit.stock_vol_indep(ret, 60)

    # ── B0：结构上界（恒真）──
    b0 = rb.oracle_cagr(ret)

    # ── B1：冻结口径 sigma_p ──
    ports = [audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, M_BASE, vol, "invvol"))
             for k in audit.OFFSETS]
    blend = np.mean(np.vstack(ports), axis=0)
    sigma_base = float(np.std(blend, ddof=1) * np.sqrt(252.0))

    ir1 = rb.ir_ceiling(1.0, M_BASE, HOLD_BASE)
    b1 = rb.b1_cagr(1.0, M_BASE, HOLD_BASE, sigma_base)
    sigma_crit = rb.critical_sigma_p(TARGET_CAGR_PCT, 1.0, M_BASE, HOLD_BASE)

    # ── B1 网格最大 ──
    m_grid = (20, 30, 40, 50, 60, 80, 100, 200, 500, 1000)
    hold_grid = (5, 10, 15, 20, 25, 30, 40)
    sig = rb._sigma_by_m(ret, score, m_grid, HOLD_BASE)
    grid = []
    for m in m_grid:
        for h in hold_grid:
            ir = rb.ir_ceiling(1.0, m, h)
            grid.append({"m_pos": m, "hold": h, "ir_ceiling": ir,
                         "sigma_p": sig[int(m)], "b1_cagr": ir * sig[int(m)],
                         "cagr_ceiling_pct": ir * sig[int(m)] * 100.0})
    grid.sort(key=lambda r: -r["b1_cagr"])
    b1_max = grid[0]

    # ── B2：实测 IC ──
    icm = rb.ic_measures(score, ret, m_pos=M_BASE, hold=HOLD_BASE, lag=21)
    ic_lin = min(max(icm["ic_linear"], 0.0), 1.0)
    ic_tail = min(max(icm["ic_tail"], 0.0), 1.0)
    b2_linear = rb.b1_cagr(ic_lin, M_BASE, HOLD_BASE, sigma_base)
    b2_base = rb.b1_cagr(ic_tail, M_BASE, HOLD_BASE, sigma_base)
    b2_max = max(rb.ir_ceiling(ic_tail, int(r["m_pos"]), int(r["hold"])) * r["sigma_p"] for r in grid)
    excess_ann = icm["excess_topm_per_hold"] * (252.0 / HOLD_BASE)

    # ── 目标换算 ──
    sh_req = rb.required_sharpe(TARGET_CAGR_PCT, sigma_base)
    ic_req_base = sh_req / ir1
    daily_req = rb.required_daily_return(TARGET_CAGR_PCT)

    # ── 判定（写死）──
    if b1_max["cagr_ceiling_pct"] < TARGET_CAGR_PCT:
        verdict = "R-不可达"
        action = "目标修订为「逼近 B2_max」，并把「10x 不可达」的证明写入 out/r11_bounds.md"
    elif b2_max * 100.0 < TARGET_CAGR_PCT:
        verdict = "R-结构可达但现实不可达"
        action = "目标修订为「逼近 B2_max」，并论证容量/成本/多重检验"
    else:
        verdict = "R-可达"
        action = "需给出该配置的完整逐笔证据后才允许保留 190% 目标"

    res = {
        "target_cagr_pct": TARGET_CAGR_PCT,
        "baseline_cagr_pct": BASELINE_CAGR_PCT,
        "baseline_source": "TSP 生产引擎 custom_hb_r7_full 等权 symbols=1337，OOS 2025-01-01~2026-12-11",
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
    (OUT / "r11_bounds.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"[B0 结构上界] oracle CAGR = {b0 * 100:,.1f}%（恒真，但不排除 {TARGET_CAGR_PCT:.0f}%）")
    print(f"[B1 宽度上界] M={M_BASE}/hold={HOLD_BASE}: IR(IC=1)={ir1:.2f}, "
          f"sigma_p={sigma_base * 100:.2f}% → CAGR ≤ {b1 * 100:.1f}%")
    print(f"              sigma_p 临界={sigma_crit * 100:.1f}%（需放大 {sigma_crit / sigma_base:.2f}x）⇒ 非严格上界")
    print(f"[B1 网格最大] M={b1_max['m_pos']}/hold={b1_max['hold']}: → {b1_max['cagr_ceiling_pct']:.1f}%")
    print(f"[B2 现实上界] IC_linear={icm['ic_linear']:.4f} / IC_tail={icm['ic_tail']:.4f}"
          f" → 基线 {b2_base * 100:.1f}% / 网格最大 {b2_max * 100:.1f}%")
    print(f"              top-{M_BASE} 每期超额={icm['excess_topm_per_hold'] * 100:+.3f}%"
          f" → 年化锚 {excess_ann * 100:+.2f}%（{icm['n_periods']} 期）")
    print(f"[目标换算] {TARGET_CAGR_PCT:.0f}% 需每日 {daily_req * 100:+.3f}%、Sharpe {sh_req:.1f}、"
          f"IC {ic_req_base:.2f}（IC≤1 ⇒ 合法={ic_req_base <= 1.0}）")
    print(f"[判定] {verdict} → {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
