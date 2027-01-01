#!/usr/bin/env python3
"""R97 —— 把 factor_values 的行序恢复成与 yearly 完全一致（修 R93 引入的回归）。

原因：R93 的 append 用了 `sort(...).unique(subset=['symbol','date'], keep='last')`，
polars `unique()` 默认不保序 → factor_values 行序被打乱 →
`scripts/verify_panel_freshness.py` 的「4 yearly↔factor_values 全对齐」用 `a.equals(b)`
（顺序敏感）判 FAIL（键集合其实相同）。
修法：按 yearly 的 (symbol,date) 顺序重排 factor_values；值逐位不变（hash 校验）。
用法：../backend/.venv/bin/python scripts/r97_restore_row_order.py [--dry-run]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    for y in range(2010, 2027):
        yp = DATA / "yearly" / f"{y}.parquet"
        fp = DATA / "factor_values" / f"{y}.parquet"
        if not yp.is_file() or not fp.is_file():
            continue
        keys = pl.read_parquet(yp, columns=["symbol", "date"]).with_row_index("__ord")
        fv = pl.read_parquet(fp)
        if keys.height != fv.height:
            print(f"{y}: 行数不一致 {keys.height} vs {fv.height}，跳过")
            continue
        before = fv.select(sorted(fv.columns)).sort(fv.columns).hash_rows().sum()
        j = (keys.join(fv, on=["symbol", "date"], how="left", maintain_order="left")
                .sort("__ord").drop("__ord"))
        if j.select(sorted(j.columns)).sort(j.columns).hash_rows().sum() != before:
            raise SystemExit(f"{y}: 重排后内容变了，中止")
        if a.dry_run:
            print(f"[dry] {y}: rows={j.height} 重排后 keys==yearly: "
                  f"{j.select(['symbol','date']).equals(keys.select(['symbol','date']))}")
            continue
        j.write_parquet(fp)
        back = pl.read_parquet(fp, columns=["symbol", "date"])
        ok = back.equals(keys.select(["symbol", "date"]))
        print(f"{y}: rows={j.height} keys==yearly {ok}")
        if not ok:
            raise SystemExit(f"{y}: 回读不一致")
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())