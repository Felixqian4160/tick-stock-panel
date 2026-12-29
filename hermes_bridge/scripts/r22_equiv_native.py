#!/usr/bin/env python
# ruff: noqa: E702
"""R22-39：等价性裁决 —— 我的 worker 路径 vs 原生 compute_enriched，跨 12 个日期。

为什么换基准：tar 备份 enriched_pre_r22r3 里的 turnover_rate 中位数 1,023,140%
（100 万 %），是坏数据，不能当 ground truth。真正的基准是当前 TSP 源码的
compute_enriched（needed=None 全量路径）。

方法：取 300 只股票（覆盖不同上市年份）的全部历史，分别用两条路径算，
然后按 12 个抽样日期切分比对 14 个存储列。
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
DATES = ["2010-01-04", "2012-06-15", "2014-09-22", "2016-10-20", "2017-03-14",
         "2018-06-27", "2019-11-08", "2020-03-09", "2021-07-19", "2023-07-28",
         "2025-04-11", "2026-11-13"]
COLS = ["symbol", "date", "open", "high", "low", "close", "volume", "amount",
        "raw_close", "raw_high", "raw_low", "turnover_rate",
        "consecutive_limit_ups", "consecutive_limit_downs", "quote_ts"]


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    import r22_rebuild as rb
    from app.indicators import pipeline
    from app.parquet import scan_daily_parquet, scan_parquet_compat

    daily = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)

    # 抽样：按 symbol 均匀取样，保证覆盖各上市年份
    all_syms = (scan_daily_parquet(daily, glob=False).select("symbol").unique()
                .sort("symbol").collect(streaming=True)["symbol"].to_list())
    step = max(1, len(all_syms) // n)
    syms = all_syms[::step][:n]
    print(f"抽样 {len(syms)} 只（全市场 {len(all_syms):,} 只）")

    raw = (scan_daily_parquet(daily, glob=False)
           .filter(pl.col("symbol").is_in(syms))
           .sort(["symbol", "date"]).collect(streaming=True))
    print(f"原始 {raw.height:,} 行")
    bf = factors.filter(pl.col("symbol").is_in(syms)) if not factors.is_empty() else factors
    bi = inst.filter(pl.col("symbol").is_in(syms)) if not inst.is_empty() else inst
    bs = shares.filter(pl.col("symbol").is_in(syms)) if not shares.is_empty() else shares

    # 路径 A：原生全量
    a = pipeline.compute_enriched(raw, bf, bi, bs)
    a = a.select([c for c in COLS if c in a.columns])
    print(f"原生 {a.height:,} 行 / {len(a.columns)} 列")

    # 路径 B：worker 最小路径
    d = pipeline.filter_halt_days(raw)
    d = d.with_columns(pl.col("close").alias("raw_close"),
                       pl.col("high").alias("raw_high"),
                       pl.col("low").alias("raw_low"))
    if not bf.is_empty():
        d = pipeline._apply_adj_factor(d, bf)
    d = d.sort(["symbol", "date"])
    d = pipeline.compute_indicators(d, needed=LIMIT_INPUTS)
    if not bi.is_empty():
        d = pipeline.compute_limit_signals(d, bi, needed=PRICE_ONLY, historical_shares=bs)
        d = rb._fast_consecutive_both(d)
    b = pipeline._select_storage_cols(d)
    print(f"worker {b.height:,} 行 / {len(b.columns)} 列")

    bad = 0
    for ds in DATES:
        t = pl.lit(ds).str.to_date()
        aa = a.filter(pl.col("date") == t).sort("symbol")
        bb = b.filter(pl.col("date") == t).sort("symbol")
        if aa.height == 0:
            print(f"  - {ds} 无数据，跳过")
            continue
        if aa.height != bb.height:
            print(f"  ✗ {ds} 行数 {bb.height} vs {aa.height}"); bad += 1; continue
        diffs = []
        for c in bb.columns:
            x, y = bb[c], aa[c]
            if x.dtype.is_float():
                xn, yn = x.cast(pl.Float64), y.cast(pl.Float64)
                m = int(((xn != yn) & ~(xn.is_null() & yn.is_null())).sum())
                nn = abs(x.null_count() - y.null_count())
                if m or nn:
                    diffs.append((c, m, nn))
            elif not x.equals(y):
                diffs.append((c, int((x != y).sum()) if x.dtype == y.dtype else -1, 0))
        if diffs:
            print(f"  ✗ {ds} {bb.height:,} 行  差异 {diffs}"); bad += 1
        else:
            print(f"  ✓ {ds} {bb.height:,} 行  {len(bb.columns)} 列逐位相同")

    print(f"\n结论: {len(DATES) - bad}/{len(DATES)} 个日期与原生 compute_enriched 逐位相同")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
