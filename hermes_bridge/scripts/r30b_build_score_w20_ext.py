#!/usr/bin/env python
# ruff: noqa: E741
"""R30b：用与 R29 同源的 panel_w20 因子池，在 2010-2026 扩展轴上重建 ICW 复合分。

为什么需要它
------------
R30 的第一次扩展回测用的是 `factor_values` 的 434 个**原始定义**因子，
而 R29 基线用的是 `panel_w20` 的 **248 个窗口变体**因子 —— 因子池不同，
两者绝对值不可比（R30 报告 §4 已如实记录这个限制）。

本脚本把限制消掉：从新窗口面板 `window_panels_20261215/panel_w20`
（已与旧研究面板逐值对拍一致，见 scripts/verify_window_panel_parity.py）
取因子，限制在「旧 panel_w20 也有的那些」上，在 2010-2026 轴上重算分数。

因子池口径
----------
旧 panel_w20 = 248 个 `*__w20` 列。其中 **210 个** 在新面板里存在；
另 38 个（`uf_mid_*`、`uf_alpha101_084` 等）在新面板里没有 —— 如实记录，
不补算（补算会引入新的口径差异）。

其余参数与 R29 基线完全一致：K=25 / L=120 / lag=21 / universe=150 /
min_ic_days=L（满窗暖机）。

用法:
  ../backend/.venv/bin/python scripts/r30b_build_score_w20_ext.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
PANEL = PROJECT / "data" / "research" / "window_panels_20261215" / "panel_w20"
OLD_PANEL = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"
OUT = HERE / "out"

YEARS = list(range(2010, 2027))
FWD = 20
LAG = 21

sys.path.insert(0, str(HERE / "scripts"))
from r30_build_score_ext import rank_block, trail_abs_ic  # noqa: E402


def factor_pool() -> list[str]:
    """旧 panel_w20 的 248 个因子 ∩ 新 panel_w20 的列。"""
    old = pl.scan_parquet(OLD_PANEL / "2020.parquet").collect_schema().names()
    old_base = [c[: -len("__w20")] for c in old if c.endswith("__w20")]
    new = set(pl.scan_parquet(PANEL / "2018.parquet").collect_schema().names())
    return [c for c in old_base if c in new]


def trail_build_score(ic: np.ndarray, l: int, lag: int) -> np.ndarray:
    """build_score.py 的原始实现：分母 = 窗口长度（缺失 IC 当 0），无暖机门槛。

    R30d 实测：本实现与既有 `_score_icw_w20.npy` 的 corr = 0.99995、平均差 5e-4，
    而 `trail_abs_ic` 版本 corr 0.99316、最大差 0.58 —— 两者不等价。
    为了把「扩大回测范围」的差异归因清楚，必须能用**原实现**在扩展轴上重算。
    """
    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(absic, axis=0)
    ny = ic.shape[0]
    trail = np.full_like(absic, np.nan)
    for t in range(ny):
        end = t - lag
        if end <= 0:
            continue
        start = max(0, end - l)
        trail[t] = (cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)) / max(end - start, 1)
    return trail


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--logic", choices=("trail_abs", "build_score"), default="trail_abs",
                    help="trail_abs = 分母取有效 IC 天数 + 按因子暖机门槛（R30/R30b）；"
                         "build_score = 与 build_score.py 逐行一致（用于归因）")
    ap.add_argument("--out", default="_score_icw_w20_ext.npy")
    args = ap.parse_args()

    k, l, universe = 25, 120, 150
    dates = np.array([str(d) for d in np.load(OUT / "_cache_dates_ext.npy")])
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols_ext.npy")]
    ny, ns = len(dates), len(symbols)
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}

    factors = factor_pool()
    print(f"[w20-ext] {ny} 日 × {ns} 标的 | 因子 {len(factors)} 个", flush=True)

    # close / log_float_mv 用于 fwd 收益与市值宇宙（取主面板，与分数来源无关）
    close = np.full((ny, ns), np.nan)
    mv = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = PROJECT / "data" / "factor_values" / f"{y}.parquet"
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

    ic = np.full((ny, len(factors)), np.nan, dtype="float32")
    for y in YEARS:
        p = PANEL / f"{y}.parquet"
        if not p.is_file():
            print(f"  缺 {y} 面板，跳过", flush=True)
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", *factors])
        sub = df.sort(["date", "symbol"])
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
            blk = arr[x:yy][ok]
            fr = fwd[i][idx[ok]]
            good = np.isfinite(fr)
            if good.sum() < 30:
                continue
            rb = rank_block(blk[good])
            ry = rank_block(fr[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
        print(f"[w20-ext] IC {y} 完成", flush=True)

    if args.logic == "build_score":
        trail = trail_build_score(ic, l, LAG)
        n_valid = None
    else:
        trail, n_valid = trail_abs_ic(ic, l, LAG)
    print(f"[w20-ext] trailing |IC| 完成（logic={args.logic}）", flush=True)

    score = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = PANEL / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = df.select(factors).to_numpy().astype(np.float32)
        dcol = df["date"].cast(pl.String).to_numpy()
        scol = df["symbol"].to_numpy()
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
            good = np.isfinite(close[i][jj]) & ~np.isnan(blk).all(axis=1)
            if good.sum() < 30:
                continue
            jj, blk = jj[good], blk[good]
            w = trail[i]
            if args.logic == "build_score":
                # 与 build_score.py 逐行一致：全 NaN 退化为全因子等权，否则按 w 降序取 top-k
                if np.all(np.isnan(w)):
                    sel = np.arange(len(factors))
                    ww = np.ones(len(factors))
                else:
                    sel = np.argsort(-np.nan_to_num(w, nan=0.0))[:k]
                    ww = w[sel]
            else:
                elig = np.flatnonzero(n_valid[i] >= l)
                if elig.size == 0:
                    continue
                keep = elig[np.isfinite(w[elig])]
                if keep.size == 0:
                    continue
                order = np.argsort(-np.abs(w[keep]))
                sel = keep[order[: min(k, keep.size)]]
                ww = w[sel]
            wsum = float(np.nansum(ww))
            if wsum <= 0:
                continue
            rb = rank_block(blk)
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            col = mv[i]
            m = np.isfinite(col)
            if m.sum() > universe:
                thr = np.partition(col[m], universe - 1)[universe - 1]
                keepu = ~(col[jj] > thr) & np.isfinite(col[jj])
                sc = np.where(keepu, sc, np.nan)
            score[i, jj] = sc
        print(f"[w20-ext] score {y} 完成", flush=True)

    out_name = args.out
    np.save(OUT / out_name, score)
    finite = np.isfinite(score)
    meta = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "generated_by": "scripts/r30b_build_score_w20_ext.py",
        "k": k, "l": l, "lag": LAG, "fwd": FWD, "universe": universe,
        "min_ic_days": l, "logic": args.logic,
        "n_dates": int(ny), "n_symbols": int(ns), "n_factors": len(factors),
        "score_finite_frac": float(finite.mean()),
        "rows_with_score": int((finite.sum(axis=1) > 0).sum()),
        "first_score_date": str(dates[np.argmax(finite.sum(axis=1) > 0)]),
        "factor_pool": "旧 panel_w20 的 248 个因子 ∩ 新 panel_w20 列（210 个）",
        "missing_38": "旧面板里新面板没有的因子（uf_mid_* / uf_alpha101_084 等）未补算",
        "comparability": "与 R29 基线同源因子池，但少 38 个因子；同区间结果仍可能有小幅差异",
    }
    (OUT / (Path(out_name).stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k2: meta[k2] for k2 in ("n_factors", "score_finite_frac",
                                              "first_score_date", "rows_with_score")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
