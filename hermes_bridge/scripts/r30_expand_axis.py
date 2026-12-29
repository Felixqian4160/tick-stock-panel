#!/usr/bin/env python
# ruff: noqa: N806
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
        use = [c for c in ("symbol", "date", "close", "ma20", "mkt_ret_1d")
               if c in cols]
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
    mkt_ret = np.full(ny, np.nan)          # 每日全市场收益（mkt_ret_1d，每股复制同值）
    has_ma = "ma20" in df.columns
    has_mkt = "mkt_ret_1d" in df.columns
    for d, s, c, m, mr in zip(df["date"].to_list(), df["symbol"].to_list(),
                              df["close"].to_list(),
                              df["ma20"].to_list() if has_ma else [None] * df.height,
                              df["mkt_ret_1d"].to_list() if has_mkt else [None] * df.height,
                              strict=False):
        i, j = di[d], si[s]
        if c is not None:
            close[i, j] = float(c)
        if m is not None and c is not None:
            above[i, j] = 1.0 if float(c) > float(m) else 0.0
        if mr is not None and np.isnan(mkt_ret[i]):
            mkt_ret[i] = float(mr)         # 与 polars `.first()` 同义：取当日首个非空

    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0

    # ── 闸门信号：必须与 regime_core.market_features(mkt, 60) 逐位一致 ──
    # R29 的 `_r5_breadth.npy` / `_r5_mom60.npy` 出自 adaptive_lab.load_all()
    # → market_features(mkt, 60)，定义是：
    #   breadth_raw = mean(close > ma20)            # polars mean 自动跳过 null
    #   breadth     = rolling_mean(breadth_raw, 60, min_samples=max(5, 60//3)=20)
    #   mkt_ret     = mkt_ret_1d.first()            # 面板列，每股复制同值
    #   mom         = rolling_sum(mkt_ret, 60, min_samples=20)
    #
    # 早期版本用的是「未平滑 raw breadth + prod(1+r)-1 几何复合」，与 R29 口径
    # 不同 —— 实测两套 breadth 相关仅 0.1947、最大差 0.6671，导致闸门行为完全
    # 不同（同源分数在 2019-2026 子区间 MDD 从 −13.13% 恶化到 −30.94%）。
    WIN = 60
    MIN_S = max(5, WIN // 3)          # = 20，与 market_features 一致

    breadth_raw = np.full(ny, np.nan)
    for i in range(ny):
        row = above[i]
        ok = ~np.isnan(row)
        if ok.any():
            breadth_raw[i] = float(row[ok].mean())

    def _rolling_mean(x: np.ndarray, win: int, min_s: int) -> np.ndarray:
        out = np.full(x.size, np.nan)
        for i in range(x.size):
            w = x[max(0, i - win + 1): i + 1]
            ok = np.isfinite(w)
            if ok.sum() >= min_s:
                out[i] = float(w[ok].mean())
        return out

    def _rolling_sum(x: np.ndarray, win: int, min_s: int) -> np.ndarray:
        out = np.full(x.size, np.nan)
        for i in range(x.size):
            w = x[max(0, i - win + 1): i + 1]
            ok = np.isfinite(w)
            if ok.sum() >= min_s:
                out[i] = float(w[ok].sum())
        return out

    breadth = _rolling_mean(breadth_raw, WIN, MIN_S)

    # mom60：**不是** rolling_sum —— R29 的 `_r5_mom60.npy` 出自 r5_confirm.market_mom60()：
    #   nav = cumprod(1 + nan_to_num(mkt_ret))
    #   mom[t] = nav[t-1] / nav[t-61] - 1        # 几何、且已滞后 1 日（不含 t 当日）
    # 早先写的 rolling_sum(60) 是算术求和且含当日 → 与 R29 相关只有 0.978、系统偏 0.019。
    nav = np.cumprod(1.0 + np.nan_to_num(mkt_ret))
    mom60 = np.full(ny, np.nan)
    for t in range(61, ny):
        mom60[t] = float(nav[t - 1] / nav[t - 61] - 1.0)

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
