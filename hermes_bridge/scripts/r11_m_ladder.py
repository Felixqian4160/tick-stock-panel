#!/usr/bin/env python3
"""R11 附：M（持仓数）在 20~30 区间的等价版本评估。

背景：用户 2026-10-25 明确「选股控制在 20 只以内，否则不好手动下单」。
所以「20-30 只」不是 agent 自加的约束，需要给出该区间下的代价。

口径：本地矩阵模拟器（与 audit_r7 A2 同一实现），逆波动加权，hold=20，双闸门。
      IS = 2020-01-01~2024-12-31（只选参）；OOS = 2025-01-01~2026-12-11（只判定）。
      **TSP 侧 MAX_POS=50 写死，M 不可调** → 本表只能作为模拟器口径参考，
      实盘若改 M 必须在 TSP 里改策略常量并重新验证。

用法: ../backend/.venv/bin/python scripts/r11_m_ladder.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"
sys.path.insert(0, str(HERE))

import audit_r7 as audit  # noqa: E402

IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")


def main() -> int:
    audit.DATES = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    br = np.load(OUT / "_r5_breadth_raw.npy")
    mom = np.load(OUT / "_r5_mom60.npy")
    vol = audit.stock_vol_indep(ret, 60)
    xret = audit.prepare_ret(ret)
    w = audit.gate_indep(br, mom)

    rows = []
    for m in (20, 25, 30, 50):
        ports = {k: audit.simulate_indep_pretty(xret, *audit.wm_cached(score, k, m, vol, "invvol"))
                 for k in audit.OFFSETS}
        po = {k: audit.exposure_indep(p, w) for k, p in ports.items()}
        is_m = audit.m_agg([audit.m_metrics(p, audit.DATES, *IS) for p in po.values()])
        oos_m = audit.m_agg([audit.m_metrics(p, audit.DATES, *OOS) for p in po.values()])
        rows.append({"M": m, "is_cagr": is_m["cagr"], "is_mdd": is_m["mdd"],
                     "is_calmar": is_m["calmar"],
                     "oos_cagr": oos_m["cagr"], "oos_mdd": oos_m["mdd"],
                     "oos_calmar": oos_m["calmar"], "oos_sharpe": oos_m["sharpe"]})

    base = next(r for r in rows if r["M"] == 50)
    payload = {
        "discipline": {"IS": IS, "OOS": OOS, "note": "5 offset 均值；TSP 侧 M 不可调，仅模拟器口径"},
        "rows": rows,
        "cost_vs_50": {str(r["M"]): {"oos_cagr_pp": (r["oos_cagr"] - base["oos_cagr"]) * 100,
                                     "oos_mdd_pp": (r["oos_mdd"] - base["oos_mdd"]) * 100}
                       for r in rows},
        "conclusion": "M=20~30 的代价见 cost_vs_50：CAGR 与 MDD 同时变化，"
                      "不是免费的可操作化。若要 20 只实盘，必须在 TSP 里改 MAX_POS 并重跑 OOS。",
    }
    (OUT / "r11_m_ladder.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"{'M':>4} {'IS年化':>8} {'IS_MDD':>8} {'IS_Calmar':>10} {'OOS年化':>9} {'OOS_MDD':>9} {'OOS_Calmar':>11}")
    for r in rows:
        print(f"{r['M']:>4} {r['is_cagr']*100:>7.2f}% {r['is_mdd']*100:>7.2f}% "
              f"{r['is_calmar']:>10.3f} {r['oos_cagr']*100:>8.2f}% {r['oos_mdd']*100:>8.2f}% "
              f"{r['oos_calmar']:>11.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
