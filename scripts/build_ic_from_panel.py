"""月度 Rank IC 计算器 — 面板读取版 (495 口径, 2014 起)

数据源 (固定落盘, 复用不重算):
  - 因子值: data/factor_values/{year}.parquet (468 个可用因子, 含 warmup)
  - 收益:   同一面板的 close (全市场统一调仓日: 每月第 1 个交易日)
  - 因子清单: data/research/factor_matrix/usable_factors_495.json
universe: 813 池 (当年横截面有多少算多少)

IC = rank(factor) 与 rank(下月首日 close / 当月首日 close - 1) 的 Spearman 相关
输出: /home/felix/tmp/tsp_ab/{out}.parquet  (factor, month, ic, n_stocks)
"""
import sys, json, time
from pathlib import Path

import polars as pl
import numpy as np

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
DATA = PROJ / "data"

FACTOR_LIST = json.loads((PROJ / "data/research/factor_matrix/usable_factors_495.json").read_text())
SYMBOL_POOL = set(json.loads((PROJ / "data/universe_813.json").read_text()))

Y_START, Y_END = int(sys.argv[1]), int(sys.argv[2])
OUT_NAME = sys.argv[3]
t0 = time.time()

# 1. 聚合各年面板 (只取 symbol/date/close + 468 个因子)
frames = []
for y in range(Y_START, Y_END + 1):
    p = DATA / f"factor_values/{y}.parquet"
    if not p.exists():
        print(f"  skip {y} (无面板)", flush=True)
        continue
    df = pl.read_parquet(p)
    keep = ["symbol", "date", "close"] + [c for c in FACTOR_LIST if c in df.columns]
    frames.append(df.select(keep))
    print(f"  {y}: 面板列 {len(keep)} (因子 {len(keep)-3})", flush=True)
panel = pl.concat(frames)
panel = panel.filter(pl.col("symbol").is_in(SYMBOL_POOL))
print(f"panel: {panel.height} 行, {panel['symbol'].n_unique()} symbols", flush=True)
factor_cols = [c for c in panel.columns if c not in ("symbol", "date", "close")]
print(f"可用因子列: {len(factor_cols)}", flush=True)

# 2. 全市场统一调仓日 = 每月第 1 个交易日
market_dates = panel.select("date").unique().sort("date")["date"].to_list()
reb_map: dict[str, object] = {}
for d in market_dates:
    reb_map.setdefault(str(d)[:7], d)
reb_dates = pl.Series(sorted(set(reb_map.values())))

# 调仓日截面 + 下月调仓日收益
reb = (
    panel.filter(pl.col("date").is_in(reb_dates))
    .sort(["symbol", "date"])
    .with_columns(
        pl.col("close").shift(-1).over("symbol").alias("_next_close"),
        pl.col("date").shift(-1).over("symbol").alias("_next_date"),
    )
    .with_columns(
        pl.when(pl.col("_next_date").is_not_null())
        .then(pl.col("_next_close") / pl.col("close") - 1.0)
        .alias("_period_ret")
    )
    .with_columns(pl.col("date").dt.strftime("%Y-%m").alias("_mon"))
)
# 只有同月有下月调仓日的行才有效 (避免跨年接错)
reb_valid = reb.filter(
    pl.col("_next_date").is_not_null()
    & (pl.col("_next_date").dt.strftime("%Y-%m") != pl.col("_mon"))
)
print(f"调仓截面: {reb_valid.height} 行, {reb_valid['_mon'].n_unique()} 月", flush=True)

# 3. 逐因子逐月 Spearman IC
ic_rows = []
for f in factor_cols:
    sub = reb_valid.select(["_mon", f, "_period_ret"]).drop_nulls()
    if sub.is_empty():
        continue
    res = (
        sub.group_by("_mon")
        .agg(
            pl.corr(pl.col(f).rank(method="average"),
                    pl.col("_period_ret").rank(method="average")).alias("ic"),
            pl.len().alias("n_stocks"),
        )
        .filter(pl.col("ic").is_not_null() & pl.col("ic").is_finite())
        .with_columns(pl.lit(f).alias("factor"))
    )
    ic_rows.append(res)

ic_all = pl.concat(ic_rows).select(["factor", "_mon", "ic", "n_stocks"]).rename({"_mon": "month"})
ic_all = ic_all.sort(["factor", "month"])
out_p = f"/home/felix/tmp/tsp_ab/{OUT_NAME}.parquet"
ic_all.write_parquet(out_p)
print(f"\n完成: {ic_all.height} 行, {ic_all['factor'].n_unique()} 因子, "
      f"{ic_all['month'].n_unique()} 月 ({ic_all['month'].min()}~{ic_all['month'].max()})", flush=True)
print(f"→ {out_p}", flush=True)
print(f"耗时 {time.time()-t0:.0f}s", flush=True)