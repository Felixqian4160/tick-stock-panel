#!/usr/bin/env python
"""R22-35：定位「换手率 null 数随分块大小变化」的真因。

现象（2010-01-04，1632 行）：
    CHUNK=2000 → turnover_rate null 0
    CHUNK=500  → turnover_rate null 482
    两者非空值逐位相同。

怀疑点：pipeline.compute_limit_signals → apply_historical_float_shares 里的
join_asof(by="symbol")。本脚本对同一批 500 只股票，分别在
  (A) 单独作为一块计算
  (B) 与另外 966 只合在一起算，再取出这 500 只
两种方式下比 turnover_rate 的 null 数。若 A≠B，则确认是跨 symbol 的帧级依赖。
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

DATA = REPO / "data"
LIMIT_INPUTS = frozenset({"change_pct", "vol_ratio_5d"})
PRICE_ONLY = frozenset({"turnover_rate", "limit_up_price", "limit_down_price"})


def main() -> None:
    import r22_rebuild as rb
    from app.indicators import pipeline
    from app.parquet import scan_daily_parquet, scan_parquet_compat

    daily = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)
    print(f"shares {shares.height:,} 行  announce_date={'announce_date' in shares.columns}")

    all_syms = (scan_daily_parquet(daily, glob=False).select("symbol").unique()
                .sort("symbol").collect(streaming=True)["symbol"].to_list())
    small = all_syms[:500]
    big = all_syms[:1466]

    def compute(syms: list[str]) -> pl.DataFrame:
        raw = (scan_daily_parquet(daily, glob=False)
               .filter(pl.col("symbol").is_in(syms))
               .sort(["symbol", "date"]).collect(streaming=True))
        bf = factors.filter(pl.col("symbol").is_in(syms)) if not factors.is_empty() else factors
        bi = inst.filter(pl.col("symbol").is_in(syms)) if not inst.is_empty() else inst
        bs = shares.filter(pl.col("symbol").is_in(syms)) if not shares.is_empty() else shares
        d = pipeline.filter_halt_days(raw)
        d = d.with_columns(pl.col("close").alias("raw_close"),
                           pl.col("high").alias("raw_high"),
                           pl.col("low").alias("raw_low"))
        if not bf.is_empty():
            d = pipeline._apply_adj_factor(d, bf)
        d = d.sort(["symbol", "date"])
        d = pipeline.compute_indicators(d, needed=LIMIT_INPUTS)
        if not bi.is_empty():
            d = pipeline.compute_limit_signals(d, bi, needed=PRICE_ONLY,
                                               historical_shares=bs)
            d = rb._fast_consecutive_both(d)
        return d.select(["symbol", "date", "turnover_rate",
                         "consecutive_limit_ups", "consecutive_limit_downs"])

    a = compute(small).sort(["symbol", "date"])
    b = compute(big).filter(pl.col("symbol").is_in(small)).sort(["symbol", "date"])
    print(f"\nA(单独500)  {a.height:,} 行  turnover null {a['turnover_rate'].null_count():,}")
    print(f"B(合1466后取500) {b.height:,} 行  turnover null {b['turnover_rate'].null_count():,}")
    for c in ("turnover_rate", "consecutive_limit_ups", "consecutive_limit_downs"):
        x, y = a[c], b[c]
        if x.dtype.is_float():
            xn, yn = x.cast(pl.Float64), y.cast(pl.Float64)
            n = int(((xn != yn) & ~(xn.is_null() & yn.is_null())).sum())
        else:
            n = int((x != y).sum()) if x.dtype == y.dtype else -1
        print(f"  {c:<24} 值不等 {n}  null {x.null_count():,} vs {y.null_count():,}  equals={x.equals(y)}")


if __name__ == "__main__":
    main()
