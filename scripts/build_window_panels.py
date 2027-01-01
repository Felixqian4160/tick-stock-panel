#!/usr/bin/env python3
"""物化 20/60/120/250 四套窗口面板。

每套面板都包含"全部因子"(433 个 uf_ 因子), 列名统一为 base 名,
四套字段完全相同 —— 只有回看窗口不同。

数据来源:
  - 窗口因子(296 个): 用 definitions/ 下的 __w{W} 变体定义现算
  - 无窗口因子(137 个): 直接从 data/factor_values 原样复制

用法:
  python scripts/build_window_panels.py 2025            # 单年
  python scripts/build_window_panels.py 2019 2026       # 范围
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJ / "backend"))

TARGETS = (20, 60, 120, 250)
DEF_DIR = PROJ / "data" / "research" / "window_panels_20261215" / "definitions"
OUT_ROOT = PROJ / "data" / "research" / "window_panels_20261215"
META = OUT_ROOT / "generation_meta.json"


def _register_all(base_dir: Path | None = None, variant_dir: Path | None = None) -> int:
    """注册基础因子与窗口变体, 返回注册总数。"""
    from app.factors.registry import all_factors, register_factor
    from app.factors.store import load_all, to_spec

    defs = load_all(PROJ / "data") if base_dir is None else load_all(base_dir)
    if variant_dir is not None:
        for p in sorted(variant_dir.glob("*.json")):
            defs.append(json.loads(p.read_text(encoding="utf-8")))

    for _ in range(20):
        reg = {f.id for f in all_factors()}
        pending = [d for d in defs if d.get("id") not in reg]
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
    return len({f.id for f in all_factors()})


def _load_frame(year: int):
    """factor_values + mid 表(还原 uf_mid_ 名), 提供全部依赖列。"""
    import polars as pl

    frame = pl.read_parquet(PROJ / "data" / "factor_values" / f"{year}.parquet")
    mid_path = PROJ / "data" / "factor_values_mid" / f"{year}.parquet"
    if mid_path.exists():
        mid = pl.read_parquet(mid_path)
        rename = {c: f"uf_{c}" for c in mid.columns if c.startswith("mid_")}
        if rename:
            mid = mid.rename(rename)
        dup = [c for c in mid.columns if c in frame.columns and c not in ("symbol", "date")]
        if dup:
            mid = mid.drop(dup)
        frame = frame.join(mid, on=["symbol", "date"], how="left")
    return frame


def build_year(year: int, window_factors: list[str], no_window: list[str],
               targets: tuple[int, ...] = TARGETS) -> list[dict]:
    import polars as pl
    from app.strategy.scoring import materialize_scoring_columns

    t0 = time.time()
    # 年度边界会截断回看: W=250 需要 250 个交易日, 单年只有 ~242 天,
    # 不加暖机该窗口整年几乎算不出来。取前 2 年拼接后计算, 再截回目标年。
    warm_years = [y for y in (year - 2, year - 1, year)
                  if (PROJ / "data" / "factor_values" / f"{y}.parquet").exists()]
    frame = pl.concat([_load_frame(y) for y in warm_years], how="diagonal_relaxed")
    print(f"  暖机年份 {warm_years}: {frame.height} 行", flush=True)
    results: list[dict] = []

    for w in targets:
        ids = [f"{b}__w{w}" for b in window_factors]
        out = materialize_scoring_columns(frame, ids)
        rename = {f"{b}__w{w}": b for b in window_factors}
        keep = ["symbol", "date"]
        # 非因子的基础列原样带上
        base_cols = [c for c in frame.columns
                     if c not in ("symbol", "date") and not c.startswith("uf_")
                     and not c.startswith("mid_")]
        cols = keep + base_cols + window_factors + no_window
        missing = [c for c in window_factors if c not in out.columns]
        # base 窗口的原列还在 frame 里, rename 前必须先 drop, 否则同名列冲突
        out = out.drop([c for c in window_factors if c in out.columns])
        out = out.rename({k: v for k, v in rename.items() if k in out.columns})
        # 截回目标年份(暖机行只用于算窗口, 不落盘)
        out = out.filter(pl.col("date").cast(pl.Utf8).str.slice(0, 4) == str(year))
        sel = [c for c in cols if c in out.columns]
        out = out.select(sel)

        dst = OUT_ROOT / f"panel_w{w}" / f"{year}.parquet"
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.write_parquet(dst)
        nulls = int(sum(out.null_count().row(0)))
        results.append({
            "year": year, "window": w, "rows": out.height, "cols": out.width,
            "factors": len(window_factors) + len(no_window),
            "missing_variants": len(missing), "nulls": nulls,
            "file": str(dst), "seconds": round(time.time() - t0, 1),
        })
        print(f"  w{w}: {out.height} 行 / {out.width} 列 / 缺变体 {len(missing)} / nulls {nulls} "
              f"/ {round(time.time() - t0, 1)}s", flush=True)
    return results


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    # 用法: build_window_panels.py START [END] [--windows 20,60]
    # --windows 是可选的向后兼容过滤：只物化指定窗口，用于只补某几套面板的场景。
    args = sys.argv[1:]
    targets: tuple[int, ...] = TARGETS
    if "--windows" in args:
        i = args.index("--windows")
        targets = tuple(int(x) for x in args[i + 1].split(","))
        args = args[:i] + args[i + 2:]
    years = range(int(args[0]), int(args[1]) + 1) if len(args) > 1 else [int(args[0])]

    meta = json.loads(META.read_text(encoding="utf-8"))
    window_factors = sorted(meta["rule_generated_factors"]) + sorted(
        {p.stem.rsplit("__w", 1)[0] for p in DEF_DIR.glob("*__w*.json")}
    )
    window_factors = sorted(set(window_factors))
    no_window = sorted(meta["no_window_factors"])
    print(f"目标窗口 {targets}")
    print(f"窗口因子 {len(window_factors)} / 无窗口因子 {len(no_window)} "
          f"/ 合计 {len(window_factors) + len(no_window)}")

    total = _register_all(variant_dir=DEF_DIR)
    print(f"已注册因子(含变体): {total}")

    all_results = []
    for y in years:
        print(f"[{y}] 开始", flush=True)
        all_results.extend(build_year(y, window_factors, no_window, targets))

    out = OUT_ROOT / "build_results.json"
    out.write_text(json.dumps(all_results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
