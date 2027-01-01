#!/usr/bin/env python3
"""诊断：IC 回看窗口 L 如何影响因子选择的稳定性。

假设: L 太小时，mean IC 估计噪声大 → 每期选出的因子集几乎随机跳变 →
      投票失去"共识"意义 → 业绩崩坏。

指标:
  - 相邻调仓期 top-K 因子集的 Jaccard 重叠
  - 相邻调仓期权重的 L1 距离
  - 同一因子在相邻期的入选概率

用法: python -m dynic.diag_l_stability --w 60
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import polars as pl

from .stage2_score import build_schedule

PROJ = Path(__file__).resolve().parents[2]
RES = PROJ / "data" / "research" / "window_panels_20261215"


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def run(w: int, ks: list[int], ls: list[int]) -> int:
    ic_file = RES / f"ic_matrix_w{w}_433.parquet"
    if not ic_file.exists():
        print(f"缺少 IC 矩阵 {ic_file.name}")
        return 2
    ic = pl.read_parquet(ic_file).sort("date")
    print(f"W={w} IC 矩阵 {ic.height} 行  {ic['date'].min()}~{ic['date'].max()}\n")
    print(f"{'K':>4} {'L':>5} {'调仓期':>7} {'Jaccard':>9} {'权重L1':>9} {'首期日期':>12}")
    print("-" * 56)
    for k in ks:
        for l in ls:
            _, dates, sched = build_schedule(ic, k, l, 0)
            keys = sorted(sched)
            if len(keys) < 3:
                print(f"{k:>4} {l:>5} {'<3期':>7}")
                continue
            js, l1 = [], []
            for a, b in zip(keys, keys[1:]):
                fa, wa = sched[a]
                fb, wb = sched[b]
                js.append(jaccard(set(fa), set(fb)))
                m = {f: 0.0 for f in set(fa) | set(fb)}
                for f, v in zip(fa, wa):
                    m[f] += v
                for f, v in zip(fb, wb):
                    m[f] -= v
                l1.append(sum(abs(v) for v in m.values()))
            print(f"{k:>4} {l:>5} {len(keys):>7} {np.mean(js):>9.3f} {np.mean(l1):>9.3f} {keys[0]:>12}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="L 对因子选择稳定性的影响")
    ap.add_argument("--w", type=int, default=60, choices=[20, 60, 120, 250])
    ap.add_argument("--k", default="15,30")
    ap.add_argument("--l", default="20,25,60,120,250")
    a = ap.parse_args()
    return run(a.w, [int(x) for x in a.k.split(",")], [int(x) for x in a.l.split(",")])


if __name__ == "__main__":
    sys.exit(main())
