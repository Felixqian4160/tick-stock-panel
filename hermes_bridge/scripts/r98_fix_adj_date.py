#!/usr/bin/env python3
"""R98 —— 修复 adj_factor 新行 `date` 列为 null（GAP-D15 的真实根因）。

现象：`data/adj_factor/all.parquet` 里 2026-12-15 之后的 74 行 `date` 与 `adj_factor`
两列为 null（`trade_date` / `ex_factor` 正常）。
根因：`backend/app/services/kline_sync.py::_align_adj_factor_frame` 只 select
`["symbol","trade_date","ex_factor", *ADJ_DETAIL_COLS]`，**丢掉了 `date` 与 `adj_factor`**；
合并时 `pl.concat([existing, new_data], how="diagonal")` → 新行这两列为 null。
后果：`verify_panel_freshness.py` 的 check 2 读 `date` → 判「除权面板停在 12-14」；
`r14_expanded_backtest.py` 等按 `date` 过滤的消费者会漏掉这些行。
影响面：`_apply_adj_factor` 用的是 `trade_date`（复权未受影响）。

本脚本（项目层一次性修复）：
  - `date` ← `trade_date`（旧行 100% 满足 date == trade_date，可安全回填）
  - `adj_factor`（源站累积因子）保持 null → 记为 GAP-D16（不臆造）
写前备份 `.backups/r98_adj_date/`。
用法：../backend/.venv/bin/python scripts/r98_fix_adj_date.py [--dry-run]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
F = PROJECT / "data" / "adj_factor" / "all.parquet"
BAK = PROJECT / ".backups" / "r98_adj_date"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    d = pl.read_parquet(F)
    n_null = d["date"].null_count()
    if n_null == 0:
        print("date 列无 null，无需修复")
        return 0
    old = d.filter(pl.col("date").is_not_null())
    if not bool((old["date"] == old["trade_date"]).all()):
        raise SystemExit("旧行 date != trade_date，不能按此规则回填")
    fixed = d.with_columns(
        pl.when(pl.col("date").is_null()).then(pl.col("trade_date")).otherwise(pl.col("date")).alias("date")
    )
    if a.dry_run:
        print(f"[dry] null {n_null} → 0；行数 {d.height}；adj_factor 列 null {fixed['adj_factor'].null_count()}")
        return 0
    BAK.mkdir(parents=True, exist_ok=True)
    if not (BAK / "all.parquet").exists():
        shutil.copy2(F, BAK / "all.parquet")
    # 值校验：除 date 外所有列必须逐位不变
    for c in d.columns:
        if c == "date":
            continue
        if not d[c].equals(fixed[c]):
            raise SystemExit(f"列 {c} 变了，中止")
    fixed.write_parquet(F)
    back = pl.read_parquet(F, columns=["date", "trade_date"])
    ok = back["date"].null_count() == 0 and bool((back["date"] == back["trade_date"]).all())
    print(f"fixed: rows={fixed.height} date null→0 ok={ok} adj_factor null={fixed['adj_factor'].null_count()}")
    if not ok:
        raise SystemExit("回读校验失败")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())