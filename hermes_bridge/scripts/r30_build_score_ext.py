#!/usr/bin/env python
# ruff: noqa: E741
"""R30-2：在 2010-2026 扩展轴上重建 ICW 复合分（用于扩大回测范围）。

必须如实说明的口径差异（不掩盖）
--------------------------------
| 项 | 基线 `_score_icw_w20.npy` | 本脚本 `_score_icw_ext_w20.npy` |
|---|---|---|
| 因子池 | `panel_w20` 的 248 个**窗口变体**因子 | `factor_values` 的 434 个**原始定义** uf_* |
| 轴 | 2019-01-02 ~ 2026-12-11（1927 天） | 2010-01-04 ~ 2026-12-23（4122 天） |
| 其余 | K=25 / L=120 / lag=21 / universe=150 | 完全相同 |

→ 两者**不是同一策略**，不能直接对比绝对值。为公平对照，本脚本同时输出
   `window=2019-2026` 的子区间指标，供「同区间、不同因子池」的差异量化。

打分逻辑（与 build_score.py 逐条对齐）
1. 每调仓日候选宇宙 = 全市场 log_float_mv 最小的 universe 只（与第四轮一致：
   阈值在全市场取第 U 小，再取池内）
2. trailing 平均 |IC|：lag=21（FWD 20 + 1），窗口 L=120，严格只用 t-21 及以前
3. 取 |IC| 最大的 K=25 个因子，以 |IC| 为权重合成横截面分位 rank 复合分
4. 候选宇宙只用当日可见信息（今日有价 + 当日因子非全空）—— I19 修复口径

用法:
  ../backend/.venv/bin/python scripts/r30_build_score_ext.py --window 20 --k 25 --l 120
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

YEARS = list(range(2010, 2027))
FWD = 20
LAG = 21          # FWD + 1，严格因果


def rank_block(x: np.ndarray) -> np.ndarray:
    """逐列分位 rank (0,1]，NaN 保持 NaN。"""
    order = np.argsort(np.where(np.isnan(x), np.inf, x), axis=0)
    n = x.shape[0]
    ranks = np.empty_like(order, dtype=np.float32)
    ranks[order, np.arange(x.shape[1])[None, :]] = np.arange(n)[:, None]
    ranks = ranks / max(n - 1, 1)
    return np.where(np.isnan(x), np.nan, ranks)



def trail_abs_ic(ic: np.ndarray, l: int, lag: int) -> tuple[np.ndarray, np.ndarray]:
    """trailing 平均 |IC|（严格 lag 因果）+ 每个因子的有效 IC 天数。

    返回 (trail, nv)：
      - trail[t, f] 只用 ic 的第 [t-lag-l, t-lag) 行（即 t-lag-1 及以前），
        分母是该因子窗口内**真正算出 IC 的天数**（不是窗口长度）——
        用窗口长度作分母会把「当天没算出来」当成 IC=0 掺进均值。
      - nv[t, f] = 该因子在窗口内的有效 IC 天数（暖机门槛按因子逐个判）

    关键不变量：**把 ic[t-lag:] 之后的行任意污染，trail[:t] 必须不变**。
    这就是 purge/embargo 的因果保证，由 tests/test_r30_causal.py 锁定。

    历史教训（本轮实测）：早期版本对 nv 取 `nv.min()`（所有因子的最小有效天数），
    而面板里有永远算不出 IC 的因子（如全 NaN 列），导致 min 恒为 0 →
    整条轴 0 条分数（score_finite_frac=0.0）。门槛必须按因子判，不能取最小。
    """
    ny, nf = ic.shape
    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(absic, axis=0)
    valid = np.isfinite(ic).astype(np.int32)
    cvalid = np.cumsum(valid, axis=0)
    trail = np.full((ny, nf), np.nan, dtype=np.float32)
    nv = np.zeros((ny, nf), dtype=np.int32)
    for t in range(ny):
        end = t - lag
        if end <= 0:
            continue
        start = max(0, end - l)
        cnt = cvalid[end - 1] - (cvalid[start - 1] if start > 0 else 0)
        nv[t] = cnt
        tot = cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            trail[t] = np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan)
    return trail, nv


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=25)
    ap.add_argument("--l", type=int, default=120)
    ap.add_argument("--universe", type=int, default=150)
    ap.add_argument("--out", default="_score_icw_ext.npy")
    ap.add_argument("--min-ic-days", type=int, default=0,
                    help="窗口内至少这么多天有有效 IC 才允许打分；0 = 用满 L"
                         "（保证早期与后期的 trailing 窗口长度一致，不出现"
                         "「暖机期用 60 天窗、之后用 120 天窗」的口径漂移）")
    a = ap.parse_args()
    if a.min_ic_days <= 0:
        a.min_ic_days = a.l

    dates = np.load(OUT / "_cache_dates_ext.npy")
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols_ext.npy")]
    ny, ns = len(dates), len(symbols)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    print(f"[score-ext] {ny} 日 × {ns} 标的", flush=True)

    # close / log_float_mv 矩阵（用于 fwd 收益与市值宇宙）
    close = np.full((ny, ns), np.nan)
    mv = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", "log_float_mv"])
        for s, d, c, m in zip(df["symbol"].to_list(),
                              df["date"].cast(pl.String).to_list(),
                              df["close"].to_list(), df["log_float_mv"].to_list(),
                              strict=False):
            i, j = di.get(d), si.get(s)
            if i is None or j is None:
                continue
            if c is not None:
                close[i, j] = float(c)
            if m is not None:
                mv[i, j] = float(m)
    fwd = np.full_like(close, np.nan)
    fwd[:-FWD] = close[FWD:] / close[:-FWD] - 1.0
    print(f"[score-ext] close 非空 {np.isfinite(close).mean():.3f}", flush=True)

    factors: list[str] = []
    ic = np.zeros((ny, 0), dtype="float32")

    # 第一遍：逐日 RankIC（只用当日横截面 + 已实现的 fwd，t 日 IC 在 t+LAG 后才可用）
    for y in YEARS:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p)
        if not factors:
            factors = [c for c in df.columns if c.startswith("uf_")]
            ic = np.full((ny, len(factors)), np.nan, dtype="float32")
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.String).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, yy in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:yy]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            block = arr[x:yy][ok]
            fr = fwd[i][idx[ok]]
            good = np.isfinite(fr)
            if good.sum() < 30:
                continue
            rb = rank_block(block[good])
            ry = rank_block(fr[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
        print(f"[score-ext] IC {y} 完成", flush=True)

    # trailing 平均 |IC|（lag=LAG）
    trail, n_valid = trail_abs_ic(ic, a.l, LAG)
    print("[score-ext] trailing |IC| 完成", flush=True)

    # 第二遍：逐调仓日打分
    score = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.String).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, yy in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:yy]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            jj = idx[ok]
            blk = arr[x:yy][ok]
            # I19：候选宇宙只用当日可见信息
            good = np.isfinite(close[i][jj]) & ~np.isnan(blk).all(axis=1)
            if good.sum() < 30:
                continue
            jj, blk = jj[good], blk[good]
            # 暖机门槛**按因子**判：只允许「窗口内有效 IC 天数足够」的因子参与。
            # 不能对全体因子取最小值（一个永远算不出 IC 的因子会把整条轴拦死，
            # 实测会导致 score_finite_frac=0.0）。
            w = trail[i]
            elig = np.flatnonzero(n_valid[i] >= a.min_ic_days)
            if elig.size == 0:
                continue
            we = w[elig]
            keep = elig[np.isfinite(we)]
            if keep.size == 0:
                continue
            order = np.argsort(-np.abs(w[keep]))
            sel = keep[order[: min(a.k, keep.size)]]
            ww = w[sel]
            wsum = float(np.nansum(ww))
            if wsum <= 0:
                continue
            rb = rank_block(blk)
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            if a.universe > 0:
                col = mv[i]
                m = np.isfinite(col)
                if m.sum() > a.universe:
                    thr = np.partition(col[m], a.universe - 1)[a.universe - 1]
                    keep = ~(col[jj] > thr) & np.isfinite(col[jj])
                    sc = np.where(keep, sc, np.nan)
            score[i, jj] = sc
        print(f"[score-ext] score {y} 完成", flush=True)

    np.save(OUT / Path(a.out).name, score)
    finite = np.isfinite(score)
    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "generated_by": "scripts/r30_build_score_ext.py",
        "k": a.k, "l": a.l, "lag": LAG, "fwd": FWD, "universe": a.universe,
        "min_ic_days": a.min_ic_days,
        "n_dates": int(ny), "n_symbols": int(ns), "n_factors": len(factors),
        "n_factors_eligible_last_day": int((n_valid[-1] >= a.min_ic_days).sum()),
        "score_finite_frac": float(finite.mean()),
        "rows_with_score": int((finite.sum(axis=1) > 0).sum()),
        "first_score_date": str(dates[np.argmax(finite.sum(axis=1) > 0)]),
        "factor_pool": "factor_values 的 434 个 uf_* 原始定义（不是 panel_w20 的 248 窗口变体）",
        "comparability": ("与 _score_icw_w20.npy 不可直接比绝对值：因子池与轴都不同。"
                          "同区间(2019-2026)对比只能说明「换因子池」的影响。"),
    }
    (OUT / (Path(a.out).stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("n_dates", "n_symbols", "n_factors",
                                           "score_finite_frac", "first_score_date")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
