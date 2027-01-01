#!/usr/bin/env python3
"""R144 —— 带符号 IC 权重分数（_score_icw_w20_signed.npy）的 harness 评估。

用法：../backend/.venv/bin/python scripts/r144_eval.py
产物：out/r144_score_signed.json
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
    res = {"round": "R144", "prereg": "PREREG_R144_SIGNED_IC.md", "candidates": []}
    for name, fn in (("C00_baseline", "_score_icw_w20.npy"), ("R144_signed", "_score_icw_w20_signed.npy")):
        sc = np.load(OUT / fn)
        r = run_candidate({"name": name, "desc": f"score={fn}", "score": sc,
                           "exposure": exp_dual}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:14s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r144_score_signed.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
