#!/usr/bin/env python3
"""adj_factor 表字段统一迁移: trade_date → date。

背景见 data/research/data_inventory_20261210/ADJ_FACTOR_DATE_MIGRATION_PLAN.md。
kline_daily / kline_daily_enriched / factor_values / financials 全用 `date`,
仅 adj_factor 表用 `trade_date`, 本脚本统一为 `date`(股票代码统一 `symbol` 不变)。

安全性:
- 幂等可重跑: 已无 `trade_date` 列则 skip, 重复执行无副作用。
- 执行前自动备份到 data/_archive/adj_factor_pre_date_migration_<stamp>/。
- 原子写: 先写 `<name>.parquet.tmp`(不匹配 *.parquet glob, 不会被 scan 误读)
  再 os.replace, 与 repository._atomic_write_parquet 同语义, 进程中断不留半截文件。

前置条件: 执行时必须无 sync / rebuild_enriched / pipeline 任务在跑,
否则与 backend 并发读写同一 parquet 会冲突。建议在 shares sync 完成后执行。

用法:
  backend/.venv/bin/python scripts/migrate_adj_factor_date_col.py --dry-run   # 只看不变更
  backend/.venv/bin/python scripts/migrate_adj_factor_date_col.py             # 执行迁移
  backend/.venv/bin/python scripts/migrate_adj_factor_date_col.py --verify    # 迁移后校验

退出码: 0 = 完成(skip/migrated/dry-run); 1 = 校验失败或致命错误。
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CST = timezone(timedelta(hours=8))
# adj_factor 股票表 + ETF 表同结构, 一并迁移
TARGETS = ["adj_factor", "adj_factor_etf"]
OLD, NEW = "trade_date", "date"


def replace_with_retry(tmp: Path, out: Path, attempts: int = 5, backoff: float = 0.4) -> None:
    """短退避重试 os.replace, 穿过 Windows / 并发读导致的短暂占用。"""
    for i in range(attempts):
        try:
            os.replace(tmp, out)
            return
        except OSError:
            if i == attempts - 1:
                raise
            time.sleep(backoff * (i + 1))


def migrate_one(path: Path, dry_run: bool) -> dict:
    if not path.exists():
        return {"target": str(path.relative_to(ROOT)), "status": "missing"}
    df = pl.read_parquet(path, glob=False)
    if OLD not in df.columns:
        return {"target": str(path.relative_to(ROOT)), "status": "skip(已无 trade_date)",
                "rows": df.shape[0], "cols": df.columns}
    if NEW in df.columns:
        return {"target": str(path.relative_to(ROOT)),
                "status": "error(同时存在 trade_date 与 date, 需人工裁决)",
                "cols": df.columns}

    migrated = df.rename({OLD: NEW})
    info = {"target": str(path.relative_to(ROOT)), "rows": df.shape[0],
            "before": df.columns, "after": migrated.columns}

    if dry_run:
        info["status"] = "dry-run"
        return info

    # 备份(同盘 copy, 瞬时)
    stamp = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    backup_dir = DATA / "_archive" / f"adj_factor_pre_date_migration_{stamp}"
    backup_path = backup_dir / path.parent.name / path.name
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup_path)
    info["backup"] = str(backup_path.relative_to(ROOT))

    # 原子写
    tmp = path.with_name(path.name + ".tmp")
    migrated.write_parquet(tmp)
    replace_with_retry(tmp, path)
    info["status"] = "migrated"
    return info


def verify_one(path: Path) -> dict:
    if not path.exists():
        return {"target": str(path.relative_to(ROOT)), "ok": False, "reason": "missing"}
    df = pl.read_parquet(path, glob=False)
    cols = set(df.columns)
    ok = NEW in cols and OLD not in cols
    return {"target": str(path.relative_to(ROOT)), "ok": ok, "cols": df.columns,
            "rows": df.shape[0],
            "reason": None if ok else f"期望有 `{NEW}` 无 `{OLD}`, 实际 cols={sorted(cols)}"}


def main() -> int:
    ap = argparse.ArgumentParser(description="adj_factor trade_date→date 迁移")
    ap.add_argument("--dry-run", action="store_true", help="只打印将做的变更, 不写盘")
    ap.add_argument("--verify", action="store_true", help="迁移后校验列 schema")
    args = ap.parse_args()

    paths = [DATA / name / "all.parquet" for name in TARGETS]
    rc = 0

    if args.verify:
        print("=== 校验 adj_factor 列 schema ===")
        for p in paths:
            r = verify_one(p)
            print(f"[{r['status'] if 'status' in r else 'ok' if r.get('ok') else 'FAIL'}] "
                  f"{r['target']}: {r.get('reason') or r.get('cols')}")
            if not r.get("ok"):
                rc = 1
        print("校验" + ("通过" if rc == 0 else "失败"))
        return rc

    print(f"=== adj_factor 迁移 trade_date→date ({'DRY-RUN' if args.dry_run else 'EXECUTE'}) ===")
    for p in paths:
        r = migrate_one(p, args.dry_run)
        print(f"[{r['status']}] {r['target']} rows={r.get('rows', '-')}")
        if "before" in r:
            print(f"    before: {r['before']}")
            print(f"    after : {r['after']}")
        if "backup" in r:
            print(f"    backup: {r['backup']}")
        if r["status"].startswith("error"):
            rc = 1
    print("完成。" + ("(dry-run 未写盘)" if args.dry_run else ""))
    return rc


if __name__ == "__main__":
    sys.exit(main())
