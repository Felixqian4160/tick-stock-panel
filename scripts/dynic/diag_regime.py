#!/usr/bin/env python3
"""诊断：市场 regime 闸门在四个回测区间里是否真的有区分力。

如果闸门在 2021-2022 / 2025-2026 这两段坏行情里大部分时间仍是"开"，
那它就不可能救业绩，先证伪再实现。

闸门定义（全部因果，shift(1) 保证只用前一交易日及更早）:
    mkt_ret_t   = 当日全市场等权日收益
    mkt_nav     = cumprod(1 + mkt_ret)
    regime_on   = mkt_nav > rolling_mean(mkt_nav, N).shift(1)

用法: python -m dynic.diag_regime --w 60 --ma 120
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[2]
RES = PROJ / "data" / "research" / "window_panels_20261215"

SEGMENTS = {
    "s1920": ("2019-01-01", "2020-12-31"),
    "s2122": ("2021-01-01", "2022-12-31"),
    "s2324": ("2023-01-01", "2024-12-31"),
    "s2526": ("2025-01-01", "2026-12-31"),
}


def market_series(w: int) -> pl.DataFrame:
    """全市场等权日收益 + 净值（跨年拼接，逐年读避免爆内存）。"""
    base = RES / f"panel_w{w}"
    frames = []
    for y in range(2019, 2027):
        p = base / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close"])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        df = df.with_columns(
            (pl.col("close") / pl.col("close").shift(1).over("symbol") - 1).alias("r"))
        m = (df.drop_nulls("r")
               .group_by("date").agg(pl.col("r").mean().alias("mkt_ret"))
               .sort("date"))
        frames.append(m)
    m = pl.concat(frames).sort("date")
    m = m.with_columns((1 + pl.col("mkt_ret")).cum_prod().alias("nav"))
    return m


def evaluate(m: pl.DataFrame, ma: int) -> None:
    m = m.with_columns(
        pl.col("nav").rolling_mean(ma).shift(1).alias("ma"))
    m = m.with_columns((pl.col("nav") > pl.col("ma")).alias("on"))
    valid = m.drop_nulls("ma")
    print(f"闸门: nav > MA{ma}  （有效样本 {valid.height} 天，"
          f"{valid['date'].min()}~{valid['date'].max()}）\n")
    print(f"{'区间':<8} {'天数':>6} {'闸门开':>7} {'开占比':>7} {'区间净值':>9} {'闸门内净值':>10}")
    print("-" * 56)
    for name, (a, b) in SEGMENTS.items():
        s = valid.filter((pl.col("date") >= a) & (pl.col("date") <= b))
        if s.height == 0:
            print(f"{name:<8} {'无数据':>6}")
            continue
        on = int(s["on"].sum())
        nav_all = float((1 + s["mkt_ret"]).cum_prod()[-1])
        g = s.with_columns(pl.when(pl.col("on")).then(pl.col("mkt_ret"))
                           .otherwise(0.0).alias("g"))
        nav_gated = float((1 + g["g"]).cum_prod()[-1])
        print(f"{name:<8} {s.height:>6} {on:>7} {on / s.height * 100:>6.1f}% "
              f"{(nav_all - 1) * 100:>8.1f}% {(nav_gated - 1) * 100:>9.1f}%")
    print("\n注: 净值列是等权全市场基准，不是策略业绩；只看闸门能否区分好坏区间。")


def main() -> int:
    ap = argparse.ArgumentParser(description="regime 闸门区分力诊断")
    ap.add_argument("--w", type=int, default=60, choices=[20, 60, 120, 250])
    ap.add_argument("--ma", type=int, nargs="+", default=[60, 120, 250])
    a = ap.parse_args()
    m = market_series(a.w)
    for ma in a.ma:
        evaluate(m, ma)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
