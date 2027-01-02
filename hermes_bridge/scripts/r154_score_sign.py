#!/usr/bin/env python3
"""R154 —— 排序方向取反（-score）harness 评估。

用法：../backend/.venv/bin/python scripts/r154_score_sign.py
产物：out/r154_score_sign.json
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
    base = data["score"]
    neg = -base
    np.save(OUT / "_score_icw_w20_neg.npy", neg)
    res = {"round": "R154", "prereg": "PREREG_R154_SCORE_SIGN.md", "candidates": []}
    for name, sc in (("C00_baseline", base), ("R154_neg", neg)):
        r = run_candidate({"name": name, "desc": "score sign flip", "score": sc,
                           "exposure": exp_dual}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:14s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r154_score_sign.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
