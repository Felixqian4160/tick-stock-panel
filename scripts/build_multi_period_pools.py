#!/usr/bin/env python3
"""M0: 多周期独立筛选 — L3/L6/L9/L12 各自回看窗口生成 K12 池（干净同规则同 K）

规则（与 build_thr07_k_pools.py 完全一致，仅 L 可变）：
  - 每年 12 月决策：用前 L 个月 IC 窗口 MAT[ti-L:ti]
  - 保留：isfinite(icir) & n_windows >= L//2 (有效月门槛) & |mean_ic| >= 0.07
  - 排序：ICIR 降序，取前 KK
  - 方向：mean_ic>0 -> high, else low

用法: python scripts/build_multi_period_pools.py [KK]
输出: data/research/multiperiod_funnel_20261121/L3_multi_period_pools_20261123/lb{L}_k{KK}_pools.json
      + pool_overlap csv/json
"""
import json, sys, time
from pathlib import Path
from itertools import combinations

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026_full_data.parquet"
OUT_DIR = PROJ / "data/research/multiperiod_funnel_20261121/L3_multi_period_pools_20261123"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LOOKBACKS = [3, 6, 9, 12]
THR = 0.07
KK = int(sys.argv[1]) if len(sys.argv) > 1 else 12
t0 = time.time()

ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
MAT = wide.select(F).to_numpy().astype(np.float64)

print(f"IC 面板: {len(months)} 月 ({months[0]}~{months[-1]}), {len(F)} 因子, K={KK}")


def build_pool(L: int, K: int) -> dict:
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
        ok = np.isfinite(icir) & (nw >= max(1, L // 2)) & (np.abs(mean) >= THR)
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


# 各周期池 + IC 统计
all_pools = {}
ic_stats = {}
for L in LOOKBACKS:
    pools = build_pool(L, KK)
    all_pools[L] = pools
    outf = OUT_DIR / f"lb{L}_k{KK}_pools.json"
    outf.write_text(json.dumps(pools, ensure_ascii=False, indent=1))
    sizes = {y: len(v) for y, v in sorted(pools.items())}
    nonempty = sum(1 for s in sizes.values() if s > 0)
    print(f"L{L}: 非空年 {nonempty}/12, 因子数分布 {sorted(set(sizes.values()))}")

    # IC 分布（各年窗口 mean |IC| 的汇总）
    ics = []
    for year in range(2015, 2027):
        dec = f"{year-1}-12"
        if dec not in M_IDX or M_IDX[dec] < L:
            continue
        ti = M_IDX[dec]
        win = MAT[ti - L:ti]
        mean = np.nanmean(win, axis=0)
        ics.extend(np.abs(mean[np.isfinite(mean)]).tolist())
    ics = np.array(ics)
    ic_stats[L] = {
        'mean_abs_ic': float(np.mean(ics)),
        'median_abs_ic': float(np.median(ics)),
        'p90_abs_ic': float(np.percentile(ics, 90)),
        'n_ge_0.07': int(np.sum(ics >= 0.07)),
        'n_total': int(len(ics)),
    }
    print(f"   |IC| 分布: mean={ic_stats[L]['mean_abs_ic']:.4f} median={ic_stats[L]['median_abs_ic']:.4f} "
          f"p90={ic_stats[L]['p90_abs_ic']:.4f} |IC|>=0.07: {ic_stats[L]['n_ge_0.07']}/{ic_stats[L]['n_total']}")

# 重合度矩阵（逐年 + 汇总）
rows = []
for L1, L2 in combinations(LOOKBACKS, 2):
    for year in range(2015, 2027):
        p1 = set(all_pools[L1].get(str(year), {}).keys())
        p2 = set(all_pools[L2].get(str(year), {}).keys())
        if not p1 or not p2:
            continue
        common = p1 & p2
        dir_diff = [f for f in common if all_pools[L1][str(year)][f] != all_pools[L2][str(year)][f]]
        rows.append({
            'pair': f'L{L1}_vs_L{L2}', 'year': year,
            'n_L1': len(p1), 'n_L2': len(p2),
            'common': len(common),
            'overlap_pct': round(len(common) / max(len(p1), len(p2)) * 100, 1),
            'dir_changed': len(dir_diff),
        })

import csv
with open(OUT_DIR.parent / 'L3_multi_period_pool_overlap_20261123.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['pair', 'year', 'n_L1', 'n_L2', 'common', 'overlap_pct', 'dir_changed'])
    w.writeheader(); w.writerows(rows)

# 汇总
summary = {}
for pair in sorted(set(r['pair'] for r in rows)):
    pr = [r for r in rows if r['pair'] == pair]
    summary[pair] = {
        'mean_overlap_pct': round(float(np.mean([r['overlap_pct'] for r in pr])), 1),
        'full_match_years': sum(1 for r in pr if r['overlap_pct'] == 100.0),
        'dir_changed_total': sum(r['dir_changed'] for r in pr),
        'n_years': len(pr),
    }

out = {
    'lookbacks': LOOKBACKS, 'K': KK, 'threshold': THR,
    'ic_panel': str(ICF.name),
    'ic_stats': {f'L{L}': v for L, v in ic_stats.items()},
    'overlap_summary': summary,
    'pool_files': {f'L{L}': f'lb{L}_k{KK}_pools.json' for L in LOOKBACKS},
}
(OUT_DIR.parent / 'L3_multi_period_pool_overlap_20261123.json').write_text(
    json.dumps(out, ensure_ascii=False, indent=1))

print(f"\n=== 重合度汇总 ===")
for pair, s in summary.items():
    print(f"{pair}: 均值 {s['mean_overlap_pct']}%, 完全一致 {s['full_match_years']}/{s['n_years']} 年, 方向变化 {s['dir_changed_total']}")
print(f"\n耗时 {time.time()-t0:.0f}s → {OUT_DIR}")