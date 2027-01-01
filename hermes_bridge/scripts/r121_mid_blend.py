#!/usr/bin/env python3
"""R121 —— 中位因子 × 基线复合分混合（PREREG_R121_MID_BLEND.md）。

口径同 r29_candidates（C00）：score=逐日横截面 rank 百分位、invvol、m_pos=50、hold=20、
5 offset、双闸门、成本 0.0014。
用法：../backend/.venv/bin/python scripts/r121_mid_blend.py
产物：out/r121_mid_blend.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import causal_ladder, load, run_candidate, vol_matrix  # noqa: E402
from r117_mid_harness import build_scores  # noqa: E402

OUT = HERE / "out"
MID_FACTOR = "mid_quan_go_gapma"


def blend(a: np.ndarray, b: np.ndarray, wa: float) -> np.ndarray:
    return np.nan_to_num(a, nan=0.0) * wa + np.nan_to_num(b, nan=0.0) * (1.0 - wa)


def main() -> int:
    data = load()
    ret, dates = data["ret"], data["dates"]
    symbols = np.load(OUT / "_cache_symbols.npy")
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    base = data["score"]
    mid = build_scores(dates, symbols, MID_FACTOR)

    cands = [
        {"name": "C00_baseline", "desc": "基线 ICW + invvol + 双闸门", "score": base,
         "exposure": exp_dual},
        {"name": "H1_base0.5_mid0.5", "desc": f"base 0.5 + {MID_FACTOR} 0.5",
         "score": blend(base, mid, 0.5), "exposure": exp_dual},
        {"name": "H2_base0.7_mid0.3", "desc": f"base 0.7 + {MID_FACTOR} 0.3",
         "score": blend(base, mid, 0.7), "exposure": exp_dual},
    ]
    res = {"round": "R121", "prereg": "PREREG_R121_MID_BLEND.md",
           "harness": "r29_candidates 同口径（5 offset、IS 2020-24 / OOS 2025-26）",
           "candidates": []}
    for c in cands:
        r = run_candidate(c, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{r['name']:20s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")

    base_c = res["candidates"][0]
    for c in res["candidates"][1:]:
        c["d_oos_calmar"] = c["oos"]["calmar"] - base_c["oos"]["calmar"]
        c["d_oos_cagr"] = c["oos"]["cagr"] - base_c["oos"]["cagr"]
        c["d_oos_mdd"] = c["oos"]["mdd"] - base_c["oos"]["mdd"]

    (OUT / "r121_mid_blend.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
