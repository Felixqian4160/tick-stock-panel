#!/usr/bin/env python3
"""R19 因子层 #2：合并 7 对 exp_* ≡ tv_c_* 数值完全一致（maxdiff 0.0）的重复因子。

R17 已经合并 4 对 |ρ|>=0.99999 的重复（alias_of）；R19 把 R18 新发现的 7 对
maxdiff=0.0 的 tv 家族重复也按同样方式合并为 alias（tv_exp_* -> tv_c_*）。

输出 out/r19_fixed.json（处理前后数字 + 每一对的证据）。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REG = HERE / "registry" / "factor_definitions.json"
OUT = HERE / "out" / "r19_fixed.json"


def main() -> None:
    pairs = json.loads((HERE / "out" / "r18_tv_numbers.json").read_text(encoding="utf-8"))["duplicate_exp_vs_tv_c"]["pairs"]
    d = json.loads(REG.read_text(encoding="utf-8"))
    fs = d["factors"]
    by = {e["id"]: e for e in fs}

    before = {
        "total": len(fs),
        "alias": sum(1 for e in fs if e.get("alias_of")),
        "effective": sum(1 for e in fs if not e.get("alias_of")),
    }

    merged = []
    for exp_id, info in pairs.items():
        dict_id = info["dict_id"]            # tv_c_ao ...
        tv_exp_id = "tv_" + exp_id           # tv_exp_ao
        if tv_exp_id not in by:
            # 兼容：按 aliases 里含 exp_id 的 tv 条目找
            cand = [e["id"] for e in fs if e["kind"] == "tv" and exp_id in (e.get("aliases") or [])]
            if not cand:
                raise KeyError(f"找不到 tv_exp 条目: {exp_id}")
            tv_exp_id = cand[0]
        a, c = by[tv_exp_id], by[dict_id]
        assert a["id"] != c["id"], (a["id"], c["id"])
        a["alias_of"] = c["id"]
        ma = list(c.get("merged_aliases") or [])
        if a["id"] not in ma:
            ma.append(a["id"])
        c["merged_aliases"] = ma
        merged.append({"alias": a["id"], "canonical": c["id"], "exp_id": exp_id,
                       "max_abs_diff": info["max_abs_diff"], "source_path": info["source_path"]})

    after = {
        "total": len(fs),
        "alias": sum(1 for e in fs if e.get("alias_of")),
        "effective": sum(1 for e in fs if not e.get("alias_of")),
    }

    bak = REG.with_suffix(".json.bak_r19")
    if not bak.exists():
        shutil.copy2(REG, bak)
    REG.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    out = {
        "round": "R19",
        "item": "二.2 合并 7 对 exp_≡tv_c_（maxdiff 0.0）",
        "before": before,
        "after": after,
        "n_merged": len(merged),
        "pairs": merged,
        "backup": str(bak),
        "note": "R17 的 4 对 |ρ|>=0.99999 合并 + 本轮 7 对 maxdiff=0.0 合并 = alias 11 条；effective 754-11=743。"
                "tv 族 218 -> 211。",
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("before", "after", "n_merged")}, ensure_ascii=False))
    print("written", OUT)


if __name__ == "__main__":
    main()
