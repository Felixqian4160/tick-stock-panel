#!/usr/bin/env python3
"""R88 —— 主线龙头信号（mainline_history leader_symbol）实测。PREREG_R88_MAINLINE_LEADER.md。

数据：data/mainline_history/part.parquet（rank==1 的 concept 主线 leader_symbol）
     + data/factor_values close（复权）算 fwd20 与全池同日均值
用法：../backend/.venv/bin/python scripts/r88_mainline_leader.py
产物：out/r88_mainline_leader.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
OUT = HERE / "out"
ML = ROOT / "data" / "mainline_history" / "part.parquet"
FV = ROOT / "data" / "factor_values"
FWD = 20
IS = ("2021-01-04", "2024-12-31")
OOS = ("2025-01-01", "2026-12-30")


def main() -> int:
    ml = pl.read_parquet(ML).filter(pl.col("kind") == "concept").filter(pl.col("rank") == 1)
    ml = ml.with_columns(pl.col("date").cast(pl.Utf8)).sort("date")

    # 【修正】必须用全市场 kline_daily，不能用 factor_values（只有 813 池 ~894 只，
    # 733 个主线龙头里只有 114 只在池内 → 样本会被砍到 64 个日期）
    import polars as pl_  # noqa: F401
    parts = sorted((ROOT / "data" / "kline_daily").glob("*/part.parquet"))
    parts = [p for p in parts if p.parent.name >= "date=2021-01-01"]
    fv = (pl.scan_parquet(parts, extra_columns="ignore")
          .select(["symbol", "date", "close"])
          .with_columns(pl.col("date").cast(pl.Utf8))
          .collect()
          .sort(["symbol", "date"]))
    fv = fv.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))

    mkt = fv.group_by("date").agg(pl.col("fwd").mean().alias("mkt_fwd"))
    j = ml.select(["date", "leader_symbol", "score", "limit_up_count", "boards_sum"]).join(
        fv.select(["date", "symbol", "fwd"]).rename({"symbol": "leader_symbol"}),
        on=["date", "leader_symbol"], how="left").join(mkt, on="date", how="left")
    j = j.with_columns((pl.col("fwd") - pl.col("mkt_fwd")).alias("excess")).filter(
        pl.col("fwd").is_not_null() & pl.col("mkt_fwd").is_not_null())

    out = {"round": "R88", "prereg": "PREREG_R88_MAINLINE_LEADER.md", "fwd": FWD,
           "n_dates": j.height, "windows": {}}
    for w, (a, b) in (("is_2021_2024", IS), ("oos_2025_2026", OOS)):
        s = j.filter((pl.col("date") >= a) & (pl.col("date") <= b))
        e = s["excess"].to_numpy()
        out["windows"][w] = {
            "n": int(e.size),
            "leader_fwd_mean": float(s["fwd"].mean()),
            "mkt_fwd_mean": float(s["mkt_fwd"].mean()),
            "excess_mean": float(e.mean()) if e.size else None,
            "excess_median": float(np.median(e)) if e.size else None,
            "t": float(e.mean() / (e.std(ddof=1) / np.sqrt(e.size))) if e.size > 1 and e.std(ddof=1) > 0 else None,
            "win_rate": float((e > 0).mean()) if e.size else None,
        }
    # score 分桶（按 IS 的 score 中位二分）
    med = float(j.filter((pl.col("date") >= IS[0]) & (pl.col("date") <= IS[1]))["score"].median())
    out["score_median_is"] = med
    for w, (a, b) in (("is_2021_2024", IS), ("oos_2025_2026", OOS)):
        s = j.filter((pl.col("date") >= a) & (pl.col("date") <= b))
        hi = s.filter(pl.col("score") >= med)["excess"].to_numpy()
        lo = s.filter(pl.col("score") < med)["excess"].to_numpy()
        out["windows"][w]["excess_hi_score"] = float(hi.mean()) if hi.size else None
        out["windows"][w]["excess_lo_score"] = float(lo.mean()) if lo.size else None

    (OUT / "r88_mainline_leader.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for w, v in out["windows"].items():
        print(w, json.dumps({k: (round(x, 4) if isinstance(x, float) else x) for k, x in v.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())