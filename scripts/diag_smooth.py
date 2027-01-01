#!/usr/bin/env python3
"""诊断: score 平滑能否提升排名黏性。

对 score 做 K 日移动平均后再排名, 测量 top-M 留存率。
若平滑显著提升留存 → 说明日度分数噪声大, 平滑是比滞回更有效的降换手手段。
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

print(f"{'平滑K':<7}{'2024留存':>10}{'2024持仓':>9}{'2025留存':>10}{'2025持仓':>9}{'2026留存':>10}{'2026持仓':>9}")
for K in (1, 3, 5, 10, 20):
    g = f
    if K > 1:
        g = g.with_columns(
            pl.col("score").rolling_mean(K, min_samples=1).over("symbol").alias("s"))
    else:
        g = g.with_columns(pl.col("score").alias("s"))
    g = g.with_columns(pl.col("s").rank("ordinal", descending=True).over("date").alias("r"))
    g = g.with_columns(pl.col("r").shift(1).over("symbol").alias("pr"))
    row = f"{K:<7}"
    for yr in ("2024", "2025", "2026"):
        s = g.filter((pl.col("yr") == yr) & pl.col("pr").is_not_null())
        ins = s.filter(pl.col("pr") <= M)
        ret = ins.filter(pl.col("r") <= M).height / ins.height if ins.height else float("nan")
        row += f"{ret*100:>9.1f}%{1/(1-ret) if ret<1 else float('inf'):>9.1f}"
    print(row)

# 平滑后的预测力是否还在 (避免"平滑=没信号")
print("\n平滑后 top30 超额 fwd20 (检验平滑是否损伤 alpha):")
FWD = 20
frames = []
for y in range(2024, 2027):
    p = PROJ / f"data/research/window_panels_20261215/panel_w60/{y}.parquet"
    if not p.exists():
        continue
    px = pl.read_parquet(p, columns=["symbol", "date", "close"])
    px = px.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
    px = px.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd"))
    frames.append(px.drop_nulls("fwd"))
px = pl.concat(frames)
base = f.join(px, on=["date", "symbol"], how="inner").drop_nulls("fwd")
for K in (1, 5, 10, 20):
    g = base if K == 1 else base.with_columns(
        pl.col("score").rolling_mean(K, min_samples=1).over("symbol").alias("score"))
    g = g.with_columns(pl.col("score").rank("ordinal", descending=True).over("date").alias("r"))
    top = g.filter(pl.col("r") <= 30).group_by("date").agg(pl.col("fwd").mean().alias("t"))
    mkt = g.group_by("date").agg(pl.col("fwd").mean().alias("m"))
    j = top.join(mkt, on="date")
    print(f"  K={K:>2}: top30 超额 {(j['t']-j['m']).mean()*100:+.3f}%  (n={j.height} 日)")
