#!/usr/bin/env python3
"""诊断: 每日排名的边界稳定性。

若一只股票在 top30 内外的日度切换过于频繁, 则「每日按 rank>M 卖出」必然高换手,
与是否修复孤儿持仓无关 —— 这是设计问题, 需要滞回(hysteresis)。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
SC = PROJ / "data/research/window_panels_20261215/score_w60_daily_K15_L250_o0.parquet"

f = pl.read_parquet(SC).filter(pl.col("score").is_not_null())  # 只看可交易
f = f.sort(["symbol", "date"])
print(f"可交易行 {f.height:,} / 日期 {f['date'].n_unique()}")

M = 30
f = f.with_columns([
    (pl.col("rank") <= M).alias("in30"),
    pl.col("rank").shift(1).over("symbol").alias("prev_rank"),
])
f = f.drop_nulls("prev_rank")
n = f.height
cross_in = f.filter((pl.col("prev_rank") > M) & (pl.col("rank") <= M)).height
cross_out = f.filter((pl.col("prev_rank") <= M) & (pl.col("rank") > M)).height
print(f"\n连续两日(全市场所有股票):")
print(f"  从外进入 top30 : {cross_in:,}  ({cross_in/n*100:.2f}%)")
print(f"  从 top30 掉出   : {cross_out:,}  ({cross_out/n*100:.2f}%)")

# 只在 top30 内的股票: 次日仍在 top30 的概率 = 留存率
inside = f.filter(pl.col("prev_rank") <= M)
stay = inside.filter(pl.col("rank") <= M).height
print(f"\ntop30 留存率(次日仍在 top30): {stay/inside.height*100:.1f}%  (n={inside.height:,})")
print(f"  → 期望持仓天数 ≈ {1/(1-stay/inside.height):.1f} 天")

# 不同 M 的留存率
print("\n不同 M 的留存率:")
for m in (20, 30, 40, 60, 100):
    g = f.with_columns([
        (pl.col("prev_rank") <= m).alias("pin"),
        (pl.col("rank") <= m).alias("in"),
    ]).filter(pl.col("pin"))
    r = g.filter(pl.col("in")).height / g.height
    print(f"  M={m:>3}: 留存 {r*100:5.1f}%  → 期望持仓 {1/(1-r) if r<1 else float('inf'):5.1f} 天")

# 滞回方案: 卖出阈值放宽到 1.5M / 2M, 看留存
print("\n滞回方案(进入阈值 M=30, 卖出阈值放宽):")
for sell_m in (30, 40, 50, 60, 90):
    g = f.with_columns([
        (pl.col("prev_rank") <= sell_m).alias("pin"),
        (pl.col("rank") <= sell_m).alias("in"),
    ]).filter(pl.col("pin"))
    r = g.filter(pl.col("in")).height / g.height
    print(f"  卖出阈值 {sell_m:>3}: 留存 {r*100:5.1f}%  → 期望持仓 {1/(1-r) if r<1 else float('inf'):5.1f} 天")
