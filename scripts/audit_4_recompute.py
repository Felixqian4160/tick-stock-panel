#!/usr/bin/env python3
"""审计 4: 独立复算 score/rank, 与 ext 表逐值比对。

对一个日期 d:
  1. 在 IC 矩阵里定位 d 的行号 r
  2. 窗口 = [r-LAG-L, r-LAG), LAG=21, L=250
  3. mean IC -> |IC| 降序取 top15 -> 权重 = signed_ic / sum|ic|
  4. 读面板该日因子 -> 截面百分位 rank -> 加权平均 = score
  5. score 降序 = rank
  6. 与 ext 表 date=d 的分区逐值比对
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
CFG = "w60_K15L250_o0"
K, L, LAG = 15, 250, 21
CHECK_DATES = ["2023-06-15", "2024-03-15", "2022-09-15"]

ic = pl.read_parquet(RES / "ic_matrix_w60_433.parquet").sort("date")
facs = [c for c in ic.columns if c != "date"]
ic_np = ic.select(facs).to_numpy().astype(np.float64)
ic_dates = ic["date"].cast(pl.Utf8).to_list()

for d in CHECK_DATES:
    if d not in ic_dates:
        print(f"{d}: 不在 IC 矩阵日期里, 跳过")
        continue
    r = ic_dates.index(d)
    # 生成器逻辑: 非调仓日沿用"最近一次 <= d 的调仓日"的因子集
    # 调仓行号 = IC_L + OFFSET + LAG + 20k
    first_rebal = L + 0 + LAG
    if r < first_rebal:
        print(f"{d}: 暖机不足, 跳过")
        continue
    r_rebal = first_rebal + ((r - first_rebal) // 20) * 20
    if r_rebal - LAG - L < 0:
        print(f"{d}: 暖机不足, 跳过")
        continue
    win = ic_np[r_rebal - LAG - L: r_rebal - LAG]
    with np.errstate(all="ignore"):
        mu = np.nanmean(win, axis=0)
    valid = np.isfinite(mu)
    idx = np.argsort(-np.where(valid, np.abs(mu), -np.inf))[:K]
    idx = idx[np.isfinite(mu[idx])]
    w = mu[idx]; w = w / np.abs(w).sum()
    sel = [facs[i] for i in idx]

    # 面板
    year = d[:4]
    px = pl.read_parquet(RES / f"panel_w{L}".replace("panel_w250", "panel_w60") / f"{year}.parquet",
                         columns=["symbol", "date", "close", "amount", *sel])
    px = px.with_columns(pl.col("date").cast(pl.Utf8)).filter(pl.col("date") == d)
    # 复现生成器顺序: 先在**全池**算百分位, 再过滤
    rk_all = px.with_columns([(pl.col(c).rank() / pl.col(c).count()).alias(c) for c in sel])
    filtered = rk_all.filter((pl.col("close") >= 3) & (pl.col("close") <= 300) & (pl.col("amount") >= 0.5e8))
    mat = filtered.select(sel).to_numpy().astype(np.float64)
    mat = np.where(np.isfinite(mat), mat, 0.5)
    score = mat @ w
    mine = pl.DataFrame({"symbol": filtered["symbol"], "score_mine": score})
    mine = mine.with_columns(pl.col("score_mine").rank("ordinal", descending=True).alias("rank_mine"))

    ext = pl.read_parquet(PROJ / f"data/ext_data/{CFG}/timeseries/date={d}/part.parquet",
                          columns=["symbol", "score", "rank"])
    j = mine.join(ext, on="symbol", how="outer", coalesce=True)
    both = j.drop_nulls(["score_mine", "score"])
    print(f"\n=== {d} (r={r}, 暖机 {LAG+L} 行) ===")
    print(f"  选中因子 {len(sel)} 个, 权重和 {w.sum():.6f}")
    print(f"  我的行数 {mine.height}  ext 行数 {ext.height}  交集 {both.height}")
    if both.height:
        ds = (both["score_mine"] - both["score"]).abs()
        print(f"  score 最大绝对差 {ds.max():.3e}  中位 {ds.median():.3e}")
        dr = (both["rank_mine"] - both["rank"]).abs()
        print(f"  rank  最大绝对差 {dr.max():.0f}  不一致行数 {(dr>0).sum()}/{both.height}")
    only_mine = j.filter(pl.col("score").is_null()).height
    only_ext = j.filter(pl.col("score_mine").is_null()).height
    print(f"  仅我有 {only_mine} 只,  仅 ext 有 {only_ext} 只  (次新剔除差异, 属预期)")
