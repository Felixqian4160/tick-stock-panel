#!/usr/bin/env python3
"""R117 —— 通过三窗口门槛的 mid_* 因子在 C00 harness 的策略层验证。

口径同 r29_candidates（C00）：score=逐日横截面 rank 百分位、invvol、m_pos=50、hold=20、
5 offset、双闸门（breadth/mom60 因果阶梯）、成本 0.0014。
用法：../backend/.venv/bin/python scripts/r117_mid_harness.py
产物：out/r117_mid_harness.json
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
MID = ROOT / "data" / "factor_values_mid"
FACTORS = ["mid_157_lhs", "mid_quan_go_gapma", "mid_042_num", "mid_0ab7cb7d", "mid_157_rrd",
           "mid_quan_lvlh2_sig"]


def build_scores(dates: np.ndarray, symbols: np.ndarray, factor: str) -> np.ndarray:
    sym_idx = {s: i for i, s in enumerate(symbols)}
    date_idx = {d: i for i, d in enumerate(dates)}
    frames = []
    for f in sorted(MID.glob("*.parquet")):
        d = pl.read_parquet(f, columns=["symbol", "date", factor])
        frames.append(d)
    df = pl.concat(frames).with_columns(pl.col("date").cast(pl.Utf8))
    m = np.full((dates.size, symbols.size), np.nan)
    d = df["date"].to_numpy()
    s = df["symbol"].to_numpy()
    v = df[factor].to_numpy().astype(float)
    ti = np.array([date_idx.get(x, -1) for x in d])
    si = np.array([sym_idx.get(x, -1) for x in s])
    ok = (ti >= 0) & (si >= 0) & np.isfinite(v)
    m[ti[ok], si[ok]] = v[ok]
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

    res = {"round": "R117", "prereg": "PREREG_R117_MID_FACTORS.md",
           "harness": "r29_candidates 同口径（5 offset、IS 2020-24 / OOS 2025-26）",
           "candidates": []}
    for fac in FACTORS:
        sc = build_scores(dates, symbols, fac)
        r = run_candidate({"name": fac, "desc": f"{fac} 单因子 rank", "score": sc,
                           "exposure": exp_dual}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{r['name']:24s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")

    (OUT / "r117_mid_harness.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
