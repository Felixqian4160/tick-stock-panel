#!/usr/bin/env python3
"""审计 7: 修复后的 ext 数据语义完整审计。

验证:
  A. 唯一键 / 无重复
  B. score 空值 ⟺ 不可交易
  C. rank 在可交易池内 1..n 连续, 与 score 严格反序
  D. 不可交易股票 rank 为 forward_fill 值(非 null, 除非从未可交易)
  E. 逐日覆盖: 全池股票数 vs 可交易股票数
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
CFG = "w60_K15L250_o0"
EXT = PROJ / f"data/ext_data/{CFG}/timeseries"

parts = sorted(EXT.glob("date=*"))
print(f"分区 {len(parts)}  {parts[0].name[5:]} ~ {parts[-1].name[5:]}")

f = pl.concat([
    pl.read_parquet(p / "part.parquet").with_columns(pl.lit(p.name[5:]).alias("date"))
    for p in parts
])
print(f"总行 {f.height:,}  列 {f.columns}")

# A
dup = f.height - f.select(["date", "symbol"]).unique().height
print(f"\nA. 重复 (date,symbol): {dup}  (应为 0)")

# B
tr = f.filter(pl.col("score").is_not_null())
nt = f.filter(pl.col("score").is_null())
print(f"B. 可交易 {tr.height:,} (单日中位 {int(tr.group_by('date').len()['len'].median())})")
print(f"   不可交易 {nt.height:,} (单日中位 {int(nt.group_by('date').len()['len'].median()) if nt.height else 0})")
print(f"   可交易 score 空 {tr['score'].null_count()}  不可交易 score 非空 {nt.filter(pl.col('score').is_not_null()).height}")

# C: 可交易 rank 连续性 + 反序
bad_seq = 0
bad_ord = 0
checked = 0
for p in parts[::30]:
    d = p.name[5:]
    sub = f.filter((pl.col("date") == d) & pl.col("score").is_not_null()).sort("score", descending=True)
    if sub.height == 0:
        continue
    checked += 1
    r = sub["rank"].to_numpy()
    if not (r.min() == 1 and r.max() == sub.height):
        bad_seq += 1
    if not np.all(np.diff(r) > 0):
        bad_ord += 1
print(f"\nC. 抽查 {checked} 天: rank 非 1..n 连续 {bad_seq} 天, 与 score 非严格反序 {bad_ord} 天")

# D: 不可交易 rank 非空率
if nt.height:
    nn = nt["rank"].null_count()
    print(f"\nD. 不可交易中 rank 为空: {nn:,}/{nt.height:,} ({nn/nt.height*100:.1f}%)")
    print(f"   (为空=该股此前从未可交易, 无法持有, 不影响退出)")

# E: 逐日
g = f.group_by("date").agg([
    pl.len().alias("n_all"),
    pl.col("score").is_not_null().sum().alias("n_tr"),
]).sort("date")
print(f"\nE. 逐日: 全池中位 {int(g['n_all'].median())}  可交易中位 {int(g['n_tr'].median())}  "
      f"最少可交易 {int(g['n_tr'].min())}")

# 抽样看一只曾为孤儿的股票
for sym in ("001227.SZ", "603077.SH"):
    s = f.filter(pl.col("symbol") == sym).sort("date")
    if s.height == 0:
        continue
    a = s.filter(pl.col("date") >= "2023-01-01")
    if a.height == 0:
        continue
    print(f"\n{sym}: {a.height} 行  rank空 {a['rank'].null_count()}  score空 {a['score'].null_count()}")
    if a["rank"].drop_nulls().len():
        print(f"   rank 范围 [{a['rank'].min():.0f}, {a['rank'].max():.0f}]")
    print(f"   不可交易天数 {a['score'].is_null().sum()} / {a.height} (占比 {a['score'].is_null().sum()/a.height*100:.0f}%)")
    # 关键: 一旦可交易过, 之后 rank 不应再为空
    first_tr = a.filter(pl.col("score").is_not_null())
    if first_tr.height:
        f0 = first_tr["date"][0]
        after = a.filter(pl.col("date") >= f0)
        print(f"   首次可交易 {f0} 之后 rank 空值: {after['rank'].null_count()} (应为 0)")
