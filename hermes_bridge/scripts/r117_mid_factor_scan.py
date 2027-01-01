#!/usr/bin/env python3
"""R117 —— factor_values_mid 的 99 个 mid_* 因子三窗口 IC 扫描（PREREG_R117_MID_FACTORS.md）。

口径同 R80/R91/R92/R105：fwd20、逐日横截面 Spearman IC（>=30 只）、三窗口。
用法：../backend/.venv/bin/python scripts/r117_mid_factor_scan.py
产物：out/r117_mid_factor_scan.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
MID = PROJECT / "data" / "factor_values_mid"
OUT = HERE / "out"

FWD = 20
MIN_STOCKS = 30
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}


def main() -> int:
    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", "close"])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    panel = pl.concat(frames).sort(["symbol", "date"])

    mf = []
    for y in range(2019, 2027):
        f = MID / f"{y}.parquet"
        if f.is_file():
            d = pl.read_parquet(f).with_columns(pl.col("date").cast(pl.Utf8))
            mf.append(d)
    mid = pl.concat(mf, how="diagonal_relaxed").sort(["symbol", "date"])
    mid_cols = [c for c in mid.columns if c.startswith("mid_")]

    df = panel.join(mid, on=["symbol", "date"], how="left").sort(["symbol", "date"])
    df = df.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))

    res = {"round": "R117", "prereg": "PREREG_R117_MID_FACTORS.md", "fwd": FWD,
           "min_stocks": MIN_STOCKS, "n_rows": df.height, "n_mid_cols": len(mid_cols),
           "factors": {}}
    win_rows: dict[str, dict[str, list[float]]] = {w: {} for w in WINDOWS}

    for f in mid_cols:
        per = {}
        for wname, (a, b) in WINDOWS.items():
            sub = df.filter((pl.col("date") >= a) & (pl.col("date") <= b))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per[wname] = {"n_dates": 0}
                continue
            g = sub.group_by("date").agg([pl.len().alias("n"),
                                         pl.corr("fwd", f, method="spearman").alias("ic")]).filter(
                pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per[wname] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
            }
            win_rows[wname][f] = ic.tolist()
        res["factors"][f] = per

    # 门槛：三段 IC 同号为正 且 holdout |IC| >= 0.02
    passed = []
    for f, per in res["factors"].items():
        ic = [per[w].get("ic_mean") for w in WINDOWS]
        if any(v is None for v in ic):
            continue
        same_pos = all(v > 0 for v in ic)
        hold = abs(ic[2])
        n_dates_min = min(per[w].get("n_dates", 0) for w in WINDOWS)
        if same_pos and hold >= 0.02 and n_dates_min >= 30:
            passed.append({"factor": f, "ic_train": ic[0], "ic_oos": ic[1], "ic_holdout": ic[2],
                           "ic_ir_holdout": per["holdout_2026"].get("ic_ir")})
    passed.sort(key=lambda x: -abs(x["ic_holdout"]))

    # BH-FDR（q=0.10）对 holdout 的 t 统计（t = ic_ir）近似 p（双侧正态）
    import math
    pv = {}
    for f, per in res["factors"].items():
        t = per["holdout_2026"].get("ic_ir")
        if t is None:
            continue
        pv[f] = math.erfc(abs(t) / math.sqrt(2))
    n = len(pv)
    sig = []
    if n:
        order = sorted(pv.items(), key=lambda kv: kv[1])
        for i, (f, p) in enumerate(order, start=1):
            if p <= 0.10 * i / n:
                sig.append({"factor": f, "p": p, "rank": i})
        res["bh"] = {"n": n, "q": 0.10, "n_reject": len(sig), "rejects": sig}

    res["passed_threshold"] = passed
    res["n_passed"] = len(passed)
    OUT.joinpath("r117_mid_factor_scan.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({"n_mid_cols": len(mid_cols), "n_passed": len(passed),
                      "bh_reject": res.get("bh", {}).get("n_reject"),
                      "top": passed[:5]}, ensure_ascii=False)[:600])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
