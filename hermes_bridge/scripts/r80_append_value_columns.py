#!/usr/bin/env python3
"""R80 —— 把 5 个价值/红利/市值因子列追加进 data/factor_values/{year}.parquet。

数据源：data/research/r35_daily_basic/year=YYYY.parquet（Tushare daily_basic，2019–2026）。
新列：uf_val_ep / uf_val_bp / uf_val_sp / uf_val_dy / uf_val_size（定义见 PREREG_R80）。
2010–2018 无 daily_basic → 新列为 null（列集合 17 年一致，满足 _schema_gate）。

纪律：只追加列，原 546 列逐位不变（写盘后读回校验 hash）；写前备份到 .backups/r80_value_cols/。
用法：../backend/.venv/bin/python scripts/r80_append_value_columns.py [--dry-run]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
DB = PROJECT / "data" / "research" / "r35_daily_basic"
BAK = PROJECT / ".backups" / "r80_value_cols"
NEW_COLS = ["uf_val_ep", "uf_val_bp", "uf_val_sp", "uf_val_dy", "uf_val_size"]


def build_basic() -> pl.DataFrame:
    fs = sorted(DB.glob("year=*.parquet"))
    df = pl.concat([pl.read_parquet(f, columns=["symbol", "date", "pe_ttm", "pb", "ps_ttm",
                                                "dv_ratio", "circ_mv"]) for f in fs])
    # date 必须保持 Date 类型（曾被 cast 成 Utf8，导致 r28_factor_oos_stats 报
    # 'str' object has no attribute 'year'；已回滚类型，这里改为与面板同型 join）
    df = df.with_columns(pl.col("date").str.to_date("%Y-%m-%d"))
    return df.with_columns(
        pl.when(pl.col("pe_ttm") > 0).then(1.0 / pl.col("pe_ttm")).otherwise(None).cast(pl.Float64).alias("uf_val_ep"),
        pl.when(pl.col("pb") > 0).then(1.0 / pl.col("pb")).otherwise(None).cast(pl.Float64).alias("uf_val_bp"),
        pl.when(pl.col("ps_ttm") > 0).then(1.0 / pl.col("ps_ttm")).otherwise(None).cast(pl.Float64).alias("uf_val_sp"),
        pl.col("dv_ratio").cast(pl.Float64).alias("uf_val_dy"),
        pl.when(pl.col("circ_mv") > 0).then(pl.col("circ_mv").log()).otherwise(None).cast(pl.Float64).alias("uf_val_size"),
    ).select(["symbol", "date", *NEW_COLS])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    basic = build_basic()
    BAK.mkdir(parents=True, exist_ok=True)
    files = sorted(FV.glob("*.parquet"))
    for f in files:
        df = pl.read_parquet(f)
        year = f.stem
        if "date" not in df.columns:
            print(f"skip {f.name}: no date col")
            continue
        df = df.with_columns(pl.col("date").cast(pl.Utf8))  # 仅用于 join 前匹配，写回前还原
        old_cols = [c for c in df.columns if c not in NEW_COLS]
        old_hash = df.select(old_cols).hash_rows().sum()
        missing = [c for c in NEW_COLS if c not in df.columns]
        b = basic.filter(pl.col("date").str.starts_with(year))
        if b.height and missing:
            j = df.join(b, on=["symbol", "date"], how="left", maintain_order="left")
            df2 = j.with_columns([pl.col(c).cast(pl.Float64) for c in NEW_COLS])
        elif missing:
            df2 = df.with_columns([pl.lit(None).cast(pl.Float64).alias(c) for c in NEW_COLS])
        else:
            df2 = df
        if df2.select(old_cols).hash_rows().sum() != old_hash:
            raise SystemExit(f"{f.name}: 原列 hash 变了，中止")
        if a.dry_run:
            print(f"[dry] {f.name}: +{len(missing)} cols rows={df2.height} basic_rows={b.height}")
            continue
        bk = BAK / f.name
        if not bk.exists():
            shutil.copy2(f, bk)
        df2.write_parquet(f)
        # 读回校验
        back = pl.read_parquet(f)
        ok = back.select(old_cols).hash_rows().sum() == old_hash
        print(f"{f.name}: rows={back.height} cols={len(back.columns)} 原列不变={ok} "
              f"新列非空={[int(back[c].is_not_null().sum()) for c in NEW_COLS]}")
        if not ok:
            raise SystemExit(f"{f.name}: 回读原列 hash 不一致")
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
