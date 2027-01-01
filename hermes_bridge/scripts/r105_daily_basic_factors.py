#!/usr/bin/env python3
"""R105 —— daily_basic 未用字段 3 条候选三窗口 IC（预注册 PREREG_R105_DB_FIELDS.md）。

  H1 uf_db_volume_ratio = volume_ratio
  H2 uf_db_turnover_f   = turnover_rate_f
  H3 uf_db_free_ratio   = free_share / total_share
口径同 R80/R91/R92：fwd20、逐日横截面 Spearman IC（>=30 只）、三窗口。
用法：../backend/.venv/bin/python scripts/r105_daily_basic_factors.py
产物：out/r105_daily_basic_factors.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
DB = PROJECT / "data" / "research" / "r35_daily_basic"
OUT = HERE / "out"

FWD = 20
MIN_STOCKS = 30
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}
FACTORS = ["uf_db_volume_ratio", "uf_db_turnover_f", "uf_db_free_ratio"]


def main() -> int:
    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", "close"])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    panel = pl.concat(frames).sort(["symbol", "date"])

    fs = sorted(DB.glob("year=*.parquet"))
    basic = pl.concat([pl.read_parquet(f, columns=["symbol", "date", "volume_ratio",
                                                   "turnover_rate_f", "free_share", "total_share"])
                       for f in fs])

    df = panel.join(basic, on=["symbol", "date"], how="left").sort(["symbol", "date"])
    df = df.with_columns(
        pl.col("volume_ratio").cast(pl.Float64).alias("uf_db_volume_ratio"),
        pl.col("turnover_rate_f").cast(pl.Float64).alias("uf_db_turnover_f"),
        pl.when(pl.col("total_share") > 0)
          .then(pl.col("free_share") / pl.col("total_share")).otherwise(None)
          .cast(pl.Float64).alias("uf_db_free_ratio"),
    )
    df = df.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))

    res = {"round": "R105", "prereg": "PREREG_R105_DB_FIELDS.md", "fwd": FWD,
           "min_stocks": MIN_STOCKS, "n_rows": df.height, "factors": {}}
    for f in FACTORS:
        per = {}
        for wname, (a, b) in WINDOWS.items():
            sub = df.filter((pl.col("date") >= a) & (pl.col("date") <= b))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per[wname] = {"n_dates": 0}
                continue
            g = sub.group_by("date").agg([pl.len().alias("n"),
                                          pl.corr("fwd", f, method="spearman").alias("ic")]).filter(
                pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per[wname] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
            }
        res["factors"][f] = per

    (OUT / "r105_daily_basic_factors.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for f, w in res["factors"].items():
        print(f"{f:22s} " + " | ".join(
            f"{k}: IC {None if v.get('ic_mean') is None else round(v['ic_mean'], 4)} "
            f"IR {None if v.get('ic_ir') is None else round(v['ic_ir'], 3)} (n={v.get('n_dates')})"
            for k, v in w.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())