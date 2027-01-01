"""第五轮：精简 ICW 复合分构建器（流式、低内存，不保存全量 rank 块）。

与 adaptive_lab.build_scores('icw_small') 口径一致：
  1) 每调仓日取 150 只最小 log_float_mv 作候选宇宙；
  2) trailing 平均 |IC|（默认 L=120，严格 lag=21）排序取 top-K 因子；
  3) 以 |IC| 为权重合成横截面分位 rank 复合分。
差别：逐日即时计算，不缓存 ranks_at（全量 rank 块约 2.4GB，会触发 cgroup OOM）。

用法:
  ../backend/.venv/bin/python scripts/build_score.py --window 120 --out out/_score_icw_w120.npy
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from regime_core import FV_DIR, LAG, VARIANT_DIR, YEARS  # noqa: E402

OUT = BRIDGE / "out"
PROJECT = BRIDGE.parent


def load_axes(window: int) -> tuple[np.ndarray, list[str]]:
    """日期/标的轴必须与 _cache_ret.npy 完全一致（否则分数矩阵无法与回测对齐）。"""
    dates = np.load(OUT / "_cache_dates.npy")
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    if not (VARIANT_DIR / f"panel_w{window}").is_dir():
        raise SystemExit(f"面板不存在: panel_w{window}")
    return dates, symbols


def load_close_mv(dates: np.ndarray, symbols: list[str]):
    """close / log_float_mv 矩阵（factor_values 逐年）。"""
    ny, ns = len(dates), len(symbols)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    close = np.full((ny, ns), np.nan)
    mv = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        avail = set(pl.read_parquet_schema(p).keys())
        cols = [c for c in ("symbol", "date", "close", "log_float_mv") if c in avail]
        df = pl.read_parquet(p, columns=cols)
        mvcol = df["log_float_mv"].to_list() if "log_float_mv" in cols else [None] * df.height
        for s, d, c, m in zip(df["symbol"].to_list(), df["date"].cast(pl.String).to_list(),
                              df["close"].to_list(), mvcol, strict=False):
            i, j = di.get(d), si.get(s)
            if i is None or j is None:
                continue
            if c is not None:
                close[i, j] = float(c)
            if m is not None:
                mv[i, j] = float(m)
    return close, mv


def rank_block(x: np.ndarray) -> np.ndarray:
    """逐列分位 rank (0,1]，NaN 保持 NaN（与 regime_core._ranks 同语义）。"""
    order = np.argsort(np.where(np.isnan(x), np.inf, x), axis=0)
    n = x.shape[0]
    ranks = np.empty_like(order, dtype=np.float32)
    ranks[order, np.arange(x.shape[1])[None, :]] = np.arange(n)[:, None]
    ranks = ranks / max(n - 1, 1)
    return np.where(np.isnan(x), np.nan, ranks)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=int, required=True)
    ap.add_argument("--k", type=int, default=25)
    ap.add_argument("--l", type=int, default=120, help="IC 回看窗口")
    ap.add_argument("--universe", type=int, default=150, help="最小市值候选数，0=不限")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    dates, symbols = load_axes(a.window)
    ny, ns = len(dates), len(symbols)
    print(f"[score] w{a.window}: {ny} 日 × {ns} 标的", flush=True)
    close, mv = load_close_mv(dates, symbols)
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    fwd = np.full_like(close, np.nan)
    fwd[:-20] = close[20:] / close[:-20] - 1.0

    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    files = sorted((VARIANT_DIR / f"panel_w{a.window}").glob("*.parquet"))
    factors: list[str] = []
    ic = np.full((ny, 0), np.nan)
    score = np.full((ny, ns), np.nan)
    n_days_used = 0

    for f in files:
        df = pl.read_parquet(f)
        if not factors:
            factors = [c for c in df.columns if c.startswith("uf_")]
            ic = np.full((ny, len(factors)), np.nan)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.String).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            day = str(dcol[x])
            i = di.get(day)
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            block = arr[x:y][ok]
            yy = fwd[i][idx[ok]]
            good = ~np.isnan(yy)
            if good.sum() < 30:
                continue
            rb = rank_block(block[good])
            ry = rank_block(yy[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
            n_days_used += 1

    # R149 变体：trailing 指数衰减加权 |IC|（半衰期 HL=20，lag=LAG，窗口 L）
    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    trail = np.full_like(absic, np.nan)
    _hl = 20.0
    for t in range(ny):
        end = t - LAG
        if end <= 0:
            continue
        start = max(0, end - a.l)
        win = absic[start:end]
        if win.shape[0] == 0:
            continue
        kk = np.arange(win.shape[0])[::-1]
        wts = np.exp(-np.log(2.0) * kk / _hl)
        trail[t] = np.nansum(win * wts[:, None], axis=0) / wts.sum()

    # 逐调仓日打分（复用已算的 rb：需重新流式读一次，按日即时算）
    for f in files:
        df = pl.read_parquet(f)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.String).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            day = str(dcol[x])
            i = di.get(day)
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            jj = idx[ok]
            # I19 修复：候选宇宙**只用当日可见信息**（今日有价 + 当日因子非全空）。
            # 旧写法 `good = ~np.isnan(fwd[i][jj])` 用了 t+1..t+20 的收益，
            # 等于用「未来 20 日是否停牌」筛宇宙 —— 实盘 t 日无从得知（前视）。
            good = ~np.isnan(close[i][jj]) & ~np.isnan(arr[x:y][ok]).all(axis=1)
            if good.sum() < 30:
                continue
            jj = jj[good]
            w = trail[i]
            if np.all(np.isnan(w)):
                sel = np.arange(len(factors))
                ww = np.ones(len(factors))
            else:
                sel = np.argsort(-np.nan_to_num(w, nan=0.0))[: a.k]
                ww = w[sel]
            wsum = float(np.nansum(ww))
            if wsum <= 0:
                continue
            rb = rank_block(arr[x:y][ok][good])
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            if a.universe > 0:
                # 与第四轮口径完全一致：阈值在全市场（所有有 mv 的标的）上取第 U 小，
                # 再与 813 池取交集 —— 得到「池内最小市值」的真子集（实测 37~127 只）。
                col = mv[i]
                m = ~np.isnan(col)
                if m.sum() > a.universe:
                    thr = np.partition(col[m], a.universe - 1)[a.universe - 1]
                    keep = ~(col[jj] > thr)
                    keep &= ~np.isnan(col[jj])
                    sc = np.where(keep, sc, np.nan)
            score[i, jj] = sc

    finite = np.isfinite(score)
    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "window": a.window, "k": a.k, "l": a.l, "lag": LAG, "universe": a.universe,
        "n_dates": int(ny), "n_symbols": int(ns), "n_factors": len(factors),
        "n_days_ic_used": n_days_used,
        "score_finite_frac": float(finite.mean()),
        "rows_with_score": int((finite.sum(axis=1) > 0).sum()),
        "first_score_date": str(dates[np.argmax(finite.sum(axis=1) > 0)]),
    }
    np.save(OUT / Path(a.out).name, score)
    (OUT / (Path(a.out).stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
