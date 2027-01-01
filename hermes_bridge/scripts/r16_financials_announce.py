#!/usr/bin/env python
"""R16B F4 — 财务表补 `announce_date`（= report_date 的副本，保留 report_date 兼容）+ 去重。

只做数据层（不改 TSP 源码：tushare provider 的 `report_date` 键改名留待可改源码的轮次）。
另：现有 financials 表含重复行（反复同步累积；同一 (symbol, period_end, announce_date)
有 2 行，5,284 组存在浮点级差异）→ 按 (symbol, period_end, announce_date) keep='last' 去重。
修复后 `app.backtest.fundamentals.load_fundamental_snapshot` 不再返回 None / 不再 ReportConflictError。
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "backend"))
DATA = PROJECT / "data"
TABLES = ("metrics", "income", "balance_sheet", "cash_flow")
KEY = ["symbol", "period_end", "announce_date"]


def main() -> int:
    for table in TABLES:
        p = DATA / "financials" / table / "part.parquet"
        df = pl.read_parquet(p)
        if "announce_date" not in df.columns:
            if "report_date" not in df.columns:
                print(table, "no report_date — skipped")
                continue
            df = df.with_columns(pl.col("report_date").alias("announce_date"))
        before = df.height
        if set(KEY).issubset(df.columns):
            df = df.unique(subset=KEY, keep="last", maintain_order=True)
        print(table, before, "->", df.height, "rows (announce_date + dedup)")
        df.write_parquet(p)

    from app.backtest.fundamentals import load_fundamental_snapshot

    snap = load_fundamental_snapshot(DATA)
    print("snapshot", None if snap is None else (snap.height, list(snap.columns)[:8]))
    return 0 if snap is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
