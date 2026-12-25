#!/usr/bin/env python3
"""Stage 1 — 任意窗口面板 W → 逐日截面 IC 矩阵。

输入: data/research/window_panels_20261215/panel_w{W}/{year}.parquet
输出: data/research/window_panels_20261215/ic_matrix_w{W}_433.parquet  (date × factor)

因果约定（不可修改）:
    IC_d = corr(rank(因子_d), rank(close_{d+20}/close_d - 1))
    第 d 行 IC 需要 close_{d+20}，因此到 d+20 才可知。
    Stage 2 消费时必须回退 LAG = FWD+1 = 21 行，否则前视 20 个交易日。

用法:
    python -m dynic.stage1_ic --w 60 [--years 2019 2026] [--force]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[2]
RES = PROJ / "data" / "research" / "window_panels_20261215"
FWD = 20
DEFAULT_YEARS = (2019, 2026)


def panel_dir(w: int) -> Path:
    return RES / f"panel_w{w}"


def ic_path(w: int) -> Path:
    return RES / f"ic_matrix_w{w}_433.parquet"


def log(m: str) -> None:
    print(m, flush=True)


def ic_for_year(w: int, year: int, factors: list[str]) -> pl.DataFrame:
    """读 year-1..year 两段算 fwd20（用上年暖机），只对 year 的行出 IC。"""
    base = panel_dir(w)
    frames = []
    for y in (year - 1, year):
        p = base / f"{y}.parquet"
        if not p.exists():
            continue
        avail = pl.scan_parquet(p).collect_schema().names()
        sel = [c for c in ["symbol", "date", "close", *factors] if c in avail]
        frames.append(pl.read_parquet(p, columns=sel))
    if not frames:
        return pl.DataFrame()
    df = pl.concat(frames, how="diagonal_relaxed").sort(["symbol", "date"])
    df = df.with_columns(
        (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("_fwd"))
    df = df.filter(
        (pl.col("date").cast(pl.Utf8).str.slice(0, 4) == str(year))
        & pl.col("_fwd").is_not_null())
    if df.height == 0:
        return pl.DataFrame()
    expr = [pl.col(c).rank().over("date").alias(c) for c in factors]
    expr.append(pl.col("_fwd").rank().over("date").alias("_fr"))
    ranked = df.with_columns(expr)
    return ranked.group_by("date").agg(
        [pl.corr(pl.col(c), pl.col("_fr")).alias(c) for c in factors]).sort("date")


def run(w: int, years: range, force: bool = False) -> int:
    out = ic_path(w)
    base = panel_dir(w)
    if not base.exists():
        log(f"[stage1] 缺少面板目录: {base}")
        return 2
    if out.exists() and not force:
        log(f"[stage1] 已存在, 跳过: {out.name}  (--force 可重算)")
        return 0

    sample = pl.scan_parquet(base / f"{years[-1]}.parquet").collect_schema().names()
    factors = [c for c in sample if c.startswith("uf_")]
    log(f"[stage1] W={w} 因子数 {len(factors)}  年份 {years[0]}~{years[-1]}")

    frames = []
    for y in years:
        ic = ic_for_year(w, y, factors)
        if ic.height == 0:
            log(f"  [{y}] 空, 跳过")
            continue
        frames.append(ic)
        log(f"  [{y}] IC 行 {ic.height}")
    if not frames:
        log("[stage1] 没有任何 IC 行")
        return 3

    allic = pl.concat(frames, how="diagonal_relaxed").sort("date")
    out.parent.mkdir(parents=True, exist_ok=True)
    allic.write_parquet(out)
    valid = allic.select([pl.col(c).is_not_null().sum().alias(c) for c in factors]).row(0)
    log(f"[stage1] IC 矩阵 {allic.height} 行 × {len(allic.columns)} 列 -> {out.name}")
    log(f"[stage1] 每因子有效 IC 中位={sorted(valid)[len(valid) // 2]} 最少={min(valid)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage1: 任意 W 的 IC 矩阵")
    ap.add_argument("--w", type=int, required=True, choices=[20, 60, 120, 250])
    ap.add_argument("--years", type=int, nargs=2, default=list(DEFAULT_YEARS),
                    metavar=("START", "END"))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    return run(a.w, range(a.years[0], a.years[1] + 1), a.force)


if __name__ == "__main__":
    sys.exit(main())
