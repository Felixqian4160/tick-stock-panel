#!/usr/bin/env python
"""R6-6：在相位分散基线上扫中档暴露 l1 —— 用掉回撤预算换收益，冲 B 档。

背景
----
R6-5 确认相位分散有效（IS Calmar 0.953→0.973，留一相位 5/5 稳健，去重持仓中位 46 只），
它把 MDD 从 −9.96% 压到 −9.76%（IS）、−6.80% 压到 −6.23%（OOS）——**释放了回撤预算**。

B 档需要 CAGR ≥20% 且 MDD ≤10%。当前相位分散版是 15.53%/−6.23%：回撤还有 3.8pp 余量，
而收益差 4.5pp。R5 曾测过 l1=0.6 在**单相位**下能到 20.24%/−8.88%，但被 IS 否决
（IS Calmar 0.674）。现在基线变了——相位分散本身压低了 MDD，l1 的 IS 代价可能同时下降。

本轮「一维改动」= 中档暴露 l1 ∈ {0.3, 0.45, 0.6}，组合方式固定为相位分散（R6-5），
其余沿用 R5 冠军。IS 选参（2020-2024），OOS 判定（2025-01-01~2026-12-16）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import r5_confirm as rc
from backtest_signals import COST_RATE, apply_exposure, metrics
from r5_weights import simulate_weighted, stock_vol

OUT = Path(__file__).resolve().parent.parent / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)


def gate_dual_l(b20, mom, l1):
    """双闸门，中档暴露取 l1（R5 冠军是 l1=0.3）。"""
    gb = np.where(b20 > rc.B_HI, 1.0, np.where(b20 > rc.B_LO, l1, 0.0))
    gm = np.where(mom > rc.M_HI, 1.0, np.where(mom > rc.M_LO, l1, 0.0))
    return np.minimum(gb, gm)


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    score = np.load(OUT / "_score_icw_w20.npy")
    b20, mom = rc.build_ctx(dates, raw_b)

    ports = [simulate_weighted(ret, score, k, 20, 50, rc.VOL, "invvol", 0.0) for k in OFFSETS]
    blend = np.mean(np.vstack(ports), axis=0)      # 相位分散（R6-5 新基线）

    rows = []
    for l1 in (0.3, 0.45, 0.6):
        w = gate_dual_l(b20, mom, l1)
        dw = np.abs(np.diff(np.r_[1.0, w]))
        po = apply_exposure(blend, w) - COST_RATE * dw
        mi, mo = metrics(po, dates, *IS), metrics(po, dates, *OOS)
        c_i = mi["cagr"] / abs(mi["mdd"]) if mi["mdd"] else None
        c_o = mo["cagr"] / abs(mo["mdd"]) if mo["mdd"] else None
        tier = "-"
        if mo["cagr"] >= 0.20 and abs(mo["mdd"]) <= 0.10:
            tier = "B"
        elif mo["cagr"] >= 0.15 and abs(mo["mdd"]) <= 0.08:
            tier = "A"
        rows.append({"l1": l1, "is_cagr": mi["cagr"], "is_mdd": mi["mdd"], "is_calmar": c_i,
                     "oos_cagr": mo["cagr"], "oos_mdd": mo["mdd"], "oos_sharpe": mo["sharpe"],
                     "oos_calmar": c_o, "tier": tier, "avg_exposure": float(np.mean(w))})
        print(f"  l1={l1:.2f} 均暴露 {np.mean(w):.3f} | IS {mi['cagr']:+.4f}/{mi['mdd']:+.4f} "
              f"C={c_i:+.3f} | OOS {mo['cagr']:+.4f}/{mo['mdd']:+.4f} "
              f"Sh={mo['sharpe']:+.3f} C={c_o:+.3f} → 档 {tier}")

    base = next(r for r in rows if r["l1"] == 0.3)
    best_is = max(rows, key=lambda r: r["is_calmar"] or -9)
    best_oos = max(rows, key=lambda r: r["oos_calmar"] or -9)
    out = {
        "round": "R6-6",
        "change": "中档暴露 l1 扫描（相位分散基线），单一维度",
        "baseline_l1": 0.3, "baseline_is_calmar": base["is_calmar"],
        "baseline_oos_calmar": base["oos_calmar"],
        "is_selected_l1": best_is["l1"],
        "verdict": (f"IS 选优 l1={best_is['l1']}（IS Calmar {best_is['is_calmar']:.3f}）；"
                    f"OOS 最优 l1={best_oos['l1']}（OOS Calmar {best_oos['oos_calmar']:.3f}，"
                    f"档 {best_oos['tier']}）"),
        "table": rows,
    }
    (OUT / "r6_l1.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print("\n[IS 选优]", out["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
