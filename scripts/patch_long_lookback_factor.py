#!/usr/bin/env python3
"""补算长回看因子 uf_acad_p_m24（shift(525)）并保序写回面板。

背景:
    主面板重建用 1 年暖机（约 242 交易日），而 uf_acad_p_m24 需要 525 日,
    导致该列 100% 全空。全量 3 年暖机会让 76 万行 × 589 因子物化超时,
    因此只对这一个因子单独用 3 年暖机计算, 再按原行序 join 回面板。

用法:
    backend/.venv/bin/python scripts/patch_long_lookback_factor.py [start] [end]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ / "backend"))

from app.factors.registry import all_factors, register_factor  # noqa: E402
from app.factors.store import load_all, to_spec  # noqa: E402
from app.indicators.pipeline import compute_indicators  # noqa: E402
from app.strategy.scoring import materialize_scoring_columns  # noqa: E402

FACTOR = "uf_acad_p_m24"
WARM_YEARS = 3  # 525 交易日 ≈ 2.17 年, 取 3 年


def register_all() -> int:
    defs = load_all(PROJ / "data")
    for _ in range(8):
        reg = {f.id for f in all_factors()}
        pending = [d for d in defs if d["id"] not in reg]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                register_factor(to_spec(d))
                added += 1
            except Exception:  # noqa: BLE001
                pass
        if added == 0:
            break
    return len(all_factors())


def patch_year(year: int) -> dict:
    src = PROJ / "data" / "yearly" / f"{year}.parquet"
    if not src.exists():
        return {"year": year, "skipped": "缺 yearly"}

    frames = []
    for back in range(WARM_YEARS, 0, -1):
        p = PROJ / "data" / "yearly" / f"{year - back}.parquet"
        if p.exists():
            frames.append(pl.read_parquet(p))
    frames.append(pl.read_parquet(src))
    df = pl.concat(frames, how="diagonal_relaxed") if len(frames) > 1 else frames[0]

    frame = compute_indicators(df)
    out = materialize_scoring_columns(frame, [FACTOR])
    if FACTOR not in out.columns:
        return {"year": year, "error": "物化后没有该列"}

    year_dates = pl.read_parquet(src).get_column("date").unique().to_list()
    vals = out.filter(pl.col("date").is_in(year_dates)).select(["symbol", "date", FACTOR])

    fp = PROJ / "data" / "factor_values" / f"{year}.parquet"
    panel = pl.read_parquet(fp)
    orig_cols = list(panel.columns)
    if FACTOR in panel.columns:
        panel = panel.drop(FACTOR)

    # 保序: 记录原行号, join 后按行号排回 (AKQuant 对行序敏感)
    panel = panel.with_row_index("__ridx__")
    panel = panel.join(vals, on=["symbol", "date"], how="left").sort("__ridx__").drop("__ridx__")
    panel = panel.select(orig_cols)
    panel.write_parquet(fp)

    cov = float(panel[FACTOR].is_not_null().mean())
    return {"year": year, "rows": panel.height, "coverage": round(cov, 4),
            "file": str(fp)}


def main() -> int:
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 2019
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    print(f"注册因子…", flush=True)
    n = register_all()
    print(f"注册 {n} 个\n", flush=True)

    results = []
    for year in range(lo, hi + 1):
        t0 = time.time()
        r = patch_year(year)
        r["seconds"] = round(time.time() - t0, 1)
        results.append(r)
        print(f"[{year}] {r}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
