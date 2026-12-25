"""R17-2：_cache_ret.npy 是否受 R16 重建影响（旧缓存 vs 现数据重算）。

只读 TSP parquet。产出 out/r17_cache_check.json，并把重算结果写到
out/_cache_ret_r17.npy / _cache_dates_r17.npy。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from regime_core import YEARS  # noqa: E402

OUT = BRIDGE / "out"
FV_DIR = BRIDGE.parent / "data" / "factor_values"


def build_ret():
    frames = []
    for y in YEARS:
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        frames.append(pl.read_parquet(p, columns=["symbol", "date", "close"]))
    df = pl.concat(frames).with_columns(pl.col("date").cast(pl.String)).sort(["date", "symbol"])
    dates = np.array(sorted(df["date"].unique().to_list()))
    symbols = sorted(df["symbol"].unique().to_list())
    di = {d: i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    close = np.full((len(dates), len(symbols)), np.nan)
    for d, s, c in df.select(["date", "symbol", "close"]).iter_rows():
        close[di[d], si[s]] = float(c) if c is not None else np.nan
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    return dates, symbols, close, ret


def main() -> int:
    old_ret = np.load(OUT / "_cache_ret.npy")
    old_dates = np.load(OUT / "_cache_dates.npy", allow_pickle=True)
    try:
        old_syms = np.load(OUT / "_cache_symbols.npy", allow_pickle=True)
    except Exception:  # noqa: BLE001
        old_syms = None

    dates, symbols, _close, ret = build_ret()
    np.save(OUT / "_cache_ret_r17.npy", ret)
    np.save(OUT / "_cache_dates_r17.npy", dates)

    same_dates = list(map(str, old_dates)) == list(map(str, dates))
    same_syms = old_syms is not None and list(map(str, old_syms)) == list(map(str, symbols))

    res = {
        "round": "R17",
        "item": "2 _cache_ret 是否旧缓存",
        "old_cache_mtime": "2026-12-17 08:06 (pre R16 重建 12-20)",
        "old_shape": list(old_ret.shape),
        "new_shape": list(ret.shape),
        "dates_identical": same_dates,
        "symbols_identical": same_syms,
    }
    if not same_dates and same_syms:
        od = list(map(str, old_dates))
        nd = list(map(str, dates))
        common = [d for d in od if d in set(nd)]
        oi = [od.index(d) for d in common]
        ni = [nd.index(d) for d in common]
        a = old_ret[oi]
        b = ret[ni]
        fin = np.isfinite(a) & np.isfinite(b)
        diff = np.abs(a[fin] - b[fin])
        res.update({
            "n_common_dates": len(common),
            "dates_only_in_new": len(nd) - len(common),
            "dates_only_in_old": len(od) - len(common),
            "new_dates": [d for d in nd if d not in set(od)][:10],
            "n_finite_both": int(fin.sum()),
            "n_diff_gt_1e-12": int((diff > 1e-12).sum()),
            "max_abs_diff": float(diff.max()) if diff.size else 0.0,
            "mean_abs_diff": float(diff.mean()) if diff.size else 0.0,
        })
        yrs = np.array([d[:4] for d in common])
        py = {}
        for y in sorted(set(yrs)):
            m = yrs == y
            f = fin[m]
            dd = np.abs(a[m][f] - b[m][f])
            py[y] = {"n": int(f.sum()), "n_diff": int((dd > 1e-12).sum()),
                     "max": float(dd.max()) if dd.size else 0.0}
        res["per_year"] = py
    if same_dates and same_syms:
        a, b = old_ret, ret
        fin = np.isfinite(a) & np.isfinite(b)
        diff = np.abs(a[fin] - b[fin])
        res.update({
            "n_finite_both": int(fin.sum()),
            "n_diff_gt_1e-12": int((diff > 1e-12).sum()),
            "max_abs_diff": float(diff.max()) if diff.size else 0.0,
            "mean_abs_diff": float(diff.mean()) if diff.size else 0.0,
        })
        # per-year diff
        yrs = np.array([d[:4] for d in dates])
        py = {}
        for y in sorted(set(yrs)):
            m = yrs == y
            f = fin[m]
            dd = np.abs(a[m][f] - b[m][f])
            py[y] = {"n": int(f.sum()), "n_diff": int((dd > 1e-12).sum()),
                     "max": float(dd.max()) if dd.size else 0.0}
        res["per_year"] = py
    else:
        res["note"] = "dates/symbols 轴不同，需逐轴对齐后再比"

    (OUT / "r17_cache_check.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
