#!/usr/bin/env python3
"""R155 —— 无闸门 + 更大持仓分散（m_pos 100/150）harness 评估。

用法：../backend/.venv/bin/python scripts/r155_nogate_spread.py
产物：out/r155_nogate_spread.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import causal_ladder, load, run_candidate, vol_matrix  # noqa: E402

OUT = HERE / "out"


def main() -> int:
    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    full = np.ones_like(exp_dual)
    cands = [
        ("C00_baseline", exp_dual, 50),
        ("H1_nogate_m100", full, 100),
        ("H2_nogate_m150", full, 150),
        ("H3_gate_m100", exp_dual, 100),
    ]
    res = {"round": "R155", "prereg": "PREREG_R155_NOGATE_SPREAD.md", "candidates": []}
    for name, ex, m in cands:
        r = run_candidate({"name": name, "desc": f"m_pos={m}", "score": data["score"],
                           "exposure": ex, "m_pos": m}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:16s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:5.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:5.2f} mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r155_nogate_spread.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
