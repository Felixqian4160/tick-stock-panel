#!/usr/bin/env python3
"""审计 6: 修复后复验 —— 孤儿持仓是否消除 + 账本 + 时序 + 权重。"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
CFG = "w60_K15L250_o0"
EXT = PROJ / f"data/ext_data/{CFG}/timeseries"

parts = sorted(EXT.glob("date=*"))
idx: dict[str, set[str]] = {}
for p in parts:
    f = pl.read_parquet(p / "part.parquet", columns=["symbol", "rank"])
    # 有 rank 记录即可评估退出（rank 非空）
    idx[p.name[5:]] = set(f.filter(pl.col("rank").is_not_null())["symbol"].to_list())
pdates = sorted(idx)
print(f"ext 索引 {len(idx)} 天\n")

for path, lab in (("/tmp/fix3_2324.json", "2023-2024"), ("/tmp/fix3_2122.json", "2021-2022")):
    d = json.loads(Path(path).read_text())
    tr = d["trades"]
    v = np.array([float(x["value"]) for x in d["equity_curve"]])
    pnl = sum(float(t.get("pnl_amount") or 0) for t in tr)
    durs = [t.get("duration") or 0 for t in tr]
    pp = [float(t.get("position_pct") or 0) for t in tr if t.get("position_pct")]
    print("=" * 66)
    print(f"{lab}  成交 {len(tr)}")
    print(f"  账本对账 Σpnl {pnl:+,.2f} vs NAV增量 {v[-1]-v[0]:+,.2f}  差额 {(v[-1]-v[0])-pnl:+.2f}")
    same_e = sum(1 for t in tr if t.get("entry_signal_date") == t.get("entry_date"))
    same_x = sum(1 for t in tr if t.get("exit_signal_date") == t.get("exit_date")
                 and t.get("exit_reason") == "signal")
    print(f"  同日成交: 入场 {same_e}/{len(tr)}  信号退出 {same_x}/{len(tr)}  (均应为0)")
    print(f"  持仓天: 中位 {np.median(durs):.0f}  最长 {max(durs)}  (上限 60)")
    print(f"  权重: max {max(pp):.4f}  >4% 的笔数 {sum(1 for x in pp if x>0.04)}/{len(pp)}")

    # 孤儿持仓: 持有期内该股 rank 可评估的覆盖率
    low = 0
    for t in tr:
        ds = [x for x in pdates if t["entry_date"] <= x <= t["exit_date"]]
        pres = sum(1 for x in ds if t["symbol"] in idx[x])
        if ds and pres / len(ds) < 0.5:
            low += 1
    print(f"  孤儿持仓(rank可评估覆盖<50%): {low}/{len(tr)} ({low/len(tr)*100:.1f}%)  [修复前 9.9%/10.3%]")
