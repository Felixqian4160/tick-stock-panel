#!/usr/bin/env python3
"""R93 —— 把 R91 过门槛的 2 个财务因子登记进 registry/factor_definitions.json。

成员：uf_fin_ocf_ratio / uf_fin_accrual_inv（定义见 REPORT_R91_D1_FIN_FACTORS.md）。
幂等：已存在则跳过。
用法：../backend/.venv/bin/python scripts/r93_register_fin_factors.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REG = HERE / "registry" / "factor_definitions.json"

SPECS = {
    "uf_fin_ocf_ratio": (
        "经营现金流/营收（现金转化率，越大越好）",
        "net_operating_cash_flow / revenue",
        ["net_operating_cash_flow", "revenue"], "ratio",
    ),
    "uf_fin_accrual_inv": (
        "负应计质量 = -(净利润-经营现金流)/总资产（越大越好）",
        "-(net_income - net_operating_cash_flow) / total_assets",
        ["net_income", "net_operating_cash_flow", "total_assets"], "ratio",
    ),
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
            "id": fid, "name": fid, "aliases": [], "family": "财务",
            "definition": desc, "formula": formula,
            "implementation": "TSP factor_values 列（R93 由 financials income/cash_flow/balance_sheet 派生，announce_date T+1 PIT）",
            "params": {}, "data_source": src, "units": "无量纲", "lookback": 0,
            "causal": True, "tv_origin": None, "version": "1", "kind": "uf",
            "group": "财务质量", "direction": "positive", "has_description": True,
            "definition_quality": "manual", "redundancy": [], "audit_status": "未审计",
            "evidence": {"audit_round": "R91", "static": {"has_description": True,
                                                          "formula_present": True, "col_ref_ok": True},
                         "value": {"in_oos_stats": False, "lookahead_suspect": False}},
            "schema": "tsp.factor.v2", "schema_version": "r16b.1", "factor_version": "1",
            "frequency": "1d",
            "adjust_basis": "无（财务快照，PIT=announce_date 后 T+1）",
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