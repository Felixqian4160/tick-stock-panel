#!/usr/bin/env python3
"""R14 前置③：三路交叉（TSP 18.71% vs 模拟器 15.51%）的逐因素定量分解。

方法：从模拟器基线（invvol / 连续缩放 / 20日齐换 / 集中成本）出发，
**单因素**逐级切换到 TSP 语义，每级只改一个维度：

  S0  模拟器基线                       : invvol   + 连续缩放 + lump 成本 + 20日齐换  → 15.51%
  S1  权重口径（invvol → equal）       : equal    + 连续缩放 + lump 成本
  S2  闸门口径（连续缩放 → 候选数截断）: equal    + trunc     + lump 成本
  S3  成本时点（lump → 逐笔换手费率）  : equal    + trunc     + turnover 成本
  S4  TSP 原生（trunc 定稿, 18.71%）   : 等权 + 截断 + 逐笔 + event-driven 执行
  → S4 − S3 = 执行（event-driven 滚动补仓）残差

贡献百分比 = Δ_i / (S4 − S0) × 100。**排序依赖**（先变哪个因素，其贡献更大），已披露。

产物：out/r14_threeway_decomp.json
用法：../backend/.venv/bin/python scripts/r14_threeway_decomp.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402

OUT = HERE / "out"
IS, OOS = bt.IS, bt.OOS
OFFSETS = (0, 1, 2, 3, 4)
SLOTS = 50
HOLD = 20
FEE_SIDE = 0.0002 + 0.0005   # 0.0007 单边（fees 0.0002 + 5bp 滑点）


def trunc_matrix(score, offset, gate, slots=SLOTS, hold=HOLD):
    """TSP trunc 语义：候选数 n=round(gate*50)，前 n 只等权 1/50（不是把 50 只 ×gate）。"""
    ny, ns = score.shape
    wmat = np.zeros((ny, ns))
    cd = np.zeros(ny, dtype=bool)
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        g = gate[t]
        if not np.isfinite(g) or g <= 0:
            continue
        n = round(g * slots)
        if n <= 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        n = min(n, ok.size)
        top = ok[np.argsort(-row[ok])[:n]]
        wmat[t + 1:min(t + 1 + hold, ny), top] = 1.0 / slots
        cd[t + 1] = True
    return wmat, cd


def turnover_cost(wmat, rate_side=FEE_SIDE):
    """逐笔换手成本：cost_d = rate_side * Σ_j |W_d,j − W_{d−1,j}|（含首日建仓）。"""
    prev = np.r_[np.zeros((1, wmat.shape[1])), wmat[:-1]]
    return rate_side * np.abs(wmat - prev).sum(axis=1)


def metrics_5off(fn, dates):
    per = [a.m_metrics(fn(k), dates, *OOS) for k in OFFSETS]
    return a.m_agg(per)


def main() -> int:
    dates, x, vol, br, mom = bt.load_core()
    sc = np.load(OUT / "_score_icw_w20_i19fix.npy")
    w_dual = a.gate_indep(br, mom)

    # S0 = 模拟器基线（R13 同口径）
    base = bt.seg_metrics(sc, x, vol, w_dual, dates, SLOTS, HOLD, "invvol")
    s0_cagr = base["oos"]["cagr"]

    # S1 = 权重口径 equal
    s1 = bt.seg_metrics(sc, x, vol, w_dual, dates, SLOTS, HOLD, "equal")
    s1_cagr = s1["oos"]["cagr"]

    # S2 = 闸门口径 trunc + equal（lump 成本）
    def f_s2(k):
        wmat, cd = trunc_matrix(sc, k, w_dual)
        port = (wmat * x).sum(axis=1)
        port[cd] -= a.COST_RT
        return port

    s2 = metrics_5off(f_s2, dates)
    s2_cagr = s2["cagr"]

    # S3 = 成本时点：turnover 逐笔成本（同 S2 权重）
    def f_s3(k):
        wmat, _ = trunc_matrix(sc, k, w_dual)
        port = (wmat * x).sum(axis=1)
        port -= turnover_cost(wmat)
        return port

    s3 = metrics_5off(f_s3, dates)
    s3_cagr = s3["cagr"]

    # S4 = TSP 实际
    tj = json.loads((OUT / "r12_tsp_final.json").read_text(encoding="utf-8"))
    tsp = tj["comparison"]["trunc"]["after_r12_i19fix"]
    s4_cagr = float(tsp["annual_return"])

    gap = s4_cagr - s0_cagr
    steps = [
        {"step": "S0→S1", "factor": "权重口径 invvol→equal", "before": s0_cagr, "after": s1_cagr,
         "delta_pp": (s1_cagr - s0_cagr) * 100},
        {"step": "S1→S2", "factor": "闸门口径 连续缩放→候选数截断", "before": s1_cagr, "after": s2_cagr,
         "delta_pp": (s2_cagr - s1_cagr) * 100},
        {"step": "S2→S3", "factor": "成本时点 lump→逐笔换手", "before": s2_cagr, "after": s3_cagr,
         "delta_pp": (s3_cagr - s2_cagr) * 100},
        {"step": "S3→S4", "factor": "执行 20日齐换→TSP event-driven 滚动补仓（残差）",
         "before": s3_cagr, "after": s4_cagr, "delta_pp": (s4_cagr - s3_cagr) * 100},
    ]
    for s in steps:
        s["contribution_pct"] = (s["delta_pp"] / (gap * 100)) * 100 if gap else None

    res = {
        "purpose": "R14 前置③：TSP 18.71% vs 模拟器 15.51% 的四因素定量分解（单因素逐级切换）",
        "caliber": {"oos": list(OOS), "5_offset_mean_for_sim": True,
                    "tsp": "out/r12_tsp_final.json comparison.trunc.after_r12_i19fix（单次引擎运行）",
                    "cost": "fees 0.0002 + slippage 5bp = 0.0007 单边 / 0.0014 往返"},
        "levels": {
            "S0": {"label": "模拟器基线 invvol+连续缩放+lump+20日齐换", "metrics": base["oos"]},
            "S1": {"label": "equal", "metrics": s1["oos"]},
            "S2": {"label": "equal+trunc", "metrics": s2},
            "S3": {"label": "equal+trunc+turnover_cost", "metrics": s3},
            "S4": {"label": "TSP 原生（trunc 定稿）", "cagr": s4_cagr,
                   "mdd": tsp.get("max_drawdown"), "sharpe": tsp.get("sharpe"),
                   "calmar": tsp.get("calmar")},
        },
        "gap_pp": gap * 100,
        "steps": steps,
        "notes": [
            "每一步只改一维；Δ 之和 = S4 − S0 精确成立（S4−S3 为残差=执行语义）。",
            "排序依赖：先切换的因素吞掉交互项贡献，换个顺序百分比会变（仅作分解，不作因果断言）。",
            "S4 是 TSP 原生单次回测（引擎相位由 event-driven 决定），S0–S3 是 5-offset 均值。",
            "turnover_cost 用 0.0007 单边 × Σ|ΔW|；TSP 用逐笔 fee+slip 实际收费（见 r14 item10）。",
        ],
    }
    (OUT / "r14_threeway_decomp.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    for s in steps:
        print(s["step"], s["factor"], round(s["delta_pp"], 2), "pp",
              round(s["contribution_pct"], 1), "%")
    print("gap", round(gap * 100, 2), "pp | WROTE out/r14_threeway_decomp.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
