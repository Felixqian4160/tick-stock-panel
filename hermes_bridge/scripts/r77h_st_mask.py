#!/usr/bin/env python3
"""R77h —— 由 st_history 构建 (date × symbol) 的 ST 掩码，并统计「不排除时」会选中多少 ST。

产物：
  hermes_bridge/out/_cache_st_mask.npy   bool[T, N]（True = 当日该标的为 ST）
  hermes_bridge/out/r77h_st_mask.json   统计（含 st_picks_before：基线 top50 里 ST 的个数）
用法：../backend/.venv/bin/python scripts/r77h_st_mask.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
ROOT = HERE.parent
HOLD, M_POS = 20, 50
OFFSETS = (0, 1, 2, 3, 4)


def build_mask() -> tuple[np.ndarray, dict]:
    import polars as pl

    hist = pl.read_parquet(ROOT / "data" / "research" / "st_history.parquet")
    dates = np.array([str(d) for d in np.load(OUT / "_cache_dates.npy")])
    symbols = np.array([str(s) for s in np.load(OUT / "_cache_symbols.npy")])
    n_days, n_sym = dates.size, symbols.size
    mask = np.zeros((n_days, n_sym), dtype=bool)

    hist = hist.with_columns(
        pl.col("start_date").cast(pl.Utf8).alias("sd"),
        pl.col("end_date").cast(pl.Utf8).alias("ed"),
    ).filter(pl.col("is_st"))

    by_sym = hist.group_by("symbol").agg(
        pl.col("sd").alias("starts"), pl.col("ed").alias("ends"))
    sym_idx = {s: i for i, s in enumerate(symbols.tolist())}
    n_cells = 0
    for row in by_sym.iter_rows(named=True):
        j = sym_idx.get(row["symbol"])
        if j is None:
            continue
        starts = np.array(sorted(row["starts"]))
        ends = np.array([row["ends"][row["starts"].index(s)] for s in starts])
        # 当日日期落在任一 [start, end] 内即 ST
        for a, b in zip(starts, ends, strict=True):
            i0 = np.searchsorted(dates, a, side="left")
            i1 = np.searchsorted(dates, b, side="right")
            if i1 > i0:
                mask[i0:i1, j] = True
                n_cells += i1 - i0

    return mask, {"T": n_days, "N": n_sym, "st_cells": int(mask.sum()), "st_symbols_in_axis": int(mask.any(0).sum()),
                  "st_days": int(mask.any(1).sum())}


def main() -> int:
    mask, stats = build_mask()
    np.save(OUT / "_cache_st_mask.npy", mask)

    # 「不排除时」基线 top-50 里会选中多少 ST（每期每 offset 统计一次）
    score = np.load(OUT / "_score_icw_w20.npy")
    n_days = mask.shape[0]
    hits = []
    for off in OFFSETS:
        for t in range(off, n_days - 1, HOLD):
            row = score[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            order = ok[np.argsort(-row[ok])][:M_POS]
            hits.append(int(mask[t][order].sum()))
    stats["st_picks_before"] = int(sum(hits))
    stats["periods"] = len(hits)
    stats["periods_with_st"] = int(sum(1 for x in hits if x > 0))
    # 应用掩码后（score 置 NaN）再数一遍 → 必须为 0
    sc2 = score.copy()
    sc2[mask] = np.nan
    hits2 = []
    for off in OFFSETS:
        for t in range(off, n_days - 1, HOLD):
            row = sc2[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            order = ok[np.argsort(-row[ok])][:M_POS]
            hits2.append(int(mask[t][order].sum()))
    stats["st_picks_after"] = int(sum(hits2))
    stats["note"] = "st_picks_before/after = 不排除/排除 ST 后基线 top50 命中的 ST 次数（5 offset 合计）"
    (OUT / "r77h_st_mask.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
