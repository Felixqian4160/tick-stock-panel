#!/usr/bin/env python3
"""R101 —— 恢复 2026 factor_values 被重建后丢失的列（GAP-D18）。

背景：2026-12-31 16:31 的盘后管道之后（16:33），`data/factor_values/2026.parquet`
从 552 列变成 546 列，缺 6 列：
  uf_val_ep / uf_val_bp / uf_val_sp / uf_val_dy（R80 价值红利）
  uf_fin_ocf_ratio / uf_fin_accrual_inv（R93 财务）
同时 R99 回填的 uf_idio20 / uf_gith_resmom_6m 又变回全空。

本脚本只针对 2026：
  1) 价值 4 列：从 data/research/r35_daily_basic/year=2026.parquet（ts_code/trade_date）派生
  2) 财务 2 列：复用 r93 的 PIT 口径（announce_date 后 T+1，取最新报告期）
  3) 两列全空因子：调用 r99 的 compute 逻辑回填
写前备份 .backups/r101_restore_2026/；其它列 hash 校验不变。
用法：../backend/.venv/bin/python scripts/r101_restore_2026_cols.py [--dry-run]
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
DB = PROJECT / "data" / "research" / "r35_daily_basic"
BAK = PROJECT / ".backups" / "r101_restore_2026"
VAL_COLS = ["uf_val_ep", "uf_val_bp", "uf_val_sp", "uf_val_dy"]
FIN_COLS = ["uf_fin_ocf_ratio", "uf_fin_accrual_inv"]
NULL_COLS = ["uf_idio20", "uf_gith_resmom_6m"]

sys.path.insert(0, str(HERE / "scripts"))
import r93_append_fin_columns as r93  # noqa: E402
import r99_fill_null_factors as r99  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    f = FV / "2026.parquet"
    df = pl.read_parquet(f)
    # 幂等：目标列已存在时先 drop（否则 join 会产生 _right 重复列）
    target = VAL_COLS + FIN_COLS + NULL_COLS
    drop_now = [c for c in df.columns if c in target or (c.endswith("_right") and c[:-6] in target)]
    if drop_now:
        df = df.drop(drop_now)
    old_cols = [c for c in df.columns if c not in target]
    before = df.select(old_cols).hash_rows().sum()
    print("before cols", len(df.columns))

    # 1) 价值 4 列
    basic = pl.read_parquet(DB / "year=2026.parquet", columns=["ts_code", "trade_date",
                                                              "pe_ttm", "pb", "ps_ttm", "dv_ratio"])
    # trade_date 是 YYYYMMDD 字符串 → 转 ISO 日期字符串以与面板 date(Utf8) 对齐
    basic = basic.rename({"ts_code": "symbol", "trade_date": "date"}).with_columns(
        pl.col("date").str.strptime(pl.Date, "%Y%m%d", strict=False).cast(pl.Utf8).alias("date"),
    ).with_columns(
        pl.when(pl.col("pe_ttm") > 0).then(1.0 / pl.col("pe_ttm")).otherwise(None).alias("uf_val_ep"),
        pl.when(pl.col("pb") > 0).then(1.0 / pl.col("pb")).otherwise(None).alias("uf_val_bp"),
        pl.when(pl.col("ps_ttm") > 0).then(1.0 / pl.col("ps_ttm")).otherwise(None).alias("uf_val_sp"),
        pl.col("dv_ratio").alias("uf_val_dy"),
    ).select(["symbol", "date", *VAL_COLS])

    j = df.with_columns(pl.col("date").cast(pl.Utf8)).join(basic, on=["symbol", "date"], how="left")
    j = j.with_columns(pl.col("date").str.to_date())

    # 2) 财务 2 列（PIT）
    snap = r93.build_snapshot().sort(["symbol", "eff"])
    j = (j.join_asof(snap, left_on="date", right_on="eff", by="symbol", strategy="backward")
          .sort(["symbol", "date", "period_end"]).unique(subset=["symbol", "date"], keep="last")
          .drop(["period_end", "ann", "eff"]))

    # 3) 两列全空因子回填（用 2025 做暖机）
    prev = pl.read_parquet(FV / "2025.parquet", columns=["symbol", "date", "close"])
    calc = r99.compute([prev, j.select(["symbol", "date", "close"])])
    calc = calc.filter(pl.col("date").is_in(j["date"].unique()))
    j = j.drop([c for c in NULL_COLS if c in j.columns]).join(
        calc, on=["symbol", "date"], how="left", maintain_order="left")

    if j.height != df.height:
        raise SystemExit(f"行数变了 {j.height} vs {df.height}")
    if j.select(old_cols).hash_rows().sum() != before:
        raise SystemExit("其它列 hash 变了")
    print("after cols", len(j.columns), "非空",
          {c: int(j[c].is_not_null().sum()) for c in VAL_COLS + FIN_COLS + NULL_COLS})
    if a.dry_run:
        return 0
    BAK.mkdir(parents=True, exist_ok=True)
    if not (BAK / "2026.parquet").exists():
        shutil.copy2(f, BAK / "2026.parquet")
    j.write_parquet(f)
    back = pl.read_parquet(f)
    print("wrote cols", len(back.columns))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())