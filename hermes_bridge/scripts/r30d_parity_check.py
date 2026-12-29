#!/usr/bin/env python
# ruff: noqa: E741
"""R30d：打分实现等价性检验（必须做，否则扩大回测的差异无法归因）。

问题
----
R30b 用 `trail_abs_ic`（分母 = 窗口内**有效 IC 天数**，且按因子判暖机门槛）
重算了分数；`build_score.py`（R29 基线 `_score_icw_w20.npy` 的生成者）用的是
「分母 = 窗口长度 + 全 NaN 时退化为全因子等权」。两者数学上不等价。

如果不先把这一点钉死，就无法判断「扩展轴上 2019-2026 子区间从 +2.47% 掉到
−2.06%」是**轴/因子池**造成的，还是**我换了打分实现**造成的。

做法
----
在同一轴（R29 的 1927 日 × 1337 标的）、同一面板（`window_variants_20261212`
的 248 个窗口变体因子）上，分别用两套逻辑算分，再与既有
`out/_score_icw_w20.npy` 逐位比较：

  A = build_score.py 逻辑（参照实现，必须与既有文件一致）
  B = trail_abs_ic + 按因子暖机门槛（R30/R30b 用的实现）

判据：
  - A 与既有文件必须**逐位一致**（否则参照实现本身有问题）
  - B 与 A 的差异必须被量化并解释；若差异大到能改变排序，则 R30b 的分数
    与 R29 基线**不可直接对比**，必须在报告里写明。

用法: ../backend/.venv/bin/python scripts/r30d_parity_check.py
"""
from __future__ import annotations

import json
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out"
FV = PROJECT / "data" / "factor_values"
PANEL = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"

sys.path.insert(0, str(HERE / "scripts"))
from r30_build_score_ext import rank_block, trail_abs_ic  # noqa: E402

YEARS = list(range(2019, 2027))
FWD = 20
LAG = 21
K, L, UNIVERSE = 25, 120, 150


def load_axis():
    dates = np.array([str(d) for d in np.load(OUT / "_cache_dates.npy")])
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    return dates, symbols


def load_close_mv(dates, symbols):
    ny, ns = len(dates), len(symbols)
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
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
    return close, mv


def panel_factors() -> list[str]:
    cols = pl.scan_parquet(PANEL / "2020.parquet").collect_schema().names()
    return [c[: -len("__w20")] for c in cols if c.endswith("__w20")]


