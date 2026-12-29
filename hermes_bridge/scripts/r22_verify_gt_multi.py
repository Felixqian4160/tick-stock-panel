#!/usr/bin/env python
# ruff: noqa: E702
"""R22-36：跨 12 个年份日期，把现盘 enriched 与原始管线备份逐位对拍。

只比 turnover_rate / consecutive_limit_ups / consecutive_limit_downs —— 这三列
不依赖 adj_factor，可以严格比对；OHLC 会因 12-23 15:35 的 adj_factor 日更而合法漂移。
"""
from __future__ import annotations

from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
GT = Path("/tmp/r22_gt/kline_daily_enriched")
CUR = REPO / "data" / "kline_daily_enriched"
COLS = ["turnover_rate", "consecutive_limit_ups", "consecutive_limit_downs"]


def main() -> int:
    dates = sorted(p.name.removeprefix("date=") for p in GT.glob("date=*"))
    if not dates:
        print("GT 目录为空"); return 1
    print(f"对拍 {len(dates)} 个日期")

    bad = 0
    for ds in dates:
        g = pl.read_parquet(GT / f"date={ds}" / "part.parquet").sort("symbol")
        c = pl.read_parquet(CUR / f"date={ds}" / "part.parquet").sort("symbol")
        if g.height != c.height:
            print(f"  ✗ {ds} 行数 {c.height} vs {g.height}"); bad += 1; continue
        diffs = []
        for col in COLS:
            if col not in g.columns or col not in c.columns:
                diffs.append((col, "缺列", 0)); continue
            x, y = c[col], g[col]
            if x.dtype.is_float():
                xn, yn = x.cast(pl.Float64), y.cast(pl.Float64)
                n = int(((xn != yn) & ~(xn.is_null() & yn.is_null())).sum())
            else:
                n = int((x != y).sum()) if x.dtype == y.dtype else -1
            nn = abs(x.null_count() - y.null_count())
            if n or nn:
                diffs.append((col, n, nn))
        if diffs:
            print(f"  ✗ {ds} {c.height:,} 行  差异 {diffs}")
            bad += 1
        else:
            print(f"  ✓ {ds} {c.height:,} 行  {len(COLS)} 列逐位相同")

    print(f"\n结论: {len(dates) - bad}/{len(dates)} 个日期逐位相同")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
