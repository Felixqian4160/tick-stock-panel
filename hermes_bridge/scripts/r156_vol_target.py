#!/usr/bin/env python3
"""R156 —— 无闸门 + 波动率目标暴露（vol target）。

用法：../backend/.venv/bin/python scripts/r156_vol_target.py
产物：out/r156_vol_target.json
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


def vol_target_exposure(data: dict, target: float, win: int = 20) -> np.ndarray:
    """因果 vol targeting：用 t 之前（滞后 1 日）的已实现波动率。"""
    ret = data["ret"]
    dates = data["dates"]
    n = len(dates)
    # 用 baseline score 持仓（等权近似）的日收益 → 但这里用「无闸门全池等权」近似组合波动
    mkt = np.nanmean(ret, axis=1)
    v = np.zeros(n)
    for t in range(win, n):
        v[t] = np.nanstd(mkt[t - win:t], ddof=1) * np.sqrt(242.0)
    ex = np.ones(n)
    for t in range(win + 1, n):
        if v[t - 1] > 0:
            ex[t] = min(1.0, target / v[t - 1])
    return ex


def main() -> int:
    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    res = {"round": "R156", "prereg": "PREREG_R156_VOL_TARGET.md", "candidates": []}
    r0 = run_candidate({"name": "C00_baseline", "desc": "双闸门", "score": data["score"],
                        "exposure": exp_dual}, data, vol)
    r0.pop("is_daily_mean", None)
    r0.pop("oos_daily_mean", None)
    res["candidates"].append(r0)
    print(f"C00_baseline   IS {r0['is']['cagr']:7.2%} {r0['is']['calmar']:5.2f} | "
          f"OOS {r0['oos']['cagr']:7.2%} {r0['oos']['calmar']:5.2f} mdd {r0['oos']['mdd']:7.2%}")
    for tgt in (0.20, 0.15, 0.10):
        ex = vol_target_exposure(data, tgt)
        r = run_candidate({"name": f"R156_vt{int(tgt*100)}", "desc": f"vol target {tgt}",
                           "score": data["score"], "exposure": ex}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"R156_vt{int(tgt*100):<3d}    IS {r['is']['cagr']:7.2%} {r['is']['calmar']:5.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:5.2f} mdd {r['oos']['mdd']:7.2%} "
              f"exp {float(ex.mean()):.2f}")
    (OUT / "r156_vol_target.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
