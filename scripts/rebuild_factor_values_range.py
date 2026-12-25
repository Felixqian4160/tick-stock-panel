#!/usr/bin/env python3
"""按双表逻辑批量重建 factor_values（纯因子 + mid_ 中间因子）

与 build_factor_values_one.py 的区别:
    1. 因子注册只做一次（避免每年重复注册）;
    2. 逐年处理, 每年结束 del + gc, 控制内存;
    3. 中间因子列名统一 mid_ 前缀并写入 data/factor_values_mid/。

用法:
    backend/.venv/bin/python scripts/rebuild_factor_values_range.py 2019 2025
"""
from __future__ import annotations

import gc
import json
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

MID_PREFIXES = ("uf_mid_", "mid_")


def register_all() -> int:
    defs = load_all(PROJ / "data")
    for i in range(8):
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
        print(f"  注册轮 {i+1}: 新增 {added} / 剩余 {len(pending)}", flush=True)
        if added == 0:
            break
    return len(all_factors())


def build(year: int) -> dict:
    src = PROJ / "data" / "yearly" / f"{year}.parquet"
    df = pl.read_parquet(src)
    warm_src = PROJ / "data" / "yearly" / f"{year - 1}.parquet"
    if warm_src.exists():
        df = pl.concat([pl.read_parquet(warm_src), df], how="diagonal_relaxed")

    frame = compute_indicators(df)
    base = set(frame.columns)
    non_base = [f.id for f in all_factors() if f.id not in base]
    frame = materialize_scoring_columns(frame, non_base)

    year_dates = set(pl.read_parquet(src).to_series(1).unique().to_list())
    frame = frame.filter(pl.col("date").is_in(year_dates)).sort(["symbol", "date"])

    mid_cols = [c for c in frame.columns if c.startswith(MID_PREFIXES)]
    rename = {c: (f"mid_{c[len('uf_mid_'):]}" if c.startswith("uf_mid_") else c)
              for c in mid_cols}
    mid_dir = PROJ / "data" / "factor_values_mid"
    mid_dir.mkdir(parents=True, exist_ok=True)
    if mid_cols:
        frame.select(["symbol", "date", *mid_cols]).rename(rename).write_parquet(
            mid_dir / f"{year}.parquet")
    pure = frame.drop(mid_cols) if mid_cols else frame
    out = PROJ / "data" / "factor_values" / f"{year}.parquet"
    pure.write_parquet(out)

    stats = {
        "year": year,
        "rows": pure.height,
        "cols": pure.width,
        "mid_cols": len(mid_cols),
        "nulls": int(sum(pure.null_count().row(0))),
    }
    del df, frame, pure
    gc.collect()
    return stats


def main() -> int:
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 2019
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 2025
    out_dir = PROJ / "data" / "research" / "factor_rebuild_batch_20261214"
    out_dir.mkdir(parents=True, exist_ok=True)

    t_all = time.time()
    print(f"注册因子…", flush=True)
    n = register_all()
    print(f"注册完成: {n} 个\n", flush=True)

    results = []
    for year in range(lo, hi + 1):
        t0 = time.time()
        print(f"[{year}] 开始", flush=True)
        try:
            s = build(year)
            s["seconds"] = round(time.time() - t0, 1)
            print(f"[{year}] 完成 {s['rows']} 行 / {s['cols']} 列 / "
                  f"mid {s['mid_cols']} / nulls {s['nulls']} / {s['seconds']}s", flush=True)
        except Exception as exc:  # noqa: BLE001
            s = {"year": year, "error": f"{type(exc).__name__}: {exc}",
                 "seconds": round(time.time() - t0, 1)}
            print(f"[{year}] 失败 {s['error']}", flush=True)
        results.append(s)
        (out_dir / "result.json").write_text(
            json.dumps({"registered": n, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8")

    ok = [r for r in results if "error" not in r]
    print(f"\n完成 {len(ok)}/{len(results)} 年, 总耗时 {round(time.time()-t_all,1)}s", flush=True)
    for r in ok:
        print(f"  {r['year']}: {r['cols']} 列 (mid {r['mid_cols']}), {r['rows']} 行", flush=True)
    return 0 if len(ok) == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
