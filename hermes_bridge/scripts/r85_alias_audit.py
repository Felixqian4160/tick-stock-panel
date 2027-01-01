#!/usr/bin/env python3
"""R85 —— 762/749（现 766/753）effective 差值审计：逐条列出 13 条 alias。

effective = registry 因子数 − alias 数（`factor_api.list_effective_factors` 的口径）。
每条 alias 记录：alias_of（canonical）、合并依据（R16 值级审计 |ρ|≥0.99999）、
是否仍在面板列、是否被策略/自定义因子引用、恢复可能。

**只读、不删除**（goal §6：不得直接删除）。
用法：../backend/.venv/bin/python scripts/r85_alias_audit.py
产物：out/r85_alias_audit.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
REG = HERE / "registry" / "factor_definitions.json"
OUT = HERE / "out"


def _refs(fid: str) -> list[str]:
    """哪些文件引用了这个因子 id（自定义因子定义 / 策略文件）。"""
    hits = []
    for d in (ROOT / "data" / "user_data" / "custom_factors",
              ROOT / "data" / "user_data" / "composite",
              ROOT / "data" / "strategies"):
        if not d.is_dir():
            continue
        for p in d.rglob("*"):
            if p.is_file() and p.suffix in (".json", ".py") and fid in p.read_text(
                    encoding="utf-8", errors="ignore"):
                hits.append(str(p.relative_to(ROOT)))
    return hits


def main() -> int:
    reg = json.loads(REG.read_text(encoding="utf-8"))
    fs = reg["factors"]
    cols = set(pl.read_parquet_schema(ROOT / "data" / "factor_values" / "2025.parquet").keys())
    al = [f for f in fs if f.get("alias_of")]
    rows = []
    for f in al:
        fid = f["id"]
        canon = f["alias_of"]
        rows.append({
            "id": fid, "alias_of": canon,
            "in_panel": bool(f.get("in_panel")),
            "in_panel_column": fid in cols,
            "canonical_in_panel": canon in cols,
            "reason": "R16 值级审计 |ρ|≥0.99999 数值重复 → 合并为 alias",
            "audit_round": (f.get("evidence") or {}).get("audit_round"),
            "audit_status": f.get("audit_status"),
            "redundancy": f.get("redundancy"),
            "custom_factor_json": (ROOT / "data" / "user_data" / "custom_factors"
                                   / f"{fid}.json").is_file(),
            "refs": _refs(fid),
            "recoverable": canon in cols or canon in {x["id"] for x in fs},
        })
    out = {"n_definitions": len(fs), "n_alias": len(al),
           "n_effective": len(fs) - len(al), "rows": rows,
           "note": "只读审计；不删除。alias 与 canonical 数值等价（|ρ|≥0.99999），"
                   "保留 alias 条目以维持旧引用可解析（resolve() 会映射到 canonical）"}
    (OUT / "r85_alias_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    print(f"定义 {len(fs)} / alias {len(al)} / effective {len(fs)-len(al)}")
    for r in rows:
        print(f"  {r['id']:22s} -> {r['alias_of']:18s} panel_col={r['in_panel_column']} "
              f"refs={len(r['refs'])} recoverable={r['recoverable']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
