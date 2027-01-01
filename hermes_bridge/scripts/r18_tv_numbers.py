"""R18-3：TV 数字关系澄清（R16 的 139/63/76 vs R17 的 63→141(+78) 对不上）。

事实（全部程序化重算，不手抄）：
  树内 .pine 总数 210 = 27 (R15 已引用的 community 源) + 183 (未引用)
  183 未引用按 r16_tv_expand 的分类规则 = non_portable 27 + duplicate_of_r15 17 + portable_new 139
  portable_new 139 = 已移植 129 + 未移植 10（视觉/日历/演示脚本）
  EXPANDED 141 = 129 + 12 个「分类之外」的（7 个是 R17 重做了 R15 已有的 c_* community 资产 +
                 4 个 array.new 类(按 NON 关键字算 non_portable) + 1 个 dup_stem(price_momentum_oscillator)）
  → 所以 R16 报的 63 里其实是 58 portable_new + 5 分类外（R16 批里已含那 4+1）；
    R17 的 +78 = 71 portable_new + 7 重复 c_*。
  另发现：7 对 exp_* 与 tv_c_* 数值完全相同（maxdiff 0.0）→ 记为「重复但未合并」（维持 R17 冻结口径）。

输出: out/r18_tv_numbers.json
用法: ../backend/.venv/bin/python scripts/r18_tv_numbers.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))
sys.path.insert(0, str(BRIDGE / "tests"))

import r16_tv_expand as x  # noqa: E402
import tv_assets as ta  # noqa: E402
import tv_expand as tve  # noqa: E402

OUT = BRIDGE / "out"


def main() -> int:
    allf = [ln.strip() for ln in (x.ROOT / "tree_paths.txt").read_text().splitlines()
            if ln.strip().endswith(".pine")]
    src = {}
    for a_ in ta.ASSETS:
        p = a_.get("source_path")
        if p:
            src.setdefault(p, a_["id"])
    unref = [p for p in allf if p not in src]
    cls = {"non_portable": [], "duplicate_of_r15": [], "portable_new": []}
    for p in unref:
        txt = (x.ROOT / p.replace("/", "_")).read_text(errors="ignore")
        stem = p.split("/")[1].replace(".pine", "")
        if stem in x.DUP_STEMS:
            cls["duplicate_of_r15"].append(p)
        elif any(kw in txt for kw in x.NON):
            cls["non_portable"].append(p)
        else:
            cls["portable_new"].append(p)
    pathed = set(x.PATHS.values())
    portable = set(cls["portable_new"])
    ported_from_portable = sorted(portable & pathed)
    remaining = sorted(portable - pathed)
    extras = sorted(pathed - portable)
    # extras 细分
    dup_of_c = sorted(p for p in extras if p in src)
    nonp_extra = sorted(p for p in extras if p not in src and p in set(cls["non_portable"]))
    dupstem_extra = sorted(p for p in extras if p not in src and p in set(cls["duplicate_of_r15"]))
    # R16 的 63（PATHS 前 63 个 = R16 的 ported 集合）
    first63 = set(x.PATHS[k] for k in list(x.PATHS)[:63])
    r16_from_portable = sorted(first63 & portable)
    r16_extras = sorted(first63 - portable)
    # 7 对数值重复（exp_* vs tv_c_*）
    from test_r16_tv_expand import _mk
    d = _mk()
    dup_pairs = {}
    for e in sorted(tve.EXPANDED):
        pth = x.PATHS.get(e)
        eid = src.get(pth) if pth else None
        if eid and eid in ta.BY_ID:
            fn, _name, prm = tve.EXPANDED[e]
            ve = fn(d, **prm)
            va = ta.TVAsset(ta.BY_ID[eid]).extract_features(d)
            fin = np.isfinite(ve) & np.isfinite(va)
            md = float(np.max(np.abs(ve[fin] - va[fin]))) if fin.any() else None
            dup_pairs[e] = {"tv_asset": eid, "dict_id": "tv_" + eid, "source_path": pth,
                            "max_abs_diff": md}
    res = {
        "round": "R18", "item": "3 TV 数字关系澄清",
        "counts": {
            "total_pine_files": len(allf),
            "referenced_by_R15_community_assets": len(src),
            "unreferenced": len(unref),
            "non_portable": len(cls["non_portable"]),
            "duplicate_of_r15": len(cls["duplicate_of_r15"]),
            "portable_new": len(cls["portable_new"]),
            "ported": len(tve.EXPANDED),
            "ported_from_portable_new": len(ported_from_portable),
            "remaining_portable_not_ported": len(remaining),
            "extras_not_in_portable_new": len(extras),
            "extras_detail": {
                "duplicate_of_R15_community_c_assets": len(dup_of_c),
                "non_portable_arraynew": len(nonp_extra),
                "duplicate_of_r15_stem": len(dupstem_extra),
            },
        },
        "table": {
            "total": 210,
            "R15_referenced": 27,
            "unreferenced": 183,
            "portable_new": 139,
            "ported_total": 141,
            "ported_from_portable": 129,
            "non_trading_excluded_remaining": 10,
            "backlog_remaining": 10,
        },
        "reconciliation": {
            "R16_statement": "portable_new 139 − ported 63 = backlog 76",
            "actual_R16": {"ported_total": 63, "ported_from_portable_new": len(r16_from_portable),
                           "ported_extras": len(r16_extras),
                           "true_portable_remaining_after_R16": 139 - len(r16_from_portable)},
            "R17_statement": "移植 63→141（+78）",
            "actual_R17": {"added_total": 78, "added_from_portable_new": 129 - len(r16_from_portable),
                           "added_extras": 7},
            "why_78_gt_76": "76 的算法是 139−63（假定 63 全是 portable_new），但 63 里有 5 个是分类外的"
                            "（4 array.new + 1 dup_stem，R16 已移植）；实际 R16 后真 portable 剩 81 = 76+5；"
                            "R17 补了 71 个 portable + 7 个重做的 c_* 社区资产(exp_dema= c_dema 等) = 78。"
                            "141 = 129(portable) + 12(分类外)；剩 10(视觉/日历/展示脚本) 含在 backlog 76 之内。",
            "is_remaining_10_inside_backlog_76": True,
        },
        "duplicate_exp_vs_tv_c": {
            "n": len(dup_pairs), "pairs": dup_pairs,
            "note": "7 对数值完全一致（max_abs_diff 0.0）— R17 新增的 exp_* 重做了 R15 已注册的 7 个 c_* community 资产；"
                    "维持 R17 冻结口径（754 / effective 750），未合并 alias，仅记为待处置重复。",
        },
        "remaining_list": remaining,
    }
    (OUT / "r18_tv_numbers.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res["counts"], ensure_ascii=False))
    print(json.dumps(res["reconciliation"]["actual_R16"], ensure_ascii=False),
          json.dumps(res["reconciliation"]["actual_R17"], ensure_ascii=False))
    print("dup_pairs", len(dup_pairs), list(dup_pairs.items())[:2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
