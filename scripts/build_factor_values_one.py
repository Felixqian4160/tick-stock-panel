#!/usr/bin/env python3
"""单年全因子值构建 — data/factor_values/{year}.parquet

用法: python3 build_factor_values_one.py 2015
每次只构建一个年份; 产物为 (symbol, date, 全部因子列)。
因子值口径与 TSP 现网完全一致: compute_indicators + materialize_scoring_columns。
"""
import json
import sys
import time
from pathlib import Path

import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
sys.path.insert(0, str(PROJ / "backend"))

from app.indicators.pipeline import compute_indicators
from app.strategy.scoring import materialize_scoring_columns
from app.factors.store import load_all, to_spec
from app.factors.registry import register_factor, all_factors


def main() -> int:
    year = sys.argv[1] if len(sys.argv) > 1 else None
    if not year or not year.isdigit():
        print("用法: python3 build_factor_values_one.py <year>")
        return 2

    # 1. 注册全部 custom 因子 (依赖顺序, 循环补注册)
    defs = load_all(PROJ / "data")
    for _ in range(8):
        registered = {f.id for f in all_factors()}
        pending = [d for d in defs if d["id"] not in registered]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                register_factor(to_spec(d))
                added += 1
            except Exception:
                pass
        print(f"      注册轮: 新增 {added} / 剩余 {len(pending)}", flush=True)
        if added == 0:
            break

    # 2. 读年度数据 (+ 前一年 warmup)
    src = PROJ / "data" / "yearly" / f"{year}.parquet"
    if not src.exists():
        print(f"缺少 {src}", flush=True)
        return 1
    df = pl.read_parquet(src)
    warm = None
    if "--no-warmup" not in sys.argv:
        # 暖机年数按因子最大回看窗口动态确定(生产同源: factor_values_build._warmup_years)
        from app.services.factor_values_build import _warmup_years
        n_warm = _warmup_years()
        warm_frames = []
        for back in range(n_warm, 0, -1):
            p = PROJ / "data" / "yearly" / f"{int(year)-back}.parquet"
            if p.exists():
                warm_frames.append(pl.read_parquet(p))
        if warm_frames:
            warm = pl.concat([*warm_frames, df], how="diagonal_relaxed")
        print(f"暖机: {n_warm} 年, 拼接后 {warm.height if warm is not None else df.height} 行", flush=True)
    if warm is not None:
        df = warm
        print(f"输入: {year} + {n_warm} 年 warmup = {df.height} 行", flush=True)
    else:
        print(f"输入: {year} {df.height} 行 (无 warmup)", flush=True)

    # 3. base 指标
    t0 = time.time()
    frame = compute_indicators(df)
    print(f"  base: {frame.width} 列, {time.time()-t0:.1f}s", flush=True)
    base_cols = set(frame.columns)

    # 4. 全部注册因子名 (含 virtual/custom)
    all_specs = all_factors()
    names = [f.id for f in all_specs]
    non_base = [n for n in names if n not in base_cols]
    print(f"  待物化: {len(non_base)} non-base", flush=True)

    t0 = time.time()
    frame = materialize_scoring_columns(frame, non_base)
    print(f"  materialize: {frame.width} 列, {time.time()-t0:.1f}s", flush=True)

    # 5. 保序 + 裁剪回当年 + 落盘
    out_dir = PROJ / "data" / "factor_values"
    mid_dir = PROJ / "data" / "factor_values_mid"
    out_dir.mkdir(parents=True, exist_ok=True)
    mid_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{year}.parquet"
    t0 = time.time()
    # warmup 时裁剪回当年 (否则输出含上年行)
    if warm is not None:
        year_dates = set(pl.read_parquet(src).to_series(1).unique().to_list())
        frame = frame.filter(pl.col("date").is_in(year_dates))
    frame = frame.sort(["symbol", "date"])

    # 双表: 中间因子单独成表, 列名统一用 mid_ 前缀(去掉 uf_)
    mid_cols = [c for c in frame.columns if c.startswith(("uf_mid_", "mid_"))]
    if mid_cols:
        mid_out = mid_dir / f"{year}.parquet"
        rename = {c: (f"mid_{c[len('uf_mid_'):]}" if c.startswith("uf_mid_") else c)
                  for c in mid_cols}
        frame.select(["symbol", "date", *mid_cols]).rename(rename).write_parquet(mid_out)
        print(f"  中间因子表 {mid_out.name}: {len(mid_cols)} 列 (mid_ 前缀)", flush=True)
    pure = frame.drop(mid_cols) if mid_cols else frame
    pure.write_parquet(out)
    print(f"  已写 {out} ({out.stat().st_size/1e6:.0f}MB), {time.time()-t0:.1f}s", flush=True)

    filled = list(pure.null_count().row(0))
    n_cols = pure.width
    print(f"  RESULT year={year} rows={pure.height} cols={n_cols} "
          f"nulls={sum(filled)} mid_cols={len(mid_cols)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())