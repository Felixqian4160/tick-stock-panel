#!/usr/bin/env python3
"""R145b —— 安慰剂位移检验：open-exec 的改善（1.46 vs 1.33）是否只是噪声。

位移 shift: x'[t] = orr[t+shift]
  shift=1 → 「t 日收盘信号 → t+1 开盘成交」（R145 主结果）
  shift=2 → 安慰剂（多等一天开盘）
  shift=0 → 安慰剂（同日开盘）

若 shift=2 / shift=0 也显著改善（≈1.46）→ 改善只是噪声/结构性偏离，不是「T+1 开盘」的真实效应。
产物：out/r145b_placebo_shift.json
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


def shifted(x: np.ndarray, k: int) -> np.ndarray:
    """x 已是 shift=1 的矩阵；再做相对位移（x'[:-1]=orr[1:] 之类）。"""
    out = np.full_like(x, np.nan)
    if k == 1:
        return x
    if k == 2:
        out[:-1] = x[1:]
        return out
    if k == 0:
        out[1:] = x[:-1]
        return out
    raise ValueError(k)


def main() -> int:
    data = load()
    x = np.load(OUT / "_cache_ret_open.npy")
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    res = {"round": "R145b", "prereg": "PREREG_R145_EXEC_TIMING.md", "candidates": []}
    for name, ret in (("C00_close", data["ret"]),
                      ("shift1_R145", shifted(x, 1)),
                      ("shift2_placebo", shifted(x, 2)),
                      ("shift0_placebo", shifted(x, 0))):
        vol = vol_matrix(ret, 60)
        d2 = dict(data)
        d2["ret"] = ret
        r = run_candidate({"name": name, "desc": "placebo shift", "score": data["score"],
                           "exposure": exp_dual}, d2, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:16s} OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} "
              f"mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r145b_placebo_shift.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
