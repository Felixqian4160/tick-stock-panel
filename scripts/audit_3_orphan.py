#!/usr/bin/env python3
"""审计 3: 量化「孤儿持仓」影响。

定义: 持有期内 ext 覆盖率 <50% 的持仓 = 孤儿持仓(rank 为 null, 退出信号永不触发)。
比较: 覆盖率高的持仓 vs 孤儿持仓 的 pnl 贡献。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
CFG = "w60_K15L250_o0"
EXT = PROJ / f"data/ext_data/{CFG}/timeseries"

parts = sorted(EXT.glob("date=*"))
pdates = [p.name[5:] for p in parts]
# 预建 日期 -> {symbol} 索引
idx: dict[str, set[str]] = {}
for p in parts:
    f = pl.read_parquet(p / "part.parquet", columns=["symbol"])
    idx[p.name[5:]] = set(f["symbol"].to_list())
print(f"ext 索引 {len(idx)} 天\n")


def coverage(sym: str, ed: str, xd: str) -> tuple[int, int]:
    ds = [d for d in pdates if ed <= d <= xd]
    present = sum(1 for d in ds if sym in idx[d])
    return present, len(ds)


for path, lab in (("/tmp/rank_K15L250_m30_2324.json", "2023-2024"),
                  ("/tmp/rank_K15L250_m30.json", "2021-2022")):
    d = json.loads(Path(path).read_text())
    tr = d["trades"]
    print("=" * 70)
    print(f"{lab}  成交 {len(tr)} 笔")
    print("=" * 70)
    cov_hi, cov_lo = [], []
    for t in tr:
        pr, tot = coverage(t["symbol"], t["entry_date"], t["exit_date"])
        c = pr / tot if tot else 0
        (cov_hi if c >= 0.5 else cov_lo).append((t, c))
    def agg(g, name):
        if not g:
            print(f"  {name}: 0 笔")
            return
        pnl = sum(float(t.get("pnl_amount") or 0) for t, _ in g)
        win = sum(1 for t, _ in g if float(t.get("pnl_pct") or 0) > 0)
        dur = [t.get("duration") or 0 for t, _ in g]
        print(f"  {name}: {len(g)} 笔 ({len(g)/len(tr)*100:.1f}%)  "
              f"Σpnl {pnl:+,.0f}  胜率 {win/len(g)*100:.1f}%  持仓中位 {np.median(dur):.0f}天")
        return pnl
    p_hi = agg(cov_hi, "覆盖率≥50% (正常)")
    p_lo = agg(cov_lo, "覆盖率<50%  (孤儿: 退出信号失效)")
    total = sum(float(t.get("pnl_amount") or 0) for t in tr)
    print(f"  ---- 合计 Σpnl {total:+,.0f}")
    if p_lo is not None and total:
        print(f"  ** 孤儿持仓贡献了 Σpnl 的 {p_lo/total*100:.1f}% **")
    # 孤儿明细
    print(f"\n  孤儿持仓前 8 笔(按 pnl 绝对值):")
    for t, c in sorted(cov_lo, key=lambda x: -abs(float(x[0].get("pnl_amount") or 0)))[:8]:
        print(f"    {t['symbol']} 覆盖{c*100:5.1f}%  持{t.get('duration'):>4}天  "
              f"pnl {float(t.get('pnl_amount') or 0):+9.0f}  {t.get('pnl_pct'):+.2%}  退出={t.get('exit_reason')}")
    print()
