#!/usr/bin/env python3
"""R20 / O-6：修完 NaN 盲统计 bug 后，重算「221/248 列一致」的真实分解。

比较对象与 R17 的 validate_2019 相同：
  out = out/ref_panel_rebuilt_w20/2019.parquet（重建口径）
  ref = data/research/window_variants_20261212/panel_w20/2019.parquet（旧 panel，只 2019-12）
输出 out/r20_nanfix.json。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out" / "r20_nanfix.json"
REF_PANEL = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"


def main() -> None:
    out_p = HERE / "out" / "ref_panel_rebuilt_w20" / "2019.parquet"
    o = pl.read_parquet(out_p)
    r = pl.read_parquet(REF_PANEL / "2019.parquet")
    j = o.join(r, on=["symbol", "date"], how="inner", suffix="_ref")
    ids = [c for c in o.columns if c not in ("symbol", "date")]

    n_eq = n_diff = n_nocmp = 0
    diffs = {}
    worst = 0.0
    worst_col = ""
    for c in ids:
        if f"{c}_ref" not in j.columns:
            continue
        a = j[c].to_numpy().astype(float)
        b = j[f"{c}_ref"].to_numpy().astype(float)
        both = np.isfinite(a) & np.isfinite(b)
        if not both.any():
            n_nocmp += 1
            continue
        d = float(np.abs(a[both] - b[both]).max())
        if d <= 1e-6:
            n_eq += 1
        else:
            n_diff += 1
            if d > worst:
                worst, worst_col = d, c
        diffs[c] = d

    out = {
        "round": "R20",
        "item": "O-6 修复 NaN 盲统计（r17_d_panel.py:107 (a==a) → (b==b)）",
        "comparison": {"out": str(out_p.relative_to(HERE)), "ref": str((REF_PANEL / '2019.parquet').relative_to(PROJECT))},
        "rows_out": o.height, "rows_ref": r.height, "inner_join": j.height,
        "n_cols": len(ids),
        "n_equal_1e-6": n_eq,
        "n_differ": n_diff,
        "n_nocompare": n_nocmp,
        "worst_diff": worst, "worst_col": worst_col,
        "note": "旧表述「221/248 列逐值一致」= nanmax 盲统计（全空列被当成 0 差）；真实："
                f"{n_eq} 一致 / {n_diff} 有差 / {n_nocmp} 无可比非空。",
        "biggest_diffs": sorted(diffs.items(), key=lambda kv: -kv[1])[:8],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("inner_join", "n_equal_1e-6", "n_differ", "n_nocompare", "worst_diff", "worst_col")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
