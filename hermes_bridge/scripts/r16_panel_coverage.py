#!/usr/bin/env python
"""R16B 3.2 — panel_w{20,60,120,250} 的 248 因子在 2010-2018 的覆盖率（重构可行性判据）。

输出 `out/r16_panel_coverage.json`。只读。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"
WV = DATA / "research" / "window_variants_20261212"
WINDOWS = (20, 60, 120, 250)


def _cols(glob: str) -> set[str]:
    return set(pl.scan_parquet(glob, extra_columns="ignore").collect_schema().names())


def main() -> int:
    cols_2010_18 = _cols(str(DATA / "factor_values" / "2015.parquet"))
    cols_2019_26 = _cols(str(DATA / "factor_values" / "2025.parquet"))
    mid_1018 = _cols(str(DATA / "factor_values_mid" / "2015.parquet"))
    mid_1926 = _cols(str(DATA / "factor_values_mid" / "2025.parquet"))

    def _has(c: str, cols: set[str], mids: set[str]) -> bool:
        if c in cols:
            return True
        # v0.5.3 重建后 uf_mid_* 已拆到 factor_values_mid，列名去 uf_ 前缀为 mid_*
        return c.startswith("uf_mid_") and ("mid_" + c[len("uf_mid_"):]) in mids

    def_files = sorted((WV / "definitions").glob("*.json"))
    forms: list[dict] = [json.loads(f.read_text(encoding="utf-8")) for f in def_files]
    base_ids = sorted({d.get("base_id") or d["id"].split("__w")[0] for d in forms})

    # 每个定义引用到的列（ctx.col("x")）
    dep_missing_1018: list[dict] = []
    dep_missing_1926: list[dict] = []
    for d in forms:
        used = set(re.findall(r'ctx\.col\("([^"]+)"\)', d.get("formula", "") or ""))
        m10 = sorted(c for c in used if not _has(c, cols_2010_18, mid_1018))
        m19 = sorted(c for c in used if not _has(c, cols_2019_26, mid_1926))
        if m10:
            dep_missing_1018.append({"id": d["id"], "missing": m10})
        if m19:
            dep_missing_1926.append({"id": d["id"], "missing": m19})

    base_in_1018 = sorted(b for b in base_ids if b in cols_2010_18)
    base_in_1926 = sorted(b for b in base_ids if b in cols_2019_26)

    files = []
    for w in WINDOWS:
        d = WV / f"panel_w{w}"
        ys = sorted(p.name for p in d.glob("*.parquet"))
        s = pl.read_parquet_schema(d / "2025.parquet")
        files.append({
            "window": w, "dir": str(d.relative_to(PROJECT)), "years": [y.replace(".parquet", "") for y in ys],
            "n_files": len(ys), "n_cols": len(s), "n_factor_cols": len(s) - 2,
            "covers_2010_2018": any(y.startswith(("2010", "2011", "2012", "2013", "2014", "2015", "2016", "2017", "2018")) for y in ys),
        })

    res = {
        "round": "R16B",
        "question": "panel_w20/w60/w120/w250 的 248 因子在 2010-2018 的覆盖率（重构可行性判据）",
        "panel_files": files,
        "definitions": {
            "n_files": len(forms),
            "n_base_ids": len(base_ids),
            "windows": list(WINDOWS),
            "per_window_defs": {str(w): sum(1 for f in def_files if f.name.endswith(f"__w{w}.json")) for w in WINDOWS},
        },
        "base_id_presence": {
            "in_2010_2018_columns": len(base_in_1018),
            "in_2019_2026_columns": len(base_in_1926),
            "missing_2010_2018": sorted(set(base_ids) - set(base_in_1018)),
            "missing_2019_2026": sorted(set(base_ids) - set(base_in_1926)),
        },
        "formula_dependencies": {
            "defs_with_missing_cols_2010_2018": len(dep_missing_1018),
            "defs_with_missing_cols_2019_2026": len(dep_missing_1926),
            "missing_2010_2018_sample": dep_missing_1018[:5],
        },
        "verdict": {},
    }
    res["verdict"] = {
        "panel_w_covers_2010_2018": any(f["covers_2010_2018"] for f in files),
        "definitions_computable_from_2010_2018": len(dep_missing_1018) == 0,
        "n_defs_computable": len(forms) - len(dep_missing_1018),
        "n_defs": len(forms),
        "feasible_to_compute_248_for_2010_2018": len(dep_missing_1018) == 0,
        "note": "panel_w* 目录只有 2019-2026 8 个年文件（无 2010-2018）。248 个定义的依赖列"
                "（close/open/high/low/volume/amount/turnover_rate/mkt_ret_1d + 少量 uf_csr_*/uf_rank_*/"
                "uf_mid_rb_*）在 2010-2018 面板中全部存在 → 248 因子可按同一公式在 2010-2018 重算；"
                "但 2010-2018 的 factor_values 旧代际（610 列）缺 23 个 2019+ 新因子（不影响 panel_w 定义，"
                "因为定义只引用上述列）。",
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "r16_panel_coverage.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(res["verdict"], ensure_ascii=False))
    print("files", [(f["window"], f["n_files"], f["n_cols"]) for f in files])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
