#!/usr/bin/env python3
"""R99 —— 回填两列全空因子（GAP-T7）：uf_idio20 / uf_gith_resmom_6m。

现象：`data/factor_values/{2010..2026}.parquet` 里这两列**全为 null**（2019–2026 实测 non-null 0.0）。
根因：两列的自定义因子公式是「多语句 + 嵌套窗口」的 python 表达式（`over("date")` 套 `over("symbol")`），
TSP 因子引擎对其静默返回全 null（定义文件 description 里自己写着 2026-12-13 曾尝试改分步物化，仍未生效）。
修法：按**定义文件里的公式原样**在项目层用 polars 计算（与公式逐字对应），回填这两列；
跨年暖机：用 y-1 + y 两年一起算，只写回 y 的行。
写前备份 `.backups/r99_null_factors/`；其余 550 列逐位不变校验。
用法：../backend/.venv/bin/python scripts/r99_fill_null_factors.py [--dry-run]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
BAK = PROJECT / ".backups" / "r99_null_factors"
COLS = ["uf_idio20", "uf_gith_resmom_6m"]


def compute(frames: list[pl.DataFrame]) -> pl.DataFrame:
    """frames: [y-1, y]（按 symbol,date 排序）；返回 (symbol,date,两列)。"""
    d = pl.concat(frames).sort(["symbol", "date"])
    # uf_idio20: r = close/close.shift(1)-1; rm = r.mean().over(date); idio = (r-rm).rolling_std(20).over(symbol)
    d = d.with_columns((pl.col("close") / pl.col("close").shift(1).over("symbol") - 1).alias("__r"))
    d = d.with_columns(pl.col("__r").mean().over("date").alias("__rm"))
    d = d.with_columns(pl.col("__r").sub(pl.col("__rm")).rolling_std(20, min_samples=20)
                       .over("symbol").alias("uf_idio20"))
    # uf_gith_resmom_6m: mom = close.shift(21)/close.shift(126)-1; mom - mom.mean().over(date)
    d = d.with_columns((pl.col("close").shift(21).over("symbol")
                        / pl.col("close").shift(126).over("symbol") - 1.0).alias("__mom"))
    d = d.with_columns((pl.col("__mom") - pl.col("__mom").mean().over("date")).alias("uf_gith_resmom_6m"))
    return d.select(["symbol", "date", *COLS])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    BAK.mkdir(parents=True, exist_ok=True)
    for y in range(2010, 2027):
        f = FV / f"{y}.parquet"
        df = pl.read_parquet(f)
        missing = [c for c in COLS if c not in df.columns]
        if missing:
            raise SystemExit(f"{y}: 缺列 {missing}")
        # 暖机：y-1 + y
        prev = pl.read_parquet(FV / f"{y-1}.parquet", columns=["symbol", "date", "close"]) if y > 2010 else None
        cur = df.select(["symbol", "date", "close"])
        frames = [x for x in (prev, cur) if x is not None]
        calc = compute(frames).filter(pl.col("date").is_in(df["date"].unique()))
        before = df.select([c for c in df.columns if c not in COLS]).hash_rows().sum()
        j = df.drop(COLS).join(calc, on=["symbol", "date"], how="left", maintain_order="left")
        if j.height != df.height:
            raise SystemExit(f"{y}: join 后行数变了 {j.height} vs {df.height}")
        if j.select([c for c in j.columns if c not in COLS]).hash_rows().sum() != before:
            raise SystemExit(f"{y}: 其它列 hash 变了")
        filled = {c: int(j[c].is_not_null().sum()) for c in COLS}
        if a.dry_run:
            print(f"[dry] {y}: rows={j.height} 非空={filled}")
            continue
        bk = BAK / f"{y}.parquet"
        if not bk.exists():
            shutil.copy2(f, bk)
        j.write_parquet(f)
        print(f"{y}: rows={j.height} 非空={filled}")
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())