#!/usr/bin/env python3
"""诊断 5: L=250 修正 score 的预测力按年拆解, 定位为何回测(2021-2022)仍亏。"""
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
PANEL = RES / "panel_w60"
FWD = 20

FILES = {
    "L=250 修正": RES / "score_w60_daily_K15_L250_o0.parquet",
    "L=10 修正": RES / "score_w60_daily_K15_L10_o0.parquet",
}


def main() -> int:
    frames = []
    for y in range(2019, 2027):
        p = PANEL / f"{y}.parquet"
        if not p.exists():
            continue
        px = pl.read_parquet(p, columns=["symbol", "date", "close"])
        px = px.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        px = px.with_columns(
            (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd"))
        frames.append(px.drop_nulls("fwd"))
    px = pl.concat(frames)

    for label, path in FILES.items():
        if not path.exists():
            print(f"{label}: 缺 {path.name}")
            continue
        sc = pl.read_parquet(path).with_columns(pl.col("date").cast(pl.Utf8))
        df = sc.join(px, on=["date", "symbol"], how="inner").drop_nulls(["score", "fwd"])
        d2 = df.with_columns([
            pl.col("score").rank("ordinal", descending=True).over("date").alias("rk"),
            pl.col("date").str.slice(0, 4).alias("yr"),
        ])
        g = (d2.with_columns([
                pl.col("score").rank().over("date").alias("rs"),
                pl.col("fwd").rank().over("date").alias("rf")])
              .group_by("date").agg(pl.corr("rs", "rf").alias("ic"),
                                    pl.col("date").str.slice(0, 4).first().alias("yr"))
              .drop_nulls("ic"))
        print(f"\n=== {label} 分年 rank IC / top30 超额 ===")
        print(f"  {'年份':<6}{'IC均值':>10}{'IR':>8}{'正比例':>9}{'top30超额':>11}{'天数':>7}")
        for y, sub in g.group_by("yr"):
            v = sub["ic"].to_numpy()
            t = d2.filter((pl.col("yr") == y[0]) & (pl.col("rk") <= 30)).group_by("date").agg(pl.col("fwd").mean().alias("t"))
            m = d2.filter(pl.col("yr") == y[0]).group_by("date").agg(pl.col("fwd").mean().alias("m"))
            j = t.join(m, on="date")
            ex = (j["t"] - j["m"]).mean() * 100 if j.height else float("nan")
            print(f"  {y[0]:<6}{v.mean():>+10.4f}{v.mean()/v.std():>8.3f}{(v>0).mean():>9.1%}{ex:>10.3f}%{len(v):>7}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
