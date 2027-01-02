#!/usr/bin/env python3
"""R157 —— 帕累托前沿汇总（本轮所有已试配置的 OOS CAGR vs OOS MDD vs Calmar）。

读 out/r112_*.json, r117_*.json, r119_*.json, r128–r156 的 harness 结果，
汇总每个候选的 (is/oos cagr, mdd, calmar)，输出帕累托表 + 与 C00 基线对比。
产物：out/r157_pareto.json + REPORT_R157_PARETO.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

FILES = [
    "r112_norm_variant.json", "r117_mid_harness.json", "r119_low_beta.json",
    "r128_formula_harness.json", "r129_formula_harness.json", "r130_formula_harness.json",
    "r142_score_coverage.json", "r144_score_signed.json", "r145_exec_open.json",
    "r145b_placebo_shift.json", "r149_exp_decay_ic.json", "r151_exposure_axis.json",
    "r152_pool_expand.json", "r153_score_smooth.json", "r154_score_sign.json",
    "r155_nogate_spread.json", "r156_vol_target.json",
]


def main() -> int:
    rows = []
    for fn in FILES:
        p = OUT / fn
        if not p.is_file():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for c in d.get("candidates", []):
            oos = c.get("oos") or {}
            if "cagr" not in oos:
                continue
            rows.append({
                "name": c.get("name"), "src": fn,
                "oos_cagr": oos.get("cagr"), "oos_mdd": oos.get("mdd"),
                "oos_calmar": oos.get("calmar"),
                "is_cagr": (c.get("is") or {}).get("cagr"),
                "is_calmar": (c.get("is") or {}).get("calmar"),
            })
    if not rows:
        print("no rows")
        return 1
    # 去重（同 name 取最后）
    seen = {}
    for r in rows:
        seen[(r["name"], r["src"])] = r
    rows = list(seen.values())
    # 帕累托：按 cagr 降序，mdd 越接近 0 越好（mdd 是负数，越大越好）
    rows.sort(key=lambda r: -(r["oos_cagr"] or -9))
    pareto = []
    best_mdd = -9.9
    for r in rows:
        m = r["oos_mdd"]
        if m is not None and m > best_mdd:
            pareto.append(r)
            best_mdd = m
    out = {"round": "R157", "n_candidates": len(rows),
           "pareto": pareto, "all": rows}
    (OUT / "r157_pareto.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    # markdown
    lines = ["# REPORT_R157 —— 帕累托前沿（本轮所有已试配置）", "",
             f"> 候选总数 {len(rows)}｜来源 {len(FILES)} 个结果文件｜OOS = 2025-01-01~2026-12-11", "",
             "## 帕累托前沿（OOS CAGR vs OOS MDD，同向改进才算被支配）", "",
             "| 候选 | 来源 | OOS CAGR | OOS MDD | OOS Calmar | IS CAGR | IS Calmar |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for r in pareto:
        lines.append(f"| {r['name']} | {r['src']} | {r['oos_cagr']:.2%} | {r['oos_mdd']:.2%} | "
                     f"{r['oos_calmar']:.2f} | {r['is_cagr']:.2%} | {r['is_calmar']:.2f} |")
    Path(OUT.parent / "REPORT_R157_PARETO.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"n={len(rows)} pareto={len(pareto)}")
    for r in pareto[:8]:
        print(f"{r['name']:18s} {r['oos_cagr']:7.2%} {r['oos_mdd']:7.2%} {r['oos_calmar']:5.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
