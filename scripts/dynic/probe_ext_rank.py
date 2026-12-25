"""检查 ext 分区实际写进去的 rank 值，判断闸门是否真的落到数据里。"""
import glob
import os

import polars as pl

BASE = "/media/felix/f/quant/tsp/tick-stock-panel/data/ext_data/w60_K30L250_o0_r60m5/timeseries"
parts = sorted(glob.glob(os.path.join(BASE, "date=*")))
print(f"分区数 {len(parts)}  范围 {os.path.basename(parts[0])} ~ {os.path.basename(parts[-1])}")

# 抽样：每 200 个分区取一个，统计 rank 的最小值分布
n_gated = n_normal = 0
samples = []
for p in parts[::200]:
    df = pl.read_parquet(os.path.join(p, "part.parquet"))
    mn = df["rank"].min()
    mx = df["rank"].max()
    d = os.path.basename(p).replace("date=", "")
    if mn is not None and mn > 1000:
        n_gated += 1
        samples.append((d, "GATED", mn, mx, df.height))
    elif mn is not None and mn >= 1e8:
        n_gated += 1
        samples.append((d, "SENTINEL_1e9", mn, mx, df.height))
    else:
        n_normal += 1
        samples.append((d, "NORMAL", mn, mx, df.height))

print(f"\n抽样 {len(samples)} 天: 闸门 {n_gated} / 正常 {n_normal}")
for d, kind, mn, mx, h in samples[:12]:
    print(f"  {d}  {kind:12s} rank [{mn}, {mx}]  行 {h}")
