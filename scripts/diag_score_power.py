#!/usr/bin/env python3
"""根因诊断 1: 修正后(LAG=21) vs 前视版(LAG=0) 的 score 预测力对比。

对每个 score 文件计算:
  - 每日 rank IC = corr(rank(score), rank(fwd20))
  - IC 均值/中位/IR/正比例, 分年拆解
  - top30 等权 fwd20 均值与超额(相对当日全市场均值)
  - 分位单调性 (score 十分位 -> fwd20 均值)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
PANEL = RES / "panel_w60"
FWD = 20

FILES = {
    "前视版 LAG=0": RES / "score_w60_daily_K15_L10_o0_LOOKAHEAD.parquet",
    "修正版 LAG=21": RES / "score_w60_daily_K15_L10_o0.parquet",
}


def load_px() -> pl.DataFrame:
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
    return pl.concat(frames)


def main() -> int:
    px = load_px()
    print(f"价格面板 {px.height:,} 行\n")
    for label, path in FILES.items():
        if not path.exists():
            print(f"{label}: 缺文件 {path.name}")
            continue
        sc = pl.read_parquet(path).with_columns(pl.col("date").cast(pl.Utf8))
        df = sc.join(px, on=["date", "symbol"], how="inner").drop_nulls(["score", "fwd"])
        if df.height == 0:
            print(f"{label}: join 后为空")
            continue
        # 每日 rank IC
        ic = (df.with_columns([
                pl.col("score").rank().over("date").alias("rs"),
                pl.col("fwd").rank().over("date").alias("rf"),
              ])
              .group_by("date")
              .agg(pl.corr("rs", "rf").alias("ic"))
              .drop_nulls("ic").sort("date"))
        icv = ic["ic"].to_numpy()
        print(f"=== {label} ===")
        print(f"  rank IC: 均值 {icv.mean():+.4f}  中位 {np.median(icv):+.4f}  "
              f"IR {icv.mean()/icv.std():.3f}  正比例 {(icv>0).mean():.1%}  天数 {len(icv)}")
        # 分年
        ic2 = ic.with_columns(pl.col("date").str.slice(0, 4).alias("yr"))
        parts = []
        for y, sub in ic2.group_by("yr"):
            v = sub["ic"].to_numpy()
            parts.append(f"{y[0]}:{v.mean():+.3f}")
        print("  分年 IC: " + "  ".join(sorted(parts)))
        # top30 与十分位
        d2 = df.with_columns(pl.col("score").rank("ordinal", descending=True).over("date").alias("rk"))
        top = d2.filter(pl.col("rk") <= 30).group_by("date").agg(pl.col("fwd").mean().alias("t"))
        allm = d2.group_by("date").agg(pl.col("fwd").mean().alias("m"))
        j = top.join(allm, on="date")
        print(f"  top30 fwd20: 均值 {j['t'].mean()*100:+.3f}%  市场 {j['m'].mean()*100:+.3f}%  "
              f"超额 {(j['t']-j['m']).mean()*100:+.3f}%")
        # 十分位单调性
        dq = (d2.with_columns((pl.col("score").rank("ordinal", descending=True).over("date")
                               / pl.col("score").count().over("date") * 10).ceil().clip(1, 10).alias("q"))
                .group_by("q").agg(pl.col("fwd").mean().alias("r")).sort("q"))
        print("  十分位 fwd20: " + "  ".join(f"D{int(r['q'])}:{r['r']*100:+.2f}%" for r in dq.iter_rows(named=True)))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
