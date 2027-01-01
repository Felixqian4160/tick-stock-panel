#!/usr/bin/env python
"""R22-33：决定性验证 —— 少量股票 × 完整历史，我的路径 vs 原生 compute_enriched。

为什么必须给完整历史：
  compute_limit_signals 的新股无涨跌停窗口判定用 `_day_rank`（symbol 内日期序号）
  与 `_first_date`（symbol 内最早日期）。截断到 400 天会让这两个量失真，
  产出比原生更多的 null —— 上一版验证脚本（r22_verify_vs_native.py）就栽在这里：
  数值全同但 null 数 1229 vs 0。

本脚本取 N 只股票的全部历史（约 4000 天），跑完比对这些股票在抽样日期上的
14 个存储列。内存可控（N=60 时约 25 万行）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

DATA = REPO / "data"
STORAGE = ["symbol", "date", "open", "high", "low", "close", "volume", "amount",
           "raw_close", "raw_high", "raw_low", "turnover_rate",
           "consecutive_limit_ups", "consecutive_limit_downs"]


def main() -> int:
    n_sym = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    from app.indicators import pipeline
    from app.parquet import scan_daily_parquet, scan_parquet_compat

    parts = sorted(DATA.joinpath("kline_daily_enriched").glob("date=*"))
    step = max(1, len(parts) // 5)
    picks = [parts[i] for i in range(0, len(parts), step)][:5]
    dates = [p.name.removeprefix("date=") for p in picks]
    print(f"抽样日期: {dates}")

    last = pl.read_parquet(parts[-1] / "part.parquet")
    syms = sorted(last["symbol"].unique().to_list())[:n_sym]
    print(f"股票 {len(syms)} 只（完整历史）")

    daily = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    raw = (scan_daily_parquet(daily, glob=False)
           .filter(pl.col("symbol").is_in(syms))
           .sort(["symbol", "date"]).collect())
    print(f"原始 {raw.height:,} 行  日期 {raw['date'].min()} ~ {raw['date'].max()}")

    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)
    bf = factors.filter(pl.col("symbol").is_in(syms)) if not factors.is_empty() else factors
    bi = inst.filter(pl.col("symbol").is_in(syms)) if not inst.is_empty() else inst
    bs = shares.filter(pl.col("symbol").is_in(syms)) if not shares.is_empty() else shares

    ref = pipeline.compute_enriched(raw, bf, bi, bs)
    ref = ref.select([c for c in STORAGE if c in ref.columns])
    print(f"原生产出 {ref.height:,} 行 / {len(ref.columns)} 列")

    bad = 0
    for ds, p in zip(dates, picks, strict=True):
        cur = pl.read_parquet(p / "part.parquet")
        cur = cur.filter(pl.col("symbol").is_in(syms)).sort(["symbol"])
        r = ref.filter(pl.col("date") == pl.lit(ds).str.to_date()).sort(["symbol"])
        a = cur.select([c for c in STORAGE if c in cur.columns])
        if a.height != r.height:
            print(f"  ✗ {ds} 行数 {a.height} vs {r.height}")
            bad += 1
            continue
        diffs = []
        for c in a.columns:
            x, y = a[c], r[c]
            if x.dtype.is_float():
                xn, yn = x.cast(pl.Float64), y.cast(pl.Float64)
                n = int(((xn != yn) & ~(xn.is_null() & yn.is_null())).sum())
                nnull = abs(x.null_count() - y.null_count())
                if n or nnull:
                    diffs.append((c, n, nnull))
            elif not x.equals(y):
                n = int((x != y).sum())
                nnull = abs(x.null_count() - y.null_count())
                diffs.append((c, n, nnull))
        if diffs:
            print(f"  ✗ {ds} {a.height:,} 行，差异列 {diffs}")
            bad += 1
        else:
            print(f"  ✓ {ds} {a.height:,} 行 / {len(a.columns)} 列 逐位相同（含 null 数）")

    print(f"\n结论: {len(dates) - bad}/{len(dates)} 个日期逐位相同")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
