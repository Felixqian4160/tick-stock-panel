#!/usr/bin/env python3
"""R119 —— 低 beta 因子（−uf_acad_r_beta）C00 harness 单因子验证（PREREG_R119_LOW_BETA.md）。

口径同 r29_candidates（C00）：score=逐日横截面 rank 百分位、invvol、m_pos=50、hold=20、
5 offset、双闸门、成本 0.0014。
用法：../backend/.venv/bin/python scripts/r119_low_beta.py
产物：out/r119_low_beta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    apply_st_mask,
    causal_ladder,
    load,
    run_candidate,
    vol_matrix,
)

OUT = HERE / "out"
FV = ROOT / "data" / "factor_values"
FACTOR = "uf_acad_r_beta"


def build_scores(dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    sym_idx = {s: i for i, s in enumerate(symbols)}
    date_idx = {d: i for i, d in enumerate(dates)}
    frames = []
    for f in sorted(FV.glob("*.parquet")):
        frames.append(pl.read_parquet(f, columns=["symbol", "date", FACTOR])
                      .with_columns(pl.col("date").cast(pl.Utf8)))
    df = pl.concat(frames)
    m = np.full((dates.size, symbols.size), np.nan)
    d = df["date"].to_numpy()
    s = df["symbol"].to_numpy()
    v = df[FACTOR].to_numpy().astype(float)
    ti = np.array([date_idx.get(x, -1) for x in d])
    si = np.array([sym_idx.get(x, -1) for x in s])
    ok = (ti >= 0) & (si >= 0) & np.isfinite(v)
    m[ti[ok], si[ok]] = v[ok]
    m = -m  # 低 beta 更好
    r = np.full_like(m, np.nan)
    for t in range(m.shape[0]):
        row = m[t]
        ok_row = np.isfinite(row)
        if ok_row.sum() < 2:
            continue
        order = np.argsort(row[ok_row])
        pct = np.empty(ok_row.sum())
        pct[order] = np.arange(1, ok_row.sum() + 1) / ok_row.sum()
        r[t, ok_row] = pct
    return apply_st_mask(r)


def main() -> int:
    data = load()
    ret, dates = data["ret"], data["dates"]
    symbols = np.load(OUT / "_cache_symbols.npy")
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    sc = build_scores(dates, symbols)

    cands = [
        {"name": "C00_baseline", "desc": "基线 ICW + invvol + 双闸门", "score": data["score"],
         "exposure": exp_dual},
        {"name": "H1_low_beta", "desc": "−uf_acad_r_beta 单因子 rank", "score": sc,
         "exposure": exp_dual},
    ]
    res = {"round": "R119", "prereg": "PREREG_R119_LOW_BETA.md",
           "harness": "r29_candidates 同口径（5 offset、IS 2020-24 / OOS 2025-26）",
           "candidates": []}
    for c in cands:
        r = run_candidate(c, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{r['name']:16s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")

    (OUT / "r119_low_beta.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
