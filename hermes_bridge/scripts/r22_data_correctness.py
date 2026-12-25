#!/usr/bin/env python
"""R22-26: 数据正确性度量（M1/M2），可复现。

M1 单位合理率: enriched 中 turnover_rate 非空行里 0 < t <= 100(%) 的占比。
   基线（修复前）: 2026-12-22 中位 1,535,650% / 2012-06-15 中位 1,023,140% → 合理率 ≈ 0。
M2 面板一致率: factor_values 与 enriched 在 (date, symbol) 上 turnover_rate
   相对误差 < 1e-9 的行占比。基线: ×100 偏差 → 0%。

用法:
    backend/.venv/bin/python hermes_bridge/scripts/r22_data_correctness.py --years 2010 2011
    backend/.venv/bin/python hermes_bridge/scripts/r22_data_correctness.py   # 全部年份
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"


def m1_enriched(year: int) -> dict:
    files = sorted((DATA / "kline_daily_enriched").glob(f"date={year}-*"))
    if not files:
        return {"year": year, "rows": 0}
    frames = [pl.read_parquet(f / "part.parquet", columns=["date", "symbol", "turnover_rate"]) for f in files]
    df = pl.concat(frames, how="diagonal_relaxed")
    t = df["turnover_rate"].drop_nulls()
    ok = t.filter((t > 0) & (t <= 100.0)).len()
    return {
        "year": year,
        "rows": df.height,
        "non_null": t.len(),
        "median": round(float(t.median()), 4) if t.len() else None,
        "plausible_ratio": round(ok / t.len(), 6) if t.len() else None,
    }


def m2_panel_vs_enriched(year: int) -> dict:
    p = DATA / "factor_values" / f"{year}.parquet"
    if not p.exists():
        return {"year": year, "panel": None}
    fv = pl.read_parquet(p, columns=["date", "symbol", "turnover_rate"])
    files = sorted((DATA / "kline_daily_enriched").glob(f"date={year}-*"))
    en = pl.concat(
        [pl.read_parquet(f / "part.parquet", columns=["date", "symbol", "turnover_rate"]) for f in files],
        how="diagonal_relaxed",
    )
    j = fv.join(en, on=["date", "symbol"], how="inner", suffix="_en")
    both = j.filter(pl.col("turnover_rate").is_not_null() & pl.col("turnover_rate_en").is_not_null())
    if both.height == 0:
        return {"year": year, "panel": p.stat().st_size, "matched": 0}
    rel = ((pl.col("turnover_rate") - pl.col("turnover_rate_en")).abs()
           / pl.col("turnover_rate_en").abs().clip(lower_bound=1e-12))
    ok = both.filter(rel < 1e-9).height
    return {
        "year": year,
        "matched": both.height,
        "match_ratio": round(ok / both.height, 6),
        "cols": len(pl.read_parquet_schema(p)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=None)
    a = ap.parse_args()
    years = a.years or sorted(int(p.stem) for p in (DATA / "factor_values").glob("*.parquet"))

    print(f"{'year':<6}{'M1 合理率':>12}{'中位%':>10}{'M2 一致率':>12}{'列数':>7}")
    for y in years:
        m1 = m1_enriched(y)
        m2 = m2_panel_vs_enriched(y)
        print(f"{y:<6}{str(m1.get('plausible_ratio')):>12}{str(m1.get('median')):>10}"
              f"{str(m2.get('match_ratio')):>12}{str(m2.get('cols', '-')):>7}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
