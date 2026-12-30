#!/usr/bin/env python3
"""R80 —— 用本地 `data/research/r35_daily_basic`（2019–2026）测价值 / 红利 / 市值 5 个因子。

口径与 `r31_eval_dataset.py`（tsp.factor_eval.v1）一致：
  fwd = close[t+20]/close[t]-1；逐日横截面 rank IC（≥30 只）；三窗口
  train_2020_2024 / oos_2025_2026 / holdout_2026；ICIR = mean(IC)/std(IC)。
因子（全部为「便宜/高股息优先」的正向写法，涨的 IC 正 = 因子越大未来越好）：
  ep = 1/pe_ttm, bp = 1/pb, sp = 1/ps_ttm, dy = dv_ratio, size = log(circ_mv)

用法：../backend/.venv/bin/python scripts/r80_value_factors.py
产物：out/r80_value_factors.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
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
FACTORS = ["ep", "bp", "sp", "dy", "size"]


def load_panel() -> pl.DataFrame:
    fs = sorted(FV.glob("*.parquet"))
    df = pl.concat([pl.read_parquet(f, columns=["symbol", "date", "close"]) for f in fs])
    return df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])


def load_basic() -> pl.DataFrame:
    fs = sorted(DB.glob("year=*.parquet"))
    cols = ["symbol", "date", "pe_ttm", "pb", "ps_ttm", "dv_ratio", "circ_mv"]
    df = pl.concat([pl.read_parquet(f, columns=cols) for f in fs])
    return df.with_columns(pl.col("date").cast(pl.Utf8))


def main() -> int:
    panel = load_panel()
    basic = load_basic()
    df = panel.join(basic, on=["symbol", "date"], how="left").sort(["symbol", "date"])
    df = df.with_columns(
        pl.when(pl.col("pe_ttm") > 0).then(1.0 / pl.col("pe_ttm")).otherwise(None).alias("ep"),
        pl.when(pl.col("pb") > 0).then(1.0 / pl.col("pb")).otherwise(None).alias("bp"),
        pl.when(pl.col("ps_ttm") > 0).then(1.0 / pl.col("ps_ttm")).otherwise(None).alias("sp"),
        pl.col("dv_ratio").alias("dy"),
        pl.when(pl.col("circ_mv") > 0).then(pl.col("circ_mv").log()).otherwise(None).alias("size"),
    )
    # fwd 20 日收益（按 symbol 分组、因果：用 t 与 t+20）
    df = df.with_columns(
        (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd")
    )

    res: dict = {"round": "R80", "schema": "tsp.factor_eval.v1 (subset)",
                 "fwd": FWD, "min_stocks": MIN_STOCKS, "n_rows": df.height, "factors": {}}
    for f in FACTORS:
        per_win = {}
        for wname, (a, b) in WINDOWS.items():
            sub = df.filter((pl.col("date") >= a) & (pl.col("date") <= b))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per_win[wname] = {"n_dates": 0}
                continue
            # 逐日横截面 rank IC
            g = sub.group_by("date").agg([
                pl.len().alias("n"),
                pl.corr("fwd", f, method="spearman").alias("ic"),
            ]).filter(pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per_win[wname] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
            }
        res["factors"][f] = per_win

    (OUT / "r80_value_factors.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in FACTORS:
        w = res["factors"][f]
        print(f"{f:6s} " + " | ".join(
            f"{k}: IC {v.get('ic_mean') if v.get('ic_mean') is None else round(v['ic_mean'],4)} "
            f"IR {v.get('ic_ir') if v.get('ic_ir') is None else round(v['ic_ir'],3)} (n={v.get('n_dates')})"
            for k, v in w.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
