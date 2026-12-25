#!/usr/bin/env python3
"""预生成因子值矩阵 meta — data/research/factor_matrix_lb/meta.json

对每年 × 每回看库(lb3/6/9/12)扫描 parquet, 产出:
  - 因子清单 + 非空率 + mean/std(min/max 分位截断防异常)
  - 日期范围 / symbol 数 / 行数
供 WebUI「因子值矩阵」秒开渲染, 避免每次请求全量扫描。
用法: python3 scripts/build_factor_matrix_meta.py [--years 2015-2026]
"""
import argparse
import json
import time
from pathlib import Path

import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
LB_DIR = PROJ / "data/research/factor_matrix_lb"
META = LB_DIR / "meta.json"


def scan_lib(year: str, lb: int) -> dict:
    p = LB_DIR / year / f"lb{lb}.parquet"
    if not p.exists():
        return {"exists": False}
    t0 = time.time()
    lf = pl.scan_parquet(p)
    # 一次 lazy 聚合全部因子统计 (470 列, 扫列不载全量)
    agg = lf.select(
        pl.col("date").min().alias("date_min"),
        pl.col("date").max().alias("date_max"),
        pl.col("symbol").n_unique().alias("symbols"),
        pl.len().alias("rows"),
        *[
            pl.col(c).mean().alias(f"_mean_{c}")
            for c in lf.collect_schema().names()
            if c not in ("symbol", "date")
        ],
        *[
            pl.col(c).std().alias(f"_std_{c}")
            for c in lf.collect_schema().names()
            if c not in ("symbol", "date")
        ],
        *[
            pl.col(c).is_not_null().mean().alias(f"_cov_{c}")
            for c in lf.collect_schema().names()
            if c not in ("symbol", "date")
        ],
    ).collect()
    row = agg.to_dicts()[0]
    date_min, date_max, symbols, rows = (row["date_min"], row["date_max"],
                                         int(row["symbols"]), int(row["rows"]))
    factors = []
    for c in lf.collect_schema().names():
        if c in ("symbol", "date"):
            continue
        m = row.get(f"_mean_{c}")
        sd = row.get(f"_std_{c}")
        cov = row.get(f"_cov_{c}")
        m = float(m) if m is not None and m == m else 0.0
        sd = float(sd) if sd is not None and sd == sd else 0.0
        factors.append({
            "id": c,
            "coverage": round(float(cov), 4) if cov is not None else 0.0,
            "mean": round(m, 6),
            "std": round(sd, 6),
        })
    return {
        "exists": True,
        "year": year,
        "lb": lb,
        "rows": rows,
        "symbols": symbols,
        "date_min": str(date_min) if date_min else None,
        "date_max": str(date_max) if date_max else None,
        "n_factors": len(factors),
        "factors": factors,
        "scan_s": round(time.time() - t0, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="2015-2026")
    args = ap.parse_args()
    y0, y1 = (int(x) for x in args.years.split("-"))
    t0 = time.time()
    out: dict = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "libs": {}}
    ns = 0
    for y in range(y0, y1 + 1):
        for lb in (3, 6, 9, 12):
            meta = scan_lib(str(y), lb)
            key = f"{y}/lb{lb}"
            out["libs"][key] = meta
            ns += 1
            print(f"{key}: {meta.get('n_factors', 0)} 因子 / {meta.get('rows', 0)} 行 "
                  f"/ {meta.get('date_min', '-')}~{meta.get('date_max', '-')} "
                  f"/ scan {meta.get('scan_s', 0)}s", flush=True)
    META.write_text(json.dumps(out, ensure_ascii=False))
    print(f"\n共 {ns} 库, 耗时 {time.time()-t0:.1f}s -> {META} ({META.stat().st_size/1e6:.1f}MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())