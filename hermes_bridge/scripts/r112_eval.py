#!/usr/bin/env python3
"""R112 —— 用 C00 harness 评估「标准化变体」的复合分。

用法：../backend/.venv/bin/python scripts/r112_eval.py --score _score_icw_w20_z3.npy
产物：out/r112_norm_variant.json（累加各变体结果）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import causal_ladder, load, run_candidate, vol_matrix  # noqa: E402

OUT = HERE / "out"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", required=True, help="out 下的 score 文件名")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()

    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    score = np.load(OUT / a.score)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    cand = {"name": a.name or Path(a.score).stem, "desc": f"score={a.score}",
            "score": score, "exposure": exp_dual}
    r = run_candidate(cand, data, vol)
    r.pop("is_daily_mean", None)
    r.pop("oos_daily_mean", None)

    p = OUT / "r112_norm_variant.json"
    res = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"round": "R112", "results": []}
    res["results"] = [x for x in res["results"] if x["name"] != r["name"]] + [r]
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(f"{r['name']:28s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
          f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())