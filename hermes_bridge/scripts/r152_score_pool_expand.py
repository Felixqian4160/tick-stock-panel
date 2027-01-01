#!/usr/bin/env python3
"""R152 —— 打分因子池扩容：factor_values 440 uf_ + factor_values_mid 99 mid_。

用法：../backend/.venv/bin/python scripts/r152_score_pool_expand.py --window 20 --k 25 --l 120 --out _score_icw_fv440_mid99.npy
产物：out/_score_icw_fv440_mid99.npy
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

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import build_score as bs  # noqa: E402
from regime_core import FV_DIR, LAG  # noqa: E402

OUT = HERE / "out"
PROJECT = HERE.parent
MID_DIR = PROJECT / "data" / "factor_values_mid"
YEARS = list(range(2019, 2027))


def load_frames() -> list[pl.DataFrame]:
    """读 factor_values（440 uf_）+ 左连 factor_values_mid（99 mid_），按年返回。"""
    out: list[pl.DataFrame] = []
    for y in YEARS:
        f = FV_DIR / f"{y}.parquet"
        m = MID_DIR / f"{y}.parquet"
        if not f.is_file():
            continue
        df = pl.read_parquet(f)
        if m.is_file():
            md = pl.read_parquet(m)
            df = df.join(md, on=["symbol", "date"], how="left")
        out.append(df.with_columns(pl.col("date").cast(pl.String)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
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

    frames = load_frames()
    factors = [c for c in frames[0].columns
               if c.startswith("uf_") or c.startswith("mid_")]
    ic = np.full((ny, len(factors)), np.nan)
    score = np.full((ny, ns), np.nan)
    n_days_used = 0

    for df in frames:
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].to_numpy()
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
            rb = bs.rank_block(block[good])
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

    for df in frames:
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].to_numpy()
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
            rb = bs.rank_block(arr[x:y][ok][good])
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            if a.universe > 0:
                col = mv[i]
                m = ~np.isnan(col)
                if m.sum() > a.universe:
                    thr = np.partition(col[m], a.universe - 1)[a.universe - 1]
                    keep = ~(col[jj] > thr)
                    keep &= ~np.isnan(col[jj])
                    sc = np.where(keep, sc, np.nan)
            score[i, jj] = sc

    np.save(OUT / Path(a.out).name, score)
    meta = {"generated_at": datetime.now(UTC).astimezone().isoformat(), "window": a.window,
            "k": a.k, "l": a.l, "lag": LAG, "universe": a.universe, "n_dates": ny,
            "n_symbols": ns, "n_factors": len(factors),
            "n_days_ic_used": n_days_used,
            "score_finite_frac": float(np.isfinite(score).mean())}
    (OUT / (Path(a.out).stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False)[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
