#!/usr/bin/env python3
"""诊断: 按年测量 top-M 排名稳定性, 定位 2025-2026 换手失控原因。

指标:
  1. 次日留存率 = P(次日仍在 topM | 今日在 topM)  → 期望持仓天数 = 1/(1-留存)
  2. 边界穿越次数 (rank 从 <=M 到 >M 及反向)
  3. 排名自相关 (rank_t vs rank_{t-1} 的 Spearman)  → 排名有多"黏"
  4. 每日进出池子(churn)的股票数
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
SC = PROJ / "data/research/window_panels_20261215/score_w60_daily_K15_L250_o0.parquet"
M = 30

f = pl.read_parquet(SC).filter(pl.col("score").is_not_null())
f = f.with_columns(pl.col("date").str.slice(0, 4).alias("yr")).sort(["symbol", "date"])
f = f.with_columns([
    pl.col("rank").shift(1).over("symbol").alias("pr"),
    pl.col("date").shift(1).over("symbol").alias("pd"),
])

print(f"{'年份':<6}{'交易日':>7}{'留存率':>8}{'期望持仓':>9}{'出榜/日':>9}{'进榜/日':>9}{'rank自相关':>11}{'可交易中位':>10}")
for yr, sub in sorted(f.group_by("yr"), key=lambda x: x[0]):
    y = yr[0]
    s = sub.filter(pl.col("pr").is_not_null())
    if s.height == 0:
        continue
    inside = s.filter(pl.col("pr") <= M)
    stay = inside.filter(pl.col("rank") <= M).height
    ret = stay / inside.height if inside.height else float("nan")
    ndays = sub["date"].n_unique()
    out_per_day = s.filter((pl.col("pr") <= M) & (pl.col("rank") > M)).height / ndays
    in_per_day = s.filter((pl.col("pr") > M) & (pl.col("rank") <= M)).height / ndays
    # rank 自相关
    a = s["pr"].to_numpy(); b = s["rank"].to_numpy()
    rho = np.corrcoef(a, b)[0, 1] if len(a) > 10 else float("nan")
    med = int(sub.group_by("date").len()["len"].median())
    print(f"{y:<6}{ndays:>7}{ret*100:>7.1f}%{1/(1-ret) if ret<1 else float('inf'):>9.1f}"
          f"{out_per_day:>9.1f}{in_per_day:>9.1f}{rho:>11.3f}{med:>10}")

print("\n滞回方案: 进场 <=30, 出场 > 阈值, 按年算期望持仓天数")
print(f"{'年份':<6}" + "".join(f"{'出'+str(x):>9}" for x in (30, 40, 45, 60, 90)))
for yr, sub in sorted(f.group_by("yr"), key=lambda x: x[0]):
    s = sub.filter(pl.col("pr").is_not_null())
    if s.height == 0:
        continue
    row = f"{yr[0]:<6}"
    for sell in (30, 40, 45, 60, 90):
        g = s.filter(pl.col("pr") <= sell)
        r = g.filter(pl.col("rank") <= sell).height / g.height if g.height else float("nan")
        row += f"{1/(1-r) if r<1 else float('inf'):>9.1f}"
    print(row)
