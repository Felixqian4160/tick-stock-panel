#!/usr/bin/env python3
"""新 4 套窗口面板 vs 旧研究面板数值对拍。

旧研究 data/research/window_variants_20261212/panel_w{W} 只有 248 个因子,
其中 215 个在当前主表里。这 215 个因子在两边应当逐值一致 ——
这是"能复现历史策略"的硬证据。

用法: python scripts/verify_window_panel_parity.py 2022 2025
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
NEW_ROOT = PROJ / "data" / "research" / "window_panels_20261215"
OLD_ROOT = PROJ / "data" / "research" / "window_variants_20261212"
TARGETS = (20, 60, 120, 250)


def main() -> int:
    import polars as pl

    years = range(int(sys.argv[1]), int(sys.argv[2]) + 1) if len(sys.argv) > 2 else [2025]
    summary: list[dict] = []

    for year in years:
        for w in TARGETS:
            new_p = NEW_ROOT / f"panel_w{w}" / f"{year}.parquet"
            old_p = OLD_ROOT / f"panel_w{w}" / f"{year}.parquet"
            if not new_p.exists() or not old_p.exists():
                print(f"[{year} w{w}] 缺文件 (new={new_p.exists()} old={old_p.exists()})")
                continue
            new_cols = pl.scan_parquet(new_p).collect_schema().names()
            old_cols = pl.scan_parquet(old_p).collect_schema().names()
            # 旧面板列名带 __w{W} 后缀, 新面板统一用 base 名
            suffix = f"__w{w}"
            pairs: list[tuple[str, str]] = []
            for c in old_cols:
                if c.startswith("uf_") and c.endswith(suffix):
                    base = c[: -len(suffix)]
                    if base in new_cols:
                        pairs.append((c, base))
            if not pairs:
                print(f"[{year} w{w}] 无共同因子列")
                continue

            old_names = [p[0] for p in pairs]
            new_names = [p[1] for p in pairs]
            new = pl.read_parquet(new_p, columns=["symbol", "date", *new_names])
            old = pl.read_parquet(old_p, columns=["symbol", "date", *old_names])
            # 新列统一改成旧列名, 便于一一对比
            new = new.rename(dict(zip(new_names, old_names)))
            joined = new.join(old, on=["symbol", "date"], how="inner", suffix="_old")
            if joined.height == 0:
                print(f"[{year} w{w}] join 后 0 行")
                continue

            exact = 0
            diff_factors: list[tuple[str, float]] = []
            for c in old_names:
                a = joined[c]
                b = joined[f"{c}_old"]
                both = a.is_not_null() & b.is_not_null()
                if both.sum() == 0:
                    continue
                delta = (a - b).abs().filter(both).max()
                d = 0.0 if delta is None else float(delta)
                if d <= 1e-12:
                    exact += 1
                else:
                    diff_factors.append((c, d))

            rec = {
                "year": year, "window": w,
                "new_rows": new.height, "old_rows": old.height, "joined_rows": joined.height,
                "common_factors": len(old_names), "exact_match": exact,
                "diff_count": len(diff_factors),
                "top_diffs": sorted(diff_factors, key=lambda x: -x[1])[:5],
            }
            summary.append(rec)
            print(f"[{year} w{w}] 共同因子 {len(old_names)} | 逐值一致 {exact} | 有差异 {len(diff_factors)} "
                  f"| join 行 {joined.height}", flush=True)
            for c, d in rec["top_diffs"]:
                print(f"      {c}: max|diff| = {d:.6g}")

    out = NEW_ROOT / "parity_vs_old.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
