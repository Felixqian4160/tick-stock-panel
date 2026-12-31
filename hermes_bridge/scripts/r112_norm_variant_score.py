#!/usr/bin/env python3
"""R112 —— 复合分标准化变体：rank（基线）vs 缩尾 z-score（单变量）。

复用 build_score.py 的 load_axes / load_close_mv / rank_block，只替换「合成那一步」的标准化：
  --norm rank    → 与 C00 基线完全一致（sanity check，应与 _score_icw_w20.npy 逐位相同）
  --norm z3      → 截面 ±3σ 缩尾后 z-score
  --norm z1_99   → 截面 1%/99% 分位缩尾后 z-score
其余（window/K/L/lag/universe）与 C00 相同：w20 K25 L120 lag21 U150。

用法：
  ../backend/.venv/bin/python scripts/r112_norm_variant_score.py --norm z3 --out _score_icw_w20_z3.npy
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

import build_score as bs  # noqa: E402
from regime_core import LAG, VARIANT_DIR  # noqa: E402

OUT = BRIDGE / "out"


def norm_block(x: np.ndarray, kind: str) -> np.ndarray:
    """逐列横截面标准化。x: (n_stocks, n_factors)，NaN 保持 NaN。"""
    if kind == "rank":
        return bs.rank_block(x)
    y = x.astype(np.float64, copy=True)
    if kind == "z1_99":
        lo = np.nanpercentile(y, 1, axis=0)
        hi = np.nanpercentile(y, 99, axis=0)
        y = np.clip(y, lo[None, :], hi[None, :])
    elif kind == "z3":
        mu = np.nanmean(y, axis=0)
        sd = np.nanstd(y, axis=0)
        y = np.clip(y, (mu - 3 * sd)[None, :], (mu + 3 * sd)[None, :])
    else:
        raise SystemExit(f"unknown norm {kind}")
    mu = np.nanmean(y, axis=0)
    sd = np.nanstd(y, axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = np.where(sd > 0, (y - mu) / sd, np.nan)
    return z.astype(np.float32)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--norm", choices=["rank", "z3", "z1_99"], required=True)
    ap.add_argument("--window", type=int, default=20)
    ap.add_argument("--k", type=int, default=25)
    ap.add_argument("--l", type=int, default=120)
    ap.add_argument("--universe", type=int, default=150)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    dates, symbols = bs.load_axes(a.window)
    ny, ns = len(dates), len(symbols)
    close, mv = bs.load_close_mv(dates, symbols)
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
            rb = bs.rank_block(block[good])          # IC 仍用 rank 相关（Spearman），定义不变
            ry = bs.rank_block(yy[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
            n_days_used += 1

    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(absic, axis=0)
    trail = np.full_like(absic, np.nan)
    for t in range(ny):
        end = t - LAG
        if end <= 0:
            continue
        start = max(0, end - a.l)
        trail[t] = (cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)) / max(end - start, 1)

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
            rb = norm_block(arr[x:y][ok][good], a.norm)
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            if a.universe > 0:
                col = mv[i]
                m = ~np.isnan(col)
                if m.sum() > a.universe:
                    thr = np.partition(col[m], a.universe - 1)[a.universe - 1]
                    keep = ~(col[jj] > thr) & ~np.isnan(col[jj])
                    sc = np.where(keep, sc, np.nan)
            score[i, jj] = sc

    np.save(OUT / Path(a.out).name, score)
    meta = {"generated_at": datetime.now(UTC).astimezone().isoformat(),
            "norm": a.norm, "window": a.window, "k": a.k, "l": a.l, "lag": LAG,
            "universe": a.universe, "n_dates": ny, "n_symbols": ns,
            "n_factors": len(factors), "n_days_ic_used": n_days_used,
            "score_finite_frac": float(np.isfinite(score).mean())}
    (OUT / (Path(a.out).stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())