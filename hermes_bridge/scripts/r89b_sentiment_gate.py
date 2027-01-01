#!/usr/bin/env python3
"""R89b（探索性，非确证）—— 把 regime_history 的 total_amount / avg_turnover 当 exposure 闸门。

R89 预注册的 corr 检验里只有 total_amount 与 avg_turnover 过线（IS/OOS 同号、|corr|≥0.05、BH 拒绝）。
本脚本把它们做成闸门，在 C00 harness 上看 Calmar 是否改善（**探索性，非预注册**）。

用法：../backend/.venv/bin/python scripts/r89b_sentiment_gate.py
产物：out/r89b_sentiment_gate.json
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
    IS_RANGE,
    OOS_RANGE,
    causal_ladder,
    load,
    metrics_from_daily,
    vol_matrix,
    window_mask,
)
from r78_structural import simulate2  # noqa: E402

OUT = HERE / "out"


def main() -> int:
    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    rh = pl.read_parquet(ROOT / "data" / "regime_history" / "part.parquet")
    rh = rh.with_columns(pl.col("date").cast(pl.Utf8)).sort("date")
    m = dict(zip(rh["date"].to_list(),
                 zip(rh["total_amount"].to_list(), rh["avg_turnover"].to_list(),
                     strict=False), strict=False))

    def gate(vals: np.ndarray, hi: float, lo: float) -> np.ndarray:
        """vals 高 → 弱；用因果阶梯（滞后 1 日，见 causal_ladder 的约定）。"""
        med = np.nanmedian(vals)
        lad = np.where(vals >= med, lo, hi)
        out = np.zeros_like(lad)
        out[1:] = lad[:-1]
        return out

    def sel(row):
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            return np.array([], dtype="int64")
        return ok[np.argsort(-row[ok])][:50]

    def winv(t, top):
        v = vol[t][top]
        w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
        med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
        return np.where(np.isfinite(w), w, med)

    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    res = {"round": "R89b", "note": "探索性（非预注册）；C00 score + invvol + 闸门",
           "candidates": []}

    for col, lo in (("total_amount", 0.3), ("avg_turnover", 0.3), ("total_amount", 0.0)):
        vals = np.array([m.get(d, (np.nan, np.nan))[0 if col == "total_amount" else 1]
                         for d in dates], dtype=float)
        exp = gate(vals, 1.0, lo)
        for off in (0,):
            d = simulate2(ret, exp, lambda t: sel(data["score"][t]), winv, off)
            res["candidates"].append({
                "col": col, "weak_exposure": lo,
                "is": metrics_from_daily(d[is_m]), "oos": metrics_from_daily(d[oos_m])})
    # 对照 C00
    exp0 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                      causal_ladder(data["mom60"], 0.00, -0.10))
    d0 = simulate2(ret, exp0, lambda t: sel(data["score"][t]), winv, 0)
    res["C00_baseline"] = {"is": metrics_from_daily(d0[is_m]),
                           "oos": metrics_from_daily(d0[oos_m])}

    (OUT / "r89b_sentiment_gate.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    b = res["C00_baseline"]
    print("C00 baseline  IS", {k: round(v, 3) for k, v in b["is"].items()},
          "OOS", {k: round(v, 3) for k, v in b["oos"].items()})
    for c in res["candidates"]:
        print(f"{c['col']:14s} lo={c['weak_exposure']} IS calmar {c['is']['calmar']:.2f} "
              f"OOS calmar {c['oos']['calmar']:.2f} mdd {c['oos']['mdd']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())