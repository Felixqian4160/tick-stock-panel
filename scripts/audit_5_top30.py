#!/usr/bin/env python3
"""审计 5: top-30 选股一致性 —— 策略实际消费的是 top30, 而非全池逐值。"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
CFG = "w60_K15L250_o0"
K, L, LAG, REBAL = 15, 250, 21, 20

ic = pl.read_parquet(RES / "ic_matrix_w60_433.parquet").sort("date")
facs = [c for c in ic.columns if c != "date"]
ic_np = ic.select(facs).to_numpy().astype(np.float64)
ic_dates = ic["date"].cast(pl.Utf8).to_list()
first_rebal = L + LAG

for d in ["2022-09-15", "2023-06-15", "2024-03-15", "2023-11-20", "2024-07-10"]:
    if d not in ic_dates:
        print(f"{d}: 不在 IC 矩阵"); continue
    r = ic_dates.index(d)
    if r < first_rebal:
        print(f"{d}: 暖机不足"); continue
    r_rebal = first_rebal + ((r - first_rebal) // REBAL) * REBAL
    win = ic_np[r_rebal - LAG - L: r_rebal - LAG]
    with np.errstate(all="ignore"):
        mu = np.nanmean(win, axis=0)
    valid = np.isfinite(mu)
    idx = np.argsort(-np.where(valid, np.abs(mu), -np.inf))[:K]
    idx = idx[np.isfinite(mu[idx])]
    w = mu[idx] / np.abs(mu[idx]).sum()
    sel = [facs[i] for i in idx]

    px = pl.read_parquet(RES / "panel_w60" / f"{d[:4]}.parquet",
                         columns=["symbol", "date", "close", "amount", *sel])
    px = px.with_columns(pl.col("date").cast(pl.Utf8)).filter(pl.col("date") == d)
    rk_all = px.with_columns([(pl.col(c).rank() / pl.col(c).count()).alias(c) for c in sel])
    f = rk_all.filter((pl.col("close") >= 3) & (pl.col("close") <= 300) & (pl.col("amount") >= 0.5e8))
    mat = np.where(np.isfinite(f.select(sel).to_numpy().astype(np.float64)),
                   f.select(sel).to_numpy().astype(np.float64), 0.5)
    sc = mat @ w
    mine = pl.DataFrame({"symbol": f["symbol"], "s": sc}).sort("s", descending=True).head(30)

    ext = (pl.read_parquet(PROJ / f"data/ext_data/{CFG}/timeseries/date={d}/part.parquet",
                           columns=["symbol", "score"])
           .sort("score", descending=True).head(30))
    a = set(mine["symbol"].to_list()); b = set(ext["symbol"].to_list())
    print(f"{d}: 我的 top30 ∩ ext top30 = {len(a & b)}/30  ({len(a&b)/30*100:.0f}%)  "
          f"重排 r_rebal={r_rebal}")
