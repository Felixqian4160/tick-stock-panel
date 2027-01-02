#!/usr/bin/env python3
"""R153 —— 打分平滑（5 日滚动均值）harness 评估。

用法：../backend/.venv/bin/python scripts/r153_score_smooth.py
产物：out/r153_score_smooth.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import causal_ladder, load, run_candidate, vol_matrix  # noqa: E402

OUT = HERE / "out"


def smooth(sc: np.ndarray, w: int = 5) -> np.ndarray:
    """沿时间轴对每个标的做 w 日滚动的 nanmean（因果：只用 t-w+1..t）。"""
    _ny, ns = sc.shape
    out = np.full_like(sc, np.nan)
    for j in range(ns):
        col = sc[:, j]
        s = pl.Series(col)
        m = s.rolling_mean(w, min_samples=1).to_numpy()
        out[:, j] = m
    return out


def main() -> int:
    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    base = data["score"]
    sm = smooth(base, 5)
    np.save(OUT / "_score_icw_w20_sm5.npy", sm)
    res = {"round": "R153", "prereg": "PREREG_R153_SCORE_SMOOTH.md", "candidates": []}
    for name, sc in (("C00_baseline", base), ("R153_sm5", sm)):
        r = run_candidate({"name": name, "desc": "score smooth 5", "score": sc,
                           "exposure": exp_dual}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:14s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r153_score_smooth.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
