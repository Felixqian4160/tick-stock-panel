#!/usr/bin/env python3
"""w60 窗口面板 → 逐日截面 IC 矩阵（全部 433 因子，不做任何筛选）。

与旧版 dyn_ic_phase1 的差异:
  - 输入换成 4 套窗口面板中的 panel_w60（2019-2026），不再读 data/factor_values
  - 因子集 = 面板内全部 433 个 uf_ 列（用户要求: 因子投票本身就是筛选, 不预先筛因子）
  - 按年分块计算（每年带前一年暖机算 fwd20），避免 155 万行 × 433 因子一次性物化爆内存

输出: data/research/window_panels_20261215/ic_matrix_w60_433.parquet  (date × factor)
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
PANEL = PROJ / "data" / "research" / "window_panels_20261215" / "panel_w60"
OUT = PROJ / "data" / "research" / "window_panels_20261215" / "ic_matrix_w60_433.parquet"
FWD = 20


def log(m: str) -> None:
    print(m, flush=True)


def ic_for_year(year: int, factors: list[str]) -> pl.DataFrame:
    """读 year-1..year 两段, 算 fwd20, 只对 year 的行出 IC。"""
    years = [y for y in (year - 1, year) if (PANEL / f"{y}.parquet").exists()]
    cols = ["symbol", "date", "close", *factors]
    frames = []
    for y in years:
        avail = pl.scan_parquet(PANEL / f"{y}.parquet").collect_schema().names()
        sel = [c for c in cols if c in avail]
        frames.append(pl.read_parquet(PANEL / f"{y}.parquet", columns=sel))
    df = pl.concat(frames, how="diagonal_relaxed").sort(["symbol", "date"])
    df = df.with_columns(
        (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("_fwd")
    )
    # 只保留目标年、且 fwd 非空
    df = df.filter(
        (pl.col("date").cast(pl.Utf8).str.slice(0, 4) == str(year)) & pl.col("_fwd").is_not_null()
    )
    if df.height == 0:
        return pl.DataFrame()

    # 截面 rank → 逐日 pearson IC
    expr = [pl.col(c).rank().over("date").alias(c) for c in factors]
    expr.append(pl.col("_fwd").rank().over("date").alias("_fr"))
    ranked = df.with_columns(expr)
    ic = ranked.group_by("date").agg(
        [pl.corr(pl.col(c), pl.col("_fr")).alias(c) for c in factors]
    ).sort("date")
    return ic


def main() -> int:
    args = [int(x) for x in sys.argv[1:]]
    if len(args) == 2 and args[1] > args[0]:
        years = list(range(args[0], args[1] + 1))      # 起止范围
    else:
        years = args or list(range(2019, 2027))        # 显式年份列表
    sample = pl.scan_parquet(PANEL / f"{years[-1]}.parquet").collect_schema().names()
    factors = [c for c in sample if c.startswith("uf_")]
    log(f"w60 面板因子数: {len(factors)}  年份: {years}")

    out_frames = []
    for y in years:
        ic = ic_for_year(y, factors)
        if ic.height == 0:
            log(f"  [{y}] 空, 跳过")
            continue
        out_frames.append(ic)
        log(f"  [{y}] IC 行数 {ic.height}")

    allic = pl.concat(out_frames, how="diagonal_relaxed").sort("date")
    allic.write_parquet(OUT)
    valid = allic.select([pl.col(c).is_not_null().sum().alias(c) for c in factors]).row(0)
    log(f"\nIC 矩阵: {allic.height} 行 × {len(allic.columns)} 列 -> {OUT}")
    log(f"每因子有效 IC 数 中位={sorted(valid)[len(valid)//2]} 最少={min(valid)} 最多={max(valid)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
