#!/usr/bin/env python3
"""审计 2: 排名加权是否真的生效 + 超长持仓根因。

A. 同一天入场的一组持仓, position_pct 是否呈现排名梯度(应 6.45%→0.2%)
B. 超长持仓(>60日)的股票, 在其持有期内 ext 表是否有 rank(null 会导致退出信号永不触发)
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
CFG = "w60_K15L250_o0"
EXT = PROJ / f"data/ext_data/{CFG}/timeseries"


def main() -> int:
    d = json.loads(Path("/tmp/rank_K15L250_m30_2324.json").read_text())
    tr = d["trades"]

    print("=" * 70)
    print("A. 排名加权是否生效 (按入场日分组看权重梯度)")
    print("=" * 70)
    by_day = defaultdict(list)
    for t in tr:
        by_day[t["entry_date"]].append(float(t.get("position_pct") or 0))
    days = sorted(by_day)
    print(f"  入场日数 {len(days)}")
    for dd in days[1:4]:
        w = sorted(by_day[dd], reverse=True)
        print(f"  {dd}: n={len(w)}  权重 {[round(x,4) for x in w[:5]]} ... {[round(x,4) for x in w[-3:]]}")
        print(f"        sum={sum(w):.4f}  max/min={w[0]/w[-1] if w[-1]>0 else float('inf'):.2f}x")

    allw = [x for v in by_day.values() for x in v]
    print(f"\n  全体 position_pct: min {min(allw):.4f} max {max(allw):.4f} 中位 {np.median(allw):.4f}")
    # 等权理论值 = 1/30 = 0.03333
    near_eq = sum(1 for x in allw if abs(x - 1/30) < 0.0005)
    print(f"  ≈等权(1/30=0.03333)±0.0005 的笔数: {near_eq}/{len(allw)} ({near_eq/len(allw):.1%})")
    # 排名加权理论: 最大 30/465=0.0645, 最小 1/465=0.00215
    print(f"  排名加权理论: max 0.0645 min 0.00215  实测 max {max(allw):.4f} min {min(allw):.4f}")
    hi = sum(1 for x in allw if x > 0.040)
    print(f"  权重 >4%(排名前段应有) 的笔数: {hi}/{len(allw)} ({hi/len(allw):.1%})")

    print()
    print("=" * 70)
    print("B. 超长持仓根因: 持有期内 ext 是否缺 rank")
    print("=" * 70)
    long_tr = [t for t in tr if (t.get("duration") or 0) > 60]
    long_tr.sort(key=lambda x: -(x.get("duration") or 0))
    print(f"  持仓 >60 日: {len(long_tr)}/{len(tr)} 笔")
    for t in long_tr[:5]:
        sym = t["symbol"]; ed = t["entry_date"]; xd = t["exit_date"]
        # 读持有期内该股票的 ext 覆盖
        parts = sorted(EXT.glob("date=*"))
        dates = [p.name[5:] for p in parts if ed <= p.name[5:] <= xd]
        present = 0
        ranks = []
        for p in parts:
            dt = p.name[5:]
            if not (ed <= dt <= xd):
                continue
            f = pl.read_parquet(p / "part.parquet", columns=["symbol", "rank"])
            hit = f.filter(pl.col("symbol") == sym)
            if hit.height:
                present += 1
                ranks.append(float(hit["rank"][0]))
        print(f"  {sym} 持 {t.get('duration')} 天 ({ed}~{xd})  退出={t.get('exit_reason')}")
        print(f"      持有期交易日 {len(dates)}, ext 有记录 {present}, 覆盖率 {present/len(dates)*100 if dates else 0:.1f}%")
        if ranks:
            print(f"      rank: 最小 {min(ranks):.0f} 最大 {max(ranks):.0f} 末值 {ranks[-1]:.0f}")
        else:
            print("      ** 持有期内 ext 完全无记录 -> 退出信号永远无法触发 **")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
