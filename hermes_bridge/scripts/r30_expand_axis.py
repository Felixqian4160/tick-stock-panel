#!/usr/bin/env python
"""R30-1：把回测轴从 2019-2026 扩到 2010-2026（更长时间跨度 / 更多市场状态）。

为什么必须重建而不是复用 `_cache_ret.npy`
------------------------------------------
`_cache_ret.npy` 的日期轴只有 1927 天（2019-01-02 ~ 2026-12-11），因为它来自
`regime_core.YEARS = range(2019, 2027)`。而 `data/factor_values/` 实际有
2010-2026 共 17 年、每年 ~19 万行、列结构完全一致（546 列 / 434 个 uf_*）。
要评估「更多市场状态」（2015 杠杆牛+股灾、2018 熊市），轴必须包含 2010-2018。

口径（与既有缓存严格一致，便于对照）
------------------------------------
- 收益 = close_t / close_{t-1} − 1，close 为前复权（ex_factor 归一方案）
- 矩阵形状 (交易日 × 标的)，缺值为 NaN
- breadth = 全池 (close > ma20) 占比（与 r5_breadth_speed 同定义）
- mom60  = 全市场等权日收益的 60 日累计（与 _r5_mom60 同定义）

产物（全部写到 out/，文件名带 _ext 后缀，不覆盖任何既有缓存）
- out/_cache_ret_ext.npy / _cache_dates_ext.npy / _cache_symbols_ext.npy
- out/_cache_breadth_ext.npy / _cache_mom60_ext.npy
- out/r30_axis_meta.json
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

YEARS = list(range(2010, 2027))


def main() -> int:
    frames = []
    for y in YEARS:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            print(f"缺 {y}，跳过")
            continue
        cols = pl.read_parquet_schema(p)
        use = [c for c in ("symbol", "date", "close", "ma20") if c in cols]
        frames.append(pl.read_parquet(p, columns=use))
    df = pl.concat(frames).with_columns(pl.col("date").cast(pl.String))
    df = df.sort(["date", "symbol"])

    dates = np.array(sorted(df["date"].unique().to_list()))
    symbols = sorted(df["symbol"].unique().to_list())
    ny, ns = len(dates), len(symbols)
    print(f"轴: {ny} 交易日 × {ns} 标的（{dates[0]} ~ {dates[-1]}）")

    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    close = np.full((ny, ns), np.nan)
    above = np.full((ny, ns), np.nan)
    has_ma = "ma20" in df.columns
    for d, s, c, m in zip(df["date"].to_list(), df["symbol"].to_list(),
                          df["close"].to_list(),
                          df["ma20"].to_list() if has_ma else [None] * df.height,
                          strict=False):
        i, j = di[d], si[s]
        if c is not None:
            close[i, j] = float(c)
        if m is not None and c is not None:
            above[i, j] = 1.0 if float(c) > float(m) else 0.0

    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0

    # breadth：全池 (close > ma20) 占比；当日无 ma20 的标的剔除分母
    breadth = np.full(ny, np.nan)
    for i in range(ny):
        row = above[i]
        ok = ~np.isnan(row)
        if ok.sum() >= 50:
            breadth[i] = float(row[ok].mean())

    # mom60：全市场等权日收益的 60 日累计（严格用 t 及以前，无前视）
    mkt = np.nanmean(np.where(np.isfinite(ret), ret, np.nan), axis=1)
    mkt = np.where(np.isfinite(mkt), mkt, 0.0)
    mom60 = np.full(ny, np.nan)
    for i in range(60, ny):
        mom60[i] = float(np.prod(1.0 + mkt[i - 59: i + 1]) - 1.0)

    np.save(OUT / "_cache_ret_ext.npy", ret)
    np.save(OUT / "_cache_dates_ext.npy", dates)
    np.save(OUT / "_cache_symbols_ext.npy", np.array(symbols))
    np.save(OUT / "_cache_breadth_ext.npy", breadth)
    np.save(OUT / "_cache_mom60_ext.npy", mom60)

    by_year = {}
    for y in YEARS:
        m = np.char.startswith(dates.astype(str), str(y))
        if m.any():
            by_year[str(y)] = int(m.sum())

    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "generated_by": "scripts/r30_expand_axis.py",
        "years": [int(y) for y in by_year],
        "n_dates": int(ny),
        "n_symbols": int(ns),
        "date_range": [str(dates[0]), str(dates[-1])],
        "trading_days_by_year": by_year,
        "ret_nonnull_frac": float(np.isfinite(ret).mean()),
        "breadth_nonnull": int(np.isfinite(breadth).sum()),
        "mom60_nonnull": int(np.isfinite(mom60).sum()),
        "note": ("close 为前复权（ex_factor 归一方案）；ret 用 close_t/close_{t-1}-1；"
                 "breadth=全池 close>ma20 占比；mom60=等权日收益 60 日累计"),
    }
    (OUT / "r30_axis_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("n_dates", "n_symbols", "date_range",
                                           "ret_nonnull_frac", "breadth_nonnull")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
