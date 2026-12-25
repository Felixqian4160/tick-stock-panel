#!/usr/bin/env python
"""R22-38：用原生 compute_enriched（全量 needed=None）裁决 turnover_rate 谁对。

背景：
  拿 enriched_pre_r22r3 tar 当基准对拍 12 个日期，1/12 相同。但抽查发现
  该 tar 里 000959.SZ 的 turnover_rate = 550555.68（55 万 %），明显是坏值。
  因此 tar 不能当 ground truth。

本脚本对同一批股票（含争议股 601012.SH 等）跑原生 compute_enriched 全量路径，
与我的 worker 路径（needed=PRICE_ONLY）逐位比对，同时打印 GT 的值作参照。
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "hermes_bridge" / "scripts"))

DATA = REPO / "data"
GT = Path("/tmp/r22_gt/kline_daily_enriched")
LIMIT_INPUTS = frozenset({"change_pct", "vol_ratio_5d"})
PRICE_ONLY = frozenset({"turnover_rate", "limit_up_price", "limit_down_price"})


def main() -> None:
    ds = sys.argv[1] if len(sys.argv) > 1 else "2012-06-15"
    import r22_rebuild as rb
    from app.indicators import pipeline
    from app.parquet import scan_daily_parquet, scan_parquet_compat

    daily = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)

    # GT 的 turnover 分布（判断它是否可信）
    gt = pl.read_parquet(GT / f"date={ds}" / "part.parquet")
    tr = gt["turnover_rate"].drop_nulls()
    print(f"GT turnover_rate: 中位 {tr.median():.2f}  90分位 {tr.quantile(0.9):.2f}  最大 {tr.max():.1f}")
    print("  （合理范围应约 0.1 ~ 50 %）")

    # 取争议股票 + 若干正常股票
    cur = pl.read_parquet(DATA / "kline_daily_enriched" / f"date={ds}" / "part.parquet")
    bad = cur.filter(pl.col("turnover_rate").is_null())["symbol"].to_list()
    normal = cur.filter(pl.col("turnover_rate").is_not_null())["symbol"].to_list()[:20]
    syms = bad + normal
    print(f"\n样本 {len(syms)} 只（争议 {len(bad)} + 正常 {len(normal)}）")

    raw = (scan_daily_parquet(daily, glob=False)
           .filter(pl.col("symbol").is_in(syms))
           .sort(["symbol", "date"]).collect(streaming=True))
    bf = factors.filter(pl.col("symbol").is_in(syms)) if not factors.is_empty() else factors
    bi = inst.filter(pl.col("symbol").is_in(syms)) if not inst.is_empty() else inst
    bs = shares.filter(pl.col("symbol").is_in(syms)) if not shares.is_empty() else shares

    # 原生全量路径
    native = pipeline.compute_enriched(raw, bf, bi, bs)
    native = native.filter(pl.col("date") == pl.lit(ds).str.to_date()).sort("symbol")
    native = native.select([c for c in ["symbol", "turnover_rate",
                                        "consecutive_limit_ups", "consecutive_limit_downs"]
                            if c in native.columns])

    # 我的 worker 路径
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
    mine = d.filter(pl.col("date") == pl.lit(ds).str.to_date()).sort("symbol")
    mine = mine.select(["symbol", "turnover_rate", "consecutive_limit_ups", "consecutive_limit_downs"])

    cmp = mine.join(native, on="symbol", how="inner", suffix="_native")
    cmp = cmp.join(gt.select(["symbol", "turnover_rate"]).rename({"turnover_rate": "turnover_gt"}),
                   on="symbol", how="left")
    print("\n" + "=" * 100)
    print("对比：我的 / 原生 / tar备份")
    print(cmp.select(["symbol", "turnover_rate", "turnover_rate_native", "turnover_gt"]).head(20))

    for col, ncol in (("turnover_rate", "turnover_rate_native"),
                      ("consecutive_limit_ups", "consecutive_limit_ups_native"),
                      ("consecutive_limit_downs", "consecutive_limit_downs_native")):
        x, y = cmp[col], cmp[ncol]
        if x.dtype.is_float():
            xn, yn = x.cast(pl.Float64), y.cast(pl.Float64)
            n = int(((xn != yn) & ~(xn.is_null() & yn.is_null())).sum())
        else:
            n = int((x != y).sum())
        print(f"  {col:<24} 我 vs 原生 值不等 {n}  null {x.null_count()} vs {y.null_count()}  equals={x.equals(y)}")


if __name__ == "__main__":
    main()
