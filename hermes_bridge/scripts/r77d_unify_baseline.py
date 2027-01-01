#!/usr/bin/env python3
"""R77d —— 单一基线统一（预注册 PREREG_R77D_SINGLE_BASELINE.md）。

做的事：对 r52 搜索日志的 120 条候选 `p_value_vs_base` 做一次全局 BH（q=0.10），
写成 `global_correction.unified_baseline_primary`，旧混用口径完整保留为
`global_correction.historical_mixed_record`。不新增候选 / 不改 OOS / 不改定义。

用法：../backend/.venv/bin/python scripts/r77d_unify_baseline.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LOG = HERE / "out" / "r52_search_log.json"
Q = 0.10


def bh(pairs: list[tuple[str, float]], q: float) -> dict:
    """Benjamini-Hochberg FDR。pairs = [(name, p), ...]（只含 p 非空）。"""
    ps = sorted(pairs, key=lambda x: x[1])
    n = len(ps)
    crit = None
    k_star = 0
    for i, (_n, p) in enumerate(ps, start=1):
        if p <= (i / n) * q:
            k_star, crit = i, p
    rejected = [nm for nm, p in ps[:k_star]]
    return {"n_with_p_value": n, "n_reject": k_star, "crit_p": crit,
            "rejected_candidates": rejected}


def main() -> int:
    raw = LOG.read_text(encoding="utf-8")
    d = json.loads(raw)
    bak = HERE / "out" / "r52_search_log.json.bak_r77d"
    if not bak.exists():
        bak.write_text(raw, encoding="utf-8")

    pairs = [(c["name"], float(c["p_value_vs_base"])) for c in d["candidates"]
             if c.get("p_value_vs_base") is not None]
    res = bh(pairs, Q)
    gc = d["global_correction"]
    if "historical_mixed_record" not in gc:
        gc["historical_mixed_record"] = {
            "mixed_baseline": gc.get("mixed_baseline"),
            "n_with_p_value": gc.get("n_with_p_value"),
            "n_reject": gc.get("n_reject"),
            "crit_p": gc.get("crit_p"),
            "rejected_candidates": gc.get("rejected_candidates"),
            "p_field": gc.get("p_field"),
            "p_field_set": gc.get("p_field_set"),
        }
    gc["unified_baseline_primary"] = {
        "prereg": "R77d",
        "baseline": "base(C00) vs_base_oos_p",
        "method": "Benjamini-Hochberg FDR",
        "q": Q,
        "coverage": f"{res['n_with_p_value']}/120",
        "note": ("单一基线（vs_base 覆盖 120/120）。vs_C20 覆盖 30/120，保留为次要口径。"
                 "旧混用口径完整保留在 historical_mixed_record。"),
        **res,
    }
    LOG.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))
    print(f"WROTE {LOG}（historical_mixed_record 保留 n_reject="
          f"{gc['historical_mixed_record']['n_reject']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
