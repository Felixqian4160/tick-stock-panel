#!/usr/bin/env python3
"""生成 L3 Quant33/K8 固定年度池 (causal, 与代理评估同规则)

每年 12 月用前 L=3 个月 IC 窗口：
  保留: |IC| 横截面前 33% 分位档 (动态阈值)
  排序: ICIR 降序取前 K=8
  方向: mean(IC)>0 -> high, <0 -> low
输出: data/research/multiperiod_funnel_20261121/optimal_pools_causal_L3_quant33_k12.json
"""
import json, time
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026.parquet"
OUT_DIR = PROJ / "data/research/multiperiod_funnel_20261121"
L, K, QUANT = 3, 12, 0.33
t0 = time.time()

ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
MAT = wide.select(F).to_numpy().astype(np.float64)

pools = {}
for year in range(2015, 2027):
    dec = f"{year-1}-12"
    if dec not in M_IDX or M_IDX[dec] < L:
        pools[str(year)] = {}
        continue
    ti = M_IDX[dec]
    win = MAT[ti - L:ti]
    nw = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    icir = np.abs(mean) / np.maximum(std, 1e-6)
    ok = np.isfinite(icir) & (nw >= 1)
    aic = np.abs(mean)
    vals = np.sort(aic[ok])
    if len(vals) == 0:
        pools[str(year)] = {}
        continue
    cut = vals[max(int(len(vals) * (1 - QUANT) - 1), 0)]
    keep = ok & (aic >= cut)
    order = np.argsort(-icir)
    pool = {}
    for i in order:
        if not keep[i]:
            continue
        pool[F[i]] = 'high' if mean[i] > 0 else 'low'
        if len(pool) >= K:
            break
    pools[str(year)] = pool
    print(f"{year}: n_factors={len(pool)}", flush=True)

outf = OUT_DIR / "optimal_pools_causal_L3_quant33_k12.json"
outf.write_text(json.dumps({"L3": pools}, indent=1, ensure_ascii=False))
print(f"→ {outf} ({time.time()-t0:.0f}s)", flush=True)