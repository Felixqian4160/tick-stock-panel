#!/usr/bin/env python3
"""生成因子值矩阵的 meta.json — data/research/factor_matrix_lb/meta.json

前端 Page.tsx 消费的结构:
    {"libs": {"2026/lb3": {"year","lb","n_factors","rows","symbols",
                           "date_min","date_max","exists",
                           "factors":[{"id","coverage","mean","std"}]}}}

后端 /api/custom/factor-matrix/factors 还要求 lib["exists"] 为真。

用法:
    python scripts/gen_factor_matrix_meta.py [year ...]
    (不带 year = 扫全部)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
OUT_DIR = PROJ / "data" / "research" / "factor_matrix_lb"
META = OUT_DIR / "meta.json"
CHUNK = 64  # 每批统计的因子列数, 控制内存


def _stats(path: Path) -> tuple[dict, list[dict]]:
    lf = pl.scan_parquet(path)
    cols = [c for c in lf.collect_schema().names() if c not in ("symbol", "date")]
    base = lf.select(
        pl.len().alias("rows"),
        pl.col("symbol").n_unique().alias("symbols"),
        pl.col("date").min().alias("date_min"),
        pl.col("date").max().alias("date_max"),
    ).collect().to_dicts()[0]

    factors: list[dict] = []
    for i in range(0, len(cols), CHUNK):
        part = cols[i:i + CHUNK]
        exprs = []
        for c in part:
            exprs += [
                pl.col(c).is_not_null().mean().alias(f"{c}__cov"),
                pl.col(c).mean().alias(f"{c}__mean"),
                pl.col(c).std().alias(f"{c}__std"),
            ]
        row = lf.select(exprs).collect().to_dicts()[0]
        for c in part:
            cov = row.get(f"{c}__cov") or 0.0
            factors.append({
                "id": c,
                "coverage": round(float(cov), 6),
                "mean": None if row.get(f"{c}__mean") is None else round(float(row[f"{c}__mean"]), 6),
                "std": None if row.get(f"{c}__std") is None else round(float(row[f"{c}__std"]), 6),
            })
    return base, factors


def main(argv: list[str]) -> int:
    years = set(argv) if argv else {p.name for p in OUT_DIR.glob("*") if p.is_dir()}
    libs: dict = {}
    if META.exists():  # 保留未重建年份的条目
        try:
            libs = json.loads(META.read_text(encoding="utf-8")).get("libs", {})
        except Exception:  # noqa: BLE001
            libs = {}

    for year in sorted(years):
        for p in sorted((OUT_DIR / year).glob("lb*.parquet")):
            lb = int(p.stem[2:])
            base, factors = _stats(p)
            key = f"{year}/lb{lb}"
            libs[key] = {
                "year": year,
                "lb": lb,
                "exists": True,
                "n_factors": len(factors),
                "rows": base["rows"],
                "symbols": base["symbols"],
                "date_min": str(base["date_min"]) if base["date_min"] else None,
                "date_max": str(base["date_max"]) if base["date_max"] else None,
                "factors": factors,
            }
            print(f"{key}: {base['rows']} 行 / {len(factors)} 因子 / "
                  f"{base['symbols']} 股票 / {base['date_min']}~{base['date_max']}")

    # 剔除文件已消失的条目
    libs = {k: v for k, v in libs.items()
            if (OUT_DIR / f"{k}.parquet").exists()}
    META.write_text(json.dumps({"libs": libs}, ensure_ascii=False), encoding="utf-8")
    print(f"meta -> {META} ({META.stat().st_size/1024:.0f} KB, {len(libs)} 库)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
