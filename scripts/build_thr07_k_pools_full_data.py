#!/usr/bin/env python3
"""生成 L3 固定阈值 |IC|>=0.07 年度静态池（K=8/10/12/15），与 l3_opt_thr07_k12 基准同规则。

规则（与 save_optimal_monthly_series.py / 既有基准一致）：
  - 每年 12 月决策：用前 L=3 个月 IC 窗口（MAT[ti-L:ti]）
  - 保留：isfinite(icir) & n_windows >= L//2 & |mean_ic| >= 0.07
  - 排序：ICIR 降序，取前 K
  - 方向：mean_ic>0 -> high, else low

用法: backend/.venv/bin/python scripts/build_thr07_k_pools.py <K1> [K2 ...]
输出: data/research/multiperiod_funnel_20261121/l3_opt_thr07_{K}_pools_2014_2026_full_data.json
"""
import json, sys, time
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026_full_data.parquet"
OUT_DIR = PROJ / "data/research/multiperiod_funnel_20261121"
L, THR = 3, 0.07
KS = [int(x) for x in sys.argv[1:]] if len(sys.argv) > 1 else [8, 10, 12, 15]
t0 = time.time()

ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
MAT = wide.select(F).to_numpy().astype(np.float64)

def build_pool(K: int) -> dict:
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
        ok = np.isfinite(icir) & (nw >= L // 2) & (np.abs(mean) >= THR)
        order = np.argsort(-icir)
        pool = {}
        for i in order:
            if not ok[i]:
                continue
            pool[F[i]] = 'high' if mean[i] > 0 else 'low'
            if len(pool) >= K:
                break
        pools[str(year)] = pool
    return pools

for K in KS:
    pools = build_pool(K)
    outf = OUT_DIR / f"l3_opt_thr07_{K}_pools_2014_2026_full_data.json"
    outf.write_text(json.dumps(pools, ensure_ascii=False, indent=1))
    sizes = {y: len(v) for y, v in sorted(pools.items())}
    nonempty = sum(1 for s in sizes.values() if s > 0)
    print(f"K={K}: {outf.name} 非空年 {nonempty}/12 因子数分布 {sorted(set(sizes.values()))}", flush=True)

print(f"耗时 {time.time()-t0:.0f}s", flush=True)