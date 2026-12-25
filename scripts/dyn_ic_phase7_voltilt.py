"""
阶段7: 给 ICW 合成分叠加低波动惩罚 (选股质量层, 非 regime 择时)
blended = rank_pct(ICW_score) - LAMBDA * rank_pct(annual_vol_20d)
用法: LAMBDA=0.3 python dyn_ic_phase7_voltilt.py
输出: dyn_ic_factor_select_20261210/dyn_ic_L60_icw_vol{LAMBDA}_score.parquet
"""
import os
import polars as pl
import numpy as np
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
SRC = RES / "dyn_ic_L60_icw_score.parquet"
LAMBDA = float(os.environ.get("LAMBDA", "0.3"))
VOL_COL = os.environ.get("VOL_COL", "annual_vol_20d")
OUT = RES / f"dyn_ic_L60_icw_vol{LAMBDA}_score.parquet"


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


score = pl.read_parquet(SRC)
log(f"score {score.shape}")

# 分年 join vol 列, 算 blended
frames = []
for y in range(2020, 2026):
    fp = BASE / f"data/factor_values/{y}.parquet"
    if not fp.exists():
        continue
    lf = pl.scan_parquet(fp)
    cols = lf.collect_schema().names()
    volc = VOL_COL if VOL_COL in cols else None
    if volc is None:
        # fallback: 用 atr_pct 的负数当低波代理
        volc = "atr_pct" if "atr_pct" in cols else None
    if volc is None:
        log(f"  {y}: 无波动列, 跳过")
        continue
    vol = lf.select(["date", "symbol", pl.col(volc).alias("_vol")]).with_columns(
        pl.col("date").cast(pl.Utf8)).collect()
    s = score.filter(pl.col("date").str.starts_with(str(y)))
    m = s.join(vol, on=["date", "symbol"], how="left")
    m = m.with_columns([
        # 截面百分位: IC 高=好(高), vol 高=差(高); blended = ic_rank - lambda*vol_rank
        (pl.col("score").rank() / pl.col("score").is_not_null().sum()).alias("_ic_r"),
        (pl.col("_vol").rank() / pl.col("_vol").is_not_null().sum()).alias("_vol_r"),
    ]).with_columns(
        (pl.col("_ic_r") - LAMBDA * pl.col("_vol_r")).alias("score")
    ).select(["date", "symbol", "score"])
    frames.append(m)
    log(f"  {y}: vol={volc} 完成 {m.shape}")

out = pl.concat(frames).sort(["date", "symbol"])
out.write_parquet(OUT)
log(f"写完 {out.shape} -> {OUT}")
