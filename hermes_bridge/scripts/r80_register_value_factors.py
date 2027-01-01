#!/usr/bin/env python3
"""R80 —— 把 5 个价值/红利/市值因子登记进 registry/factor_definitions.json。

成员（定义见 PREREG_R80_VALUE_FACTORS.md）：uf_val_ep / uf_val_bp / uf_val_sp
/ uf_val_dy / uf_val_size。幂等：已存在则跳过。
用法：../backend/.venv/bin/python scripts/r80_register_value_factors.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REG = HERE / "registry" / "factor_definitions.json"

SPECS = {
    "uf_val_ep": ("1/pe_ttm（市盈率倒数，越便宜越大）", "1 / pe_ttm", ["pe_ttm"], "ratio"),
    "uf_val_bp": ("1/pb（市净率倒数，越便宜越大）", "1 / pb", ["pb"], "ratio"),
    "uf_val_sp": ("1/ps_ttm（市销率倒数，越便宜越大）", "1 / ps_ttm", ["ps_ttm"], "ratio"),
    "uf_val_dy": ("股息率 dv_ratio（%）", "dv_ratio", ["dv_ratio"], "percent"),
    "uf_val_size": ("ln(circ_mv)（流通市值对数，万元）", "ln(circ_mv)", ["circ_mv"], "log"),
}


def main() -> int:
    d = json.loads(REG.read_text(encoding="utf-8"))
    fs = d["factors"]
    ids = {f["id"] for f in fs}
    added = 0
    for fid, (desc, formula, src, _unit) in SPECS.items():
        if fid in ids:
            continue
        fs.append({
            "id": fid, "name": fid, "aliases": [], "family": "价值" if fid != "uf_val_size" else "规模",
            "definition": desc, "formula": formula,
            "implementation": "TSP factor_values 列（R80 由 data/research/r35_daily_basic 派生）",
            "params": {}, "data_source": src, "units": "无量纲", "lookback": 0,
            "causal": True, "tv_origin": None, "version": "1", "kind": "uf",
            "group": "价值红利市值", "direction": "positive", "has_description": True,
            "definition_quality": "manual", "redundancy": [], "audit_status": "未审计",
            "evidence": {"audit_round": "R80", "static": {"has_description": True,
                                                          "formula_present": True, "col_ref_ok": True},
                         "value": {"in_oos_stats": False, "lookahead_suspect": False}},
            "schema": "tsp.factor.v2", "schema_version": "r16b.1", "factor_version": "1",
            "frequency": "1d",
            "adjust_basis": "前复权（close = raw_close × ex_factor；ex_factor 为除权日归一方案）",
            "panel_column": fid, "panel_table": "factor_values", "in_panel": True,
            "supersedes": [], "superseded_by": None,
        })
        added += 1
    d["n"] = len(fs)
    REG.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"registry: +{added} → n={d['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
