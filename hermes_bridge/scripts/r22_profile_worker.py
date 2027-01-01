#!/usr/bin/env python
# ruff: noqa: N806
"""R22-34：拆开 worker 计算阶段，定位 14.4s 花在哪一步。

跑一个 500 只股票的分块，逐步计时：
  读分片 / 停牌过滤 / 复权(join_asof) / compute_indicators / compute_limit_signals
  / 连板 / NaN 清理 / 选列 / 排序
"""
from __future__ import annotations

import sys
import time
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

    all_syms = (scan_daily_parquet(daily, glob=False).select("symbol").unique()
                .sort("symbol").collect(streaming=True)["symbol"].to_list())
    chunk = all_syms[:500]
    print(f"分块 {len(chunk)} 只")

    T = {}

    def tick(name, fn):
        t0 = time.perf_counter()
        out = fn()
        dt = time.perf_counter() - t0
        T[name] = T.get(name, 0.0) + dt
        print(f"  {name:<24} {dt:6.2f}s")
        return out

    raw = tick("读日K(4121分区过滤)", lambda: (
        scan_daily_parquet(daily, glob=False)
        .filter(pl.col("symbol").is_in(chunk)).sort(["symbol", "date"])
        .collect(streaming=True)))
    print(f"     -> {raw.height:,} 行")

    bf = factors.filter(pl.col("symbol").is_in(chunk)) if not factors.is_empty() else factors
    bi = inst.filter(pl.col("symbol").is_in(chunk)) if not inst.is_empty() else inst
    bs = shares.filter(pl.col("symbol").is_in(chunk)) if not shares.is_empty() else shares

    d = tick("停牌过滤", lambda: pipeline.filter_halt_days(raw))
    d = tick("加 raw_ 三列", lambda: d.with_columns(
        pl.col("close").alias("raw_close"), pl.col("high").alias("raw_high"),
        pl.col("low").alias("raw_low")))
    if not bf.is_empty():
        d = tick("复权 join_asof", lambda: pipeline._apply_adj_factor(d, bf))
    d = tick("排序", lambda: d.sort(["symbol", "date"]))
    d = tick("compute_indicators", lambda: pipeline.compute_indicators(d, needed=LIMIT_INPUTS))
    d = tick("compute_limit_signals", lambda: pipeline.compute_limit_signals(
        d, bi, needed=PRICE_ONLY, historical_shares=bs))
    d = tick("连板(单键)", lambda: rb._fast_consecutive_both(d))

    def clean():
        fc = [c for c in d.columns if d[c].dtype.is_float()]
        return d.with_columns([
            pl.when(pl.col(c).is_nan() | pl.col(c).is_infinite()).then(None)
            .otherwise(pl.col(c)).alias(c) for c in fc])
    d = tick("NaN 清理", clean)
    d = tick("选存储列", lambda: pipeline._select_storage_cols(d))
    d = tick("按 date,symbol 排序", lambda: d.sort(["date", "symbol"]))
    print(f"\n合计 {sum(T.values()):.2f}s  /  {raw.height:,} 行")
    print("放大到 5865 只（÷4 worker）：≈ "
          f"{sum(T.values()) * 5865 / 500 / 4:.1f}s")


if __name__ == "__main__":
    main()
