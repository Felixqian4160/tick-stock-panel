"""R17-4：高相关因子处理 —— 数值重复合并 alias + 冗余标注。

判定（写死，可复核）：
  - 合并 alias：|ρ| ≥ 0.9999（数值重复：4 对，rho=±1.0）
  - 标冗余不合并：0.999 ≤ |ρ| < 0.9999（44 对，主要在 uf_csr_{open,low,close,high} 一团）
    —— 语义不同（open/high/low/close、dema/tema、wma10/20），合一会把 22 个不同因子塌成 1 个
  - |ρ| > 0.8：保留在词典的 redundancy 字段（已有 3880 对 / 294 条，不重复计算）

写入：
  - out/r16_factor_dictionary.json 的 entries：canonical 加 merged_aliases，alias 加 alias_of
  - registry/factor_definitions.json 同样两个字段（factor_api 读的是这个）
  - out/r17_corr_merge.json 汇总（before/after 因子数、合并清单）
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
REG = HERE / "registry" / "factor_definitions.json"
DICT = OUT / "r16_factor_dictionary.json"
AUDIT = OUT / "r16_factor_audit.json"


def _clusters(edges: list[tuple[str, str]]) -> list[list[str]]:
    par: dict[str, str] = {}

    def f(x: str) -> str:
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    for a, b in edges:
        par[f(a)] = f(b)
    cl: dict[str, list[str]] = defaultdict(list)
    for k in list(par):
        cl[f(k)].append(k)
    return [sorted(v) for v in cl.values() if len(v) > 1]


def main() -> int:
    au = json.loads(AUDIT.read_text(encoding="utf-8"))
    rows = au["duplicates"]["numeric_gt_0.999"]
    exact = [(a, b) for a, b, r in rows if abs(r) >= 0.99999]
    near = [(a, b, r) for a, b, r in rows if 0.999 <= abs(r) < 0.99999]

    clusters = _clusters(exact)
    merged: dict[str, list[str]] = {}   # canonical -> aliases
    alias_of: dict[str, str] = {}
    for cl in clusters:
        canon = sorted(cl, key=lambda x: (len(x), x))[0]
        al = [x for x in cl if x != canon]
        merged[canon] = sorted(al)
        for x in al:
            alias_of[x] = canon

    # patch dictionary + registry entries
    dct = json.loads(DICT.read_text(encoding="utf-8"))
    reg = json.loads(REG.read_text(encoding="utf-8"))
    for container, key in ((dct, "entries"), (reg, "factors")):
        for e in container[key]:
            fid = e["id"]
            if fid in alias_of:
                e["alias_of"] = alias_of[fid]
            if fid in merged:
                e["merged_aliases"] = merged[fid]
    DICT.write_text(json.dumps(dct, ensure_ascii=False, indent=1), encoding="utf-8")
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")

    counts = dict(dct["counts"])
    before = int(counts["total"])
    n_alias = len(alias_of)
    res = {
        "round": "R17",
        "item": "4 高相关因子处理（3880 对 |ρ|>0.8 + 数值重复>0.999 合并 alias）",
        "rules": {
            "merge_alias": "|ρ| >= 0.99999（rho=±1.0 的数值重复，审计值四舍五入到 4 位）",
            "mark_redundant_only": "0.999 <= |ρ| < 0.99999（语义不同，不合并）",
            "redundancy_field": "|ρ| > 0.8 → 词典 redundancy 字段（未改）",
        },
        "before": {"total": before, "uf": counts["uf"], "tv": counts["tv"], "base": counts["base"]},
        "after": {"total_effective": before - n_alias, "uf_effective": counts["uf"] - sum(
            1 for a in alias_of if a.startswith("uf_")), "tv": counts["tv"], "base": counts["base"]},
        "merged_clusters": [{"canonical": c, "aliases": merged[c]} for c in merged],
        "n_merged_alias": n_alias,
        "near_duplicate_pairs_not_merged": len(near),
        "near_duplicate_note": "44 对 0.999~0.9999 集中在 uf_csr_open/low/close/high 团（open/low/close/high 的极差<0.02%）"
                               " 与 uf_talib_dema/tema/wma、uf_csr_vwap/avgprice 等——语义不同，按冗余标注不合并 alias",
        "redundancy_universe": {"pairs": au["n_redundancy_pairs"],
                                "entries_with_redundancy": sum(1 for e in dct["entries"] if e.get("redundancy"))},
    }
    (OUT / "r17_corr_merge.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("before", "after", "merged_clusters", "n_merged_alias",
                                           "near_duplicate_pairs_not_merged")}, ensure_ascii=False)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
