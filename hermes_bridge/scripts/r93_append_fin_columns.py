#!/usr/bin/env python3
"""R93 —— 把 R91 过门槛的 2 个财务因子列追加进 data/factor_values/{year}.parquet。

新列（D1 选项 A，GAP-T2）：
  uf_fin_ocf_ratio    = net_operating_cash_flow / revenue      （revenue > 0）
  uf_fin_accrual_inv  = -(net_income - net_operating_cash_flow) / total_assets
                        （取反：越大越好；原始 accrual 三段 IC 为负）
PIT：announce_date 之后 T+1 生效；每交易日取已生效的最新报告期（period_end 最大）。
纪律：只追加列，原 550 列逐位不变（写盘后读回校验 hash）；写前备份 .backups/r93_fin_cols/。
用法：../backend/.venv/bin/python scripts/r93_append_fin_columns.py [--dry-run]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FIN = PROJECT / "data" / "financials"
FV = PROJECT / "data" / "factor_values"
BAK = PROJECT / ".backups" / "r93_fin_cols"
NEW_COLS = ["uf_fin_ocf_ratio", "uf_fin_accrual_inv"]


def _dedup(df: pl.DataFrame) -> pl.DataFrame:
    return (df.sort(["symbol", "period_end", "announce_date"])
              .unique(subset=["symbol", "period_end"], keep="last"))


def build_snapshot() -> pl.DataFrame:
    inc = _dedup(pl.read_parquet(FIN / "income" / "part.parquet",
                                 columns=["symbol", "period_end", "announce_date",
                                          "revenue", "net_income"])
                 ).rename({"announce_date": "ann_inc"})
    cf = _dedup(pl.read_parquet(FIN / "cash_flow" / "part.parquet",
                                columns=["symbol", "period_end", "announce_date",
                                         "net_operating_cash_flow"])
                ).rename({"announce_date": "ann_cf"})
    bs = _dedup(pl.read_parquet(FIN / "balance_sheet" / "part.parquet",
                                columns=["symbol", "period_end", "announce_date", "total_assets"])
                ).rename({"announce_date": "ann_bs"})
    snap = (inc.join(cf, on=["symbol", "period_end"], how="left")
              .join(bs, on=["symbol", "period_end"], how="left"))
    snap = snap.with_columns(
        pl.max_horizontal("ann_inc", "ann_cf", "ann_bs").alias("ann"),
        pl.when(pl.col("revenue") > 0)
          .then(pl.col("net_operating_cash_flow") / pl.col("revenue"))
          .otherwise(None).cast(pl.Float64).alias("uf_fin_ocf_ratio"),
        pl.when(pl.col("total_assets") > 0)
          .then(-(pl.col("net_income") - pl.col("net_operating_cash_flow")) / pl.col("total_assets"))
          .otherwise(None).cast(pl.Float64).alias("uf_fin_accrual_inv"),
    ).select(["symbol", "period_end", "ann", *NEW_COLS]).drop_nulls(["symbol", "ann"])
    snap = (snap.with_columns(pl.col("ann").str.strptime(pl.Date, "%Y-%m-%d", strict=False),
                              pl.col("period_end").str.strptime(pl.Date, "%Y-%m-%d", strict=False))
                .drop_nulls(["ann", "period_end"]).sort(["symbol", "ann", "period_end"]))
    return snap.with_columns((pl.col("ann") + pl.duration(days=1)).alias("eff"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    snap = build_snapshot()
    BAK.mkdir(parents=True, exist_ok=True)
    for f in sorted(FV.glob("*.parquet")):
        df = pl.read_parquet(f)
        old_cols = [c for c in df.columns if c not in NEW_COLS]
        old_hash = df.select(old_cols).hash_rows().sum()
        if all(c in df.columns for c in NEW_COLS):
            print(f"{f.name}: 已含新列，跳过")
            continue
        j = (df.with_columns(pl.col("date").cast(pl.Date))
               .join_asof(snap, left_on="date", right_on="eff", by="symbol", strategy="backward")
               .sort(["symbol", "date", "period_end"])
               .unique(subset=["symbol", "date"], keep="last")
               .drop(["period_end", "ann", "eff"]))
        if j.select(old_cols).hash_rows().sum() != old_hash:
            raise SystemExit(f"{f.name}: 原列 hash 变了，中止")
        if a.dry_run:
            print(f"[dry] {f.name}: rows={j.height} 新列非空="
                  f"{[int(j[c].is_not_null().sum()) for c in NEW_COLS]}")
            continue
        bk = BAK / f.name
        if not bk.exists():
            shutil.copy2(f, bk)
        j.write_parquet(f)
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