def ic_matrix(dates, symbols, factors, close):
    """逐日 RankIC（与 build_score.py 逐行一致：good = ~isnan(fwd)）。"""
    ny = len(dates)
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    fwd = np.full_like(close, np.nan)
    fwd[:-FWD] = close[FWD:] / close[:-FWD] - 1.0
    ic = np.full((ny, len(factors)), np.nan, dtype="float32")
    for y in YEARS:
        p = PANEL / f"{y}.parquet"
        if not p.is_file():
            continue
        cols = [f"{f}__w20" for f in factors]
        df = pl.read_parquet(p, columns=["symbol", "date", *cols]).sort(["date", "symbol"])
        arr = df.select(cols).to_numpy().astype(np.float32)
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
            blk = arr[x:yy][ok]
            fr = fwd[i][idx[ok]]
            good = ~np.isnan(fr)
            if good.sum() < 30:
                continue
            rb = rank_block(blk[good])
            ry = rank_block(fr[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
    return ic


def trail_build_score(ic: np.ndarray, l: int, lag: int) -> np.ndarray:
    """build_score.py 的原始实现：分母 = 窗口长度，NaN 当 0。"""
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


def score_from(dates, symbols, factors, close, mv, trail, n_valid, mode: str) -> np.ndarray:
    """mode='A' 用 build_score 的选择与权重；mode='B' 用按因子暖机门槛。"""
    ny, ns = len(dates), len(symbols)
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    score = np.full((ny, ns), np.nan)
    for y in YEARS:
        p = PANEL / f"{y}.parquet"
        if not p.is_file():
            continue
        cols = [f"{f}__w20" for f in factors]
        df = pl.read_parquet(p, columns=["symbol", "date", *cols]).sort(["date", "symbol"])
        arr = df.select(cols).to_numpy().astype(np.float32)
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
            good = ~np.isnan(close[i][jj]) & ~np.isnan(arr[x:yy][ok]).all(axis=1)
            if good.sum() < 30:
                continue
            jj = jj[good]
            w = trail[i]
            if mode == "A":
                if np.all(np.isnan(w)):
                    sel = np.arange(len(factors))
                    ww = np.ones(len(factors))
                else:
                    sel = np.argsort(-np.nan_to_num(w, nan=0.0))[:K]
                    ww = w[sel]
            else:
                elig = np.flatnonzero(n_valid[i] >= L)
                if elig.size == 0:
                    continue
                keep = elig[np.isfinite(w[elig])]
                if keep.size == 0:
                    continue
                order = np.argsort(-np.abs(w[keep]))
                sel = keep[order[: min(K, keep.size)]]
                ww = w[sel]
            wsum = float(np.nansum(ww))
            if wsum <= 0:
                continue
            rb = rank_block(arr[x:yy][ok][good])
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            col = mv[i]
            m = ~np.isnan(col)
            if m.sum() > UNIVERSE:
                thr = np.partition(col[m], UNIVERSE - 1)[UNIVERSE - 1]
                keepu = ~(col[jj] > thr)
                keepu &= ~np.isnan(col[jj])
                sc = np.where(keepu, sc, np.nan)
            score[i, jj] = sc
    return score


def compare(name: str, a: np.ndarray, b: np.ndarray) -> dict:
    m = np.isfinite(a) & np.isfinite(b)
    only_a = int((np.isfinite(a) & ~np.isfinite(b)).sum())
    only_b = int((~np.isfinite(a) & np.isfinite(b)).sum())
    if m.sum() == 0:
        return {"name": name, "common": 0, "only_a": only_a, "only_b": only_b}
    diff = np.abs(a[m] - b[m])
    return {
        "name": name, "common": int(m.sum()), "only_a": only_a, "only_b": only_b,
        "max_abs_diff": float(diff.max()), "mean_abs_diff": float(diff.mean()),
        "corr": float(np.corrcoef(a[m], b[m])[0, 1]),
        "sign_agree": float((np.sign(a[m]) == np.sign(b[m])).mean()),
        "identical": bool(np.array_equal(a[m], b[m])),
    }


def main() -> int:
    dates, symbols = load_axis()
    factors = panel_factors()
    print(f"[parity] 轴 {len(dates)} 日 × {len(symbols)} 标的 | 因子 {len(factors)}", flush=True)
    close, mv = load_close_mv(dates, symbols)
    ic = ic_matrix(dates, symbols, factors, close)
    print("[parity] IC 完成", flush=True)

    ref = np.load(OUT / "_score_icw_w20.npy")

    trail_a = trail_build_score(ic, L, LAG)
    score_a = score_from(dates, symbols, factors, close, mv, trail_a, None, "A")
    print("[parity] A（build_score 逻辑）完成", flush=True)

    trail_b, n_valid = trail_abs_ic(ic, L, LAG)
    score_b = score_from(dates, symbols, factors, close, mv, trail_b, n_valid, "B")
    print("[parity] B（trail_abs_ic + 暖机门槛）完成", flush=True)

    res = {
        "axis": {"n_dates": len(dates), "n_symbols": len(symbols)},
        "n_factors": len(factors), "k": K, "l": L, "lag": LAG, "universe": UNIVERSE,
        "A_vs_ref": compare("A_vs_ref", score_a, ref),
        "B_vs_ref": compare("B_vs_ref", score_b, ref),
        "A_vs_B": compare("A_vs_B", score_a, score_b),
    }
    (OUT / "r30d_parity.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in ("A_vs_ref", "B_vs_ref", "A_vs_B"):
        print(k, json.dumps(res[k], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
