#!/usr/bin/env python
"""R22-37：定位重建与原生管线的差异根因。

对 2012-06-15（现盘 turnover_rate 多 11 个 null），把出问题的股票单独拎出来，
对比两条路径的中间量：float_shares 解析结果、limit_up_price、is_limit 标志。

路径 A = 全市场单日（等价于原生 pipeline 的 compute_enriched 口径）
路径 B = 我的 worker 分块口径（needed=PRICE_ONLY）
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

    ds = sys.argv[1] if len(sys.argv) > 1 else "2012-06-15"
    daily = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)

    cur = pl.read_parquet(DATA / "kline_daily_enriched" / f"date={ds}" / "part.parquet")
    bad = cur.filter(pl.col("turnover_rate").is_null())["symbol"].to_list()
    print(f"{ds}: 现盘 null {len(bad)} 只")
    if not bad:
        return
    print(f"  样例: {bad[:6]}")

    def run(syms: list[str]) -> pl.DataFrame:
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
        d = pipeline.compute_limit_signals(d, bi, needed=PRICE_ONLY, historical_shares=bs)
        return d

    # 路径 B：只喂这些股票
    b = run(bad)
    day_b = b.filter(pl.col("date") == pl.lit(ds).str.to_date())

    # 路径 A：把整市场都喂进去（原生口径），再取这些股票
    all_syms = (scan_daily_parquet(daily, glob=False).select("symbol").unique()
                .sort("symbol").collect(streaming=True)["symbol"].to_list())
    a = run(all_syms)
    day_a = a.filter(pl.col("date") == pl.lit(ds).str.to_date()).filter(pl.col("symbol").is_in(bad))

    keep = [c for c in ["symbol", "date", "volume", "float_shares", "turnover_rate",
                        "raw_close", "limit_up_price", "limit_down_price"] if c in day_a.columns]
    print("\n路径 A（全市场口径）：")
    print(day_a.select(keep).sort("symbol").head(8))
    print("\n路径 B（仅这些股票）：")
    print(day_b.select(keep).sort("symbol").head(8))

    # 这只股票在 instruments 里有没有行
    for s in bad[:4]:
        ir = inst.filter(pl.col("symbol") == s)
        print(f"\n{s}: instruments 行 {ir.height}")
        if ir.height and "float_shares" in ir.columns:
            print(f"  float_shares={ir['float_shares'][0]}  as_of={ir['as_of'][0] if 'as_of' in ir.columns else '无'}")


if __name__ == "__main__":
    main()
