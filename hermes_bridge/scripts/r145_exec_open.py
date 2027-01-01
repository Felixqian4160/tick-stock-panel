#!/usr/bin/env python3
"""R145 —— 执行口径对比：T 日收盘成交（close-to-close）vs T+1 日开盘成交（open-to-open）。

用法：../backend/.venv/bin/python scripts/r145_exec_open.py
产物：out/r145_exec_open.json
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

from r29_candidates import causal_ladder, load, run_candidate, vol_matrix  # noqa: E402

OUT = HERE / "out"
FV = ROOT / "data" / "factor_values"


def build_open_returns(dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    """x'[t] = open[t+1]/open[t] − 1（等价于「t 日收盘出信号、t+1 开盘成交」）。"""
    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", "open"])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    df = pl.concat(frames)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    a = np.full((dates.size, symbols.size), np.nan)
    d = df["date"].to_numpy()
    s = df["symbol"].to_numpy()
    v = df["open"].to_numpy().astype(float)
    ti = np.array([di.get(x, -1) for x in d])
    sj = np.array([si.get(x, -1) for x in s])
    ok = (ti >= 0) & (sj >= 0) & np.isfinite(v)
    a[ti[ok], sj[ok]] = v[ok]
    orr = np.full_like(a, np.nan)
    orr[1:] = a[1:] / a[:-1] - 1.0
    x = np.full_like(orr, np.nan)
    x[:-1] = orr[1:]  # x[t] = orr[t+1] → 持有区间 [t+1, t+hold] 对应 open t+1 → open t+1+hold
    return x


def main() -> int:
    data = load()
    dates, symbols = data["dates"], np.load(OUT / "_cache_symbols.npy")
    x_open = build_open_returns(dates, symbols)
    np.save(OUT / "_cache_ret_open.npy", x_open)

    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    res = {"round": "R145", "prereg": "PREREG_R145_EXEC_TIMING.md", "candidates": []}
    for name, ret in (("C00_close_exec", data["ret"]), ("R145_open_exec", x_open)):
        vol = vol_matrix(ret, 60)
        d2 = dict(data)
        d2["ret"] = ret
        r = run_candidate({"name": name, "desc": "baseline score, exec variant",
                           "score": data["score"], "exposure": exp_dual}, d2, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:16s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:6.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} mdd {r['oos']['mdd']:7.2%}")
    (OUT / "r145_exec_open.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
