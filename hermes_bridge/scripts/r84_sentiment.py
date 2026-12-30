#!/usr/bin/env python3
"""R84 —— 情绪类 6 因子（面板已有列）的 IC 检验。PREREG_R84_SENTIMENT.md。

口径同 r31_eval_dataset（tsp.factor_eval.v1）：fwd = close[t+20]/close[t]-1（复权 close），
逐日横截面 spearman IC（≥30 只），三窗口。

用法：../backend/.venv/bin/python scripts/r84_sentiment.py
产物：out/r84_sentiment.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
FV = HERE.parent / "data" / "factor_values"
OUT = HERE / "out"

FWD, MIN_STOCKS = 20, 30
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}
FACTORS = ["turnover_z_60d", "turnover_ratio_5d", "limit_up_count_20d",
           "consecutive_limit_ups", "vol_ratio_10d", "amplitude"]


def main() -> int:
    df = pl.concat([pl.read_parquet(FV / f"{y}.parquet",
                                    columns=["symbol", "date", "close", *FACTORS])
                    for y in range(2019, 2027)])
    df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
    df = df.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0)
                         .alias("fwd"))

    res: dict = {"round": "R84", "prereg": "PREREG_R84_SENTIMENT.md", "fwd": FWD,
                 "min_stocks": MIN_STOCKS, "factors": {}}
    for f in FACTORS:
        per = {}
        for w, (a, b) in WINDOWS.items():
            sub = df.filter((pl.col("date") >= a) & (pl.col("date") <= b))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per[w] = {"n_dates": 0}
                continue
            g = sub.group_by("date").agg([
                pl.len().alias("n"),
                pl.corr("fwd", f, method="spearman").alias("ic"),
            ]).filter(pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per[w] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
            }
        res["factors"][f] = per

    (OUT / "r84_sentiment.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    for f in FACTORS:
        w = res["factors"][f]
        row = " | ".join(f"{k}: IC {v.get('ic_mean') if v.get('ic_mean') is None else round(v['ic_mean'], 4)} "
                         f"IR {v.get('ic_ir') if v.get('ic_ir') is None else round(v['ic_ir'], 3)}"
                         for k, v in w.items())
        print(f"{f:22s} {row}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
