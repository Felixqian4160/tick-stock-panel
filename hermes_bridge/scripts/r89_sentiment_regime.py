#!/usr/bin/env python3
"""R89 —— regime_history 涨停板情绪指标 对 未来市场收益 的预测力（PREREG_R89_SENTIMENT_REGIME.md）。

用法：../backend/.venv/bin/python scripts/r89_sentiment_regime.py
产物：out/r89_sentiment_regime.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
OUT = HERE / "out"
RH = ROOT / "data" / "regime_history" / "part.parquet"
FV = ROOT / "data" / "factor_values"

SKIP = {"date", "state", "phase"}  # 非数值列


def _corr_p(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 30:
        return float("nan"), float("nan")
    r = np.corrcoef(x[ok], y[ok])[0, 1]
    n = ok.sum()
    t = r * math.sqrt((n - 2) / max(1e-12, 1 - r * r))
    p = math.erfc(abs(t) / math.sqrt(2.0))
    return float(r), float(p)


def main() -> int:
    rh = pl.read_parquet(RH).with_columns(pl.col("date").cast(pl.Utf8)).sort("date")
    mk = (pl.concat([pl.read_parquet(FV / f"{y}.parquet", columns=["date", "mkt_ret_1d"])
                     .with_columns(pl.col("date").cast(pl.Utf8)) for y in range(2021, 2027)])
          .group_by("date").agg(pl.col("mkt_ret_1d").first()))
    j = rh.join(mk, on="date", how="inner").sort("date")
    r = j["mkt_ret_1d"].to_numpy()
    f5 = np.full(len(r), np.nan)
    f20 = np.full(len(r), np.nan)
    for i in range(len(r) - 20):
        f5[i] = np.prod(1 + np.nan_to_num(r[i + 1:i + 6])) - 1
        f20[i] = np.prod(1 + np.nan_to_num(r[i + 1:i + 21])) - 1

    dates = j["date"].to_list()
    is_m = np.array([d <= "2024-12-31" for d in dates])
    oos_m = ~is_m
    cols = [c for c in j.columns if c not in SKIP and j.schema[c] in
            (pl.Float64, pl.Int64, pl.Int32, pl.Float32)]

    rows = []
    for c in cols:
        v = j[c].cast(pl.Float64).to_numpy()
        r_is, p_is = _corr_p(v[is_m], f20[is_m])
        r_oos, _ = _corr_p(v[oos_m], f20[oos_m])
        r5_is, _ = _corr_p(v[is_m], f5[is_m])
        r5_oos, _ = _corr_p(v[oos_m], f5[oos_m])
        rows.append({"col": c, "corr20_is": round(r_is, 4), "corr20_oos": round(r_oos, 4),
                     "p_is": p_is, "corr5_is": round(r5_is, 4), "corr5_oos": round(r5_oos, 4)})

    # BH-FDR over IS p-values
    pv = [x["p_is"] for x in rows]
    order = sorted(range(len(pv)), key=lambda i: pv[i])
    n = len(pv)
    kmax = -1
    for rank, idx in enumerate(order):
        if pv[idx] <= 0.10 * (rank + 1) / n:
            kmax = rank
    rej = {order[k]["col"] if isinstance(order[k], dict) else rows[order[k]]["col"]
           for k in range(kmax + 1)}

    out = {"round": "R89", "prereg": "PREREG_R89_SENTIMENT_REGIME.md",
           "n_dates": len(dates), "n_is": int(is_m.sum()), "n_oos": int(oos_m.sum()),
           "bh_rejected": sorted(rej), "rows": rows}
    (OUT / "r89_sentiment_regime.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in sorted(rows, key=lambda z: -abs(z["corr20_is"]))[:10]:
        print(f"{x['col']:22s} corr20 IS {x['corr20_is']:+.3f} OOS {x['corr20_oos']:+.3f} "
              f"| corr5 IS {x['corr5_is']:+.3f} OOS {x['corr5_oos']:+.3f} p {x['p_is']:.4f}")
    print("BH rejected:", sorted(rej))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())