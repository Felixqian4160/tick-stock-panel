"""检查闸门日 ext 分区里 score 是否为空 —— compute() 里 float(None) 会抛异常并静默退回等权。"""
import glob
import os

import polars as pl

BASE = "/media/felix/f/quant/tsp/tick-stock-panel/data/ext_data/w60_K30L250_o0_r60m5/timeseries"
parts = sorted(glob.glob(os.path.join(BASE, "date=*")))

for p in parts[::150]:
    df = pl.read_parquet(os.path.join(p, "part.parquet"))
    d = os.path.basename(p).replace("date=", "")
    n = df.height
    s_null = df["score"].null_count()
    r_null = df["rank"].null_count()
    mn = df["rank"].min()
    kind = "GATED" if mn is not None and mn > 1000 else "NORMAL"
    print(f"{d} {kind:6s} 行{n:4d} score空{s_null:4d} rank空{r_null:4d} rank[{mn},{df['rank'].max()}]")
