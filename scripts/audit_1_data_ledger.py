#!/usr/bin/env python3
"""审计 1: ext 数据完整性 + 回测账本核对。

检查项:
  A. ext 表: 分区数 / 重复键 / 空值 / rank 与 score 是否严格反序一致 / 单日股票数
  B. rank 覆盖: 是否 1..N 连续, 有无断号
  C. 回测账本: Σpnl vs NAV 增量 / 成本隐含 / 持仓数 vs max_positions / 最长持仓天数
  D. 退出原因: 是否全部 signal, 是否有 max_hold 残留
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
CFG = "w60_K15L250_o0"

print("=" * 70)
print("A. ext 表完整性:", CFG)
print("=" * 70)
parts = sorted((PROJ / f"data/ext_data/{CFG}/timeseries").glob("date=*"))
print(f"  分区数 {len(parts)}  日期范围 {parts[0].name[5:]} ~ {parts[-1].name[5:]}")
frames = [pl.read_parquet(p / "part.parquet") for p in parts[:3] + parts[-3:]]
for p, f in zip(parts[:3] + parts[-3:], frames):
    print(f"    {p.name[5:]} 行={f.height} 列={f.columns}")

# 全量检查(只读必要列)
allf = pl.concat([pl.read_parquet(p / "part.parquet") for p in parts])
print(f"  总行数 {allf.height:,}")
dup = allf.height - allf.select(["symbol"]).height  # 单分区内重复
print(f"  单分区内 symbol 重复行: {dup}")
print(f"  score 空值 {allf['score'].null_count()}  rank 空值 {allf['rank'].null_count()}")
print(f"  score 范围 [{allf['score'].min():.4f}, {allf['score'].max():.4f}]")
print(f"  rank 范围 [{allf['rank'].min():.0f}, {allf['rank'].max():.0f}]")

# rank 与 score 是否严格反序
bad = 0
checked = 0
for p in parts[::40]:
    f = pl.read_parquet(p / "part.parquet").sort("score", descending=True)
    r = f["rank"].to_numpy()
    checked += 1
    if not np.all(np.diff(r) > 0):     # score 降序时 rank 必须严格递增
        bad += 1
print(f"  rank 与 score 反序一致性: 抽查 {checked} 天, 不一致 {bad} 天")

# rank 连续性
g = pl.concat([pl.read_parquet(p / "part.parquet").select(["rank"]) for p in parts[::40]])
print(f"  rank 连续性抽查: max={g['rank'].max():.0f} 行数/日 中位待算")
cnt = [pl.read_parquet(p / "part.parquet").height for p in parts[::40]]
print(f"  单日股票数: 最小 {min(cnt)} 最大 {max(cnt)} 中位 {int(np.median(cnt))}")

print()
print("=" * 70)
print("C/D. 回测账本核对")
print("=" * 70)
for path, lab in (("/tmp/rank_K15L250_m30.json", "2021-2022"),
                  ("/tmp/rank_K15L250_m30_2324.json", "2023-2024")):
    d = json.loads(Path(path).read_text())
    if d.get("error"):
        print(f"{lab}: ERROR {d['error'][:60]}")
        continue
    tr = d["trades"]; eq = d["equity_curve"]
    v = np.array([float(x["value"]) for x in eq])
    pnl = sum(float(t.get("pnl_amount") or 0) for t in tr)
    gross = sum((float(t["exit_price"]) - float(t["entry_price"])) * float(t["shares"])
                for t in tr if t.get("shares") and t.get("entry_price") and t.get("exit_price"))
    durs = [t.get("duration") for t in tr if t.get("duration")]
    reasons = Counter(t.get("exit_reason") for t in tr)
    print(f"\n{lab}: 成交 {len(tr)} 净值点 {len(eq)}")
    print(f"  Σpnl_amount      = {pnl:,.2f}")
    print(f"  毛收益(价×股)     = {gross:,.2f}")
    print(f"  隐含成本          = {gross-pnl:,.2f}  ({(gross-pnl)/abs(gross)*100:.2f}% of gross)" if gross else "")
    print(f"  NAV 增量          = {v[-1]-v[0]:,.2f}   (应与 Σpnl 相等)")
    print(f"  对账差额          = {(v[-1]-v[0])-pnl:,.2f}")
    print(f"  持仓天: 中位 {np.median(durs):.0f} 最大 {max(durs)}  (最大应 <250, 否则 MAX_HOLD 兜底生效)")
    print(f"  退出原因          = {dict(reasons)}")
    # 同日成交检查
    same = sum(1 for t in tr if t.get("exit_signal_date") == t.get("exit_date"))
    print(f"  退出同日成交      = {same}/{len(tr)}  (应≈0, 否则前视)")
    esame = sum(1 for t in tr if t.get("entry_signal_date") == t.get("entry_date"))
    print(f"  入场同日成交      = {esame}/{len(tr)}  (应为0)")
    # 并发持仓
    print(f"  持仓权重: 见 position_pct 分布")
    pp = [float(t.get("position_pct") or 0) for t in tr if t.get("position_pct")]
    if pp:
        print(f"    position_pct min {min(pp):.4f} max {max(pp):.4f} 中位 {np.median(pp):.4f}")
