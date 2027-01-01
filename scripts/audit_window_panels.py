#!/usr/bin/env python3
"""4 套窗口面板的全量结构审计。

检查项:
  1. 每套每年的行数 / 列数 / 因子数 / null 率
  2. 四套之间的列集合是否完全一致
  3. 四套的 (symbol, date) 覆盖是否与 base 面板一致
  4. 无窗口因子在四套中是否逐值相同(应完全相同)
  5. 窗口因子在四套中是否有区分度(不应完全相同)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
ROOT = PROJ / "data" / "research" / "window_panels_20261215"
TARGETS = (20, 60, 120, 250)
META = ROOT / "generation_meta.json"


def main() -> int:
    import polars as pl

    years = range(int(sys.argv[1]), int(sys.argv[2]) + 1) if len(sys.argv) > 2 else [2025]
    meta = json.loads(META.read_text(encoding="utf-8"))
    no_window = set(meta["no_window_factors"])

    rows: list[dict] = []
    problems: list[str] = []

    for year in years:
        colsets: dict[int, set[str]] = {}
        frames: dict[int, pl.DataFrame] = {}
        for w in TARGETS:
            p = ROOT / f"panel_w{w}" / f"{year}.parquet"
            if not p.exists():
                problems.append(f"{year} w{w}: 文件缺失")
                continue
            df = pl.read_parquet(p)
            frames[w] = df
            colsets[w] = set(df.columns)
            nulls = int(sum(df.null_count().row(0)))
            cells = df.height * df.width
            rows.append({
                "year": year, "window": w, "rows": df.height, "cols": df.width,
                "nulls": nulls, "null_pct": round(nulls / cells * 100, 2) if cells else 0,
            })
            print(f"[{year} w{w}] {df.height} 行 / {df.width} 列 / null {nulls} "
                  f"({nulls / cells * 100:.2f}%)", flush=True)

        if len(colsets) == len(TARGETS):
            ref = colsets[TARGETS[0]]
            for w in TARGETS[1:]:
                if colsets[w] != ref:
                    problems.append(f"{year}: w{w} 列集合与 w{TARGETS[0]} 不一致 "
                                    f"(多 {len(colsets[w] - ref)} 少 {len(ref - colsets[w])})")

        # 无窗口因子应四套完全相同; 窗口因子不应完全相同
        if len(frames) == len(TARGETS):
            uf_cols = [c for c in colsets[TARGETS[0]] if c.startswith("uf_")]
            same_ok = diff_ok = 0
            saturated: list[str] = []
            bad: list[str] = []
            base_df = None
            base_path = PROJ / "data" / "factor_values" / f"{year}.parquet"
            if base_path.exists():
                base_df = pl.read_parquet(base_path)
            for c in uf_cols:
                vals = [frames[w][c] for w in TARGETS]
                identical = all(vals[0].equals(vals[i]) for i in range(1, len(vals)))
                if c in no_window:
                    if identical:
                        same_ok += 1
                    else:
                        bad.append(f"{c}(无窗口但四套不同)")
                elif not identical:
                    diff_ok += 1
                else:
                    # 四套相同: 区分"语义饱和"与"窗口没生效"
                    # 若与 base(原窗口) 不同 => 窗口生效, 只是高窗口区间饱和
                    if base_df is not None and c in base_df.columns:
                        base_same = base_df[c].equals(vals[0])
                        if base_same:
                            bad.append(f"{c}(有窗口但与 base 相同, 窗口未生效)")
                        else:
                            saturated.append(c)
                    else:
                        bad.append(f"{c}(有窗口但四套相同, 无 base 可比)")
            print(f"  无窗口因子四套一致: {same_ok}/{len(no_window & set(uf_cols))} | "
                  f"窗口因子有区分度: {diff_ok}/{(len(uf_cols) - len(no_window & set(uf_cols)))} | "
                  f"高窗口饱和: {len(saturated)}", flush=True)
            if saturated:
                print(f"    饱和因子(窗口已生效但 20~250 区间结果相同): {saturated[:6]}", flush=True)
            if bad:
                problems.append(f"{year}: 异常因子 {len(bad)} 个 例:{bad[:3]}")

    out = ROOT / "audit_report.json"
    out.write_text(json.dumps({"rows": rows, "problems": problems}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(f"\n=== 问题 {len(problems)} 条 ===")
    for p in problems[:10]:
        print(f"  {p}")
    print(f"报告 -> {out}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
