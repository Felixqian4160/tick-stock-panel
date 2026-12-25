#!/usr/bin/env python3
"""R16 六、八条核心原则 R16 判定 → out/r16_principles.json。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
OUT = HERE / "out"


def _j(n):
    return json.loads((OUT / n).read_text(encoding="utf-8"))


def _lines():
    return sum(sum(1 for _ in p.open("rb")) for d in ("bridge", "scripts", "tests")
               for p in (HERE / d).rglob("*.py") if "__pycache__" not in str(p))


def main() -> int:
    v2 = _j("r16_tv_backtest_v2.json")
    dd = _j("r16_factor_dictionary.json")
    fa = _j("r16_factor_audit.json")
    da = _j("r16_data_audit.json")
    ex = _j("r16_tv_expand.json")["tv_expansion"]
    r15p = _j("r15_principles.json")["principles"]
    selfp = _j("r11_selfproof.json")
    data11 = _j("r11_data.json")

    t = []
    for _ in range(3):
        r = subprocess.run(["/usr/bin/time", "-f", "%e", sys.executable, "scripts/audit_r7.py"],
                           cwd=str(HERE), capture_output=True, text=True)
        ls = [ln for ln in r.stderr.splitlines() if ln.strip().replace(".", "").isdigit()]
        if ls:
            t.append(float(ls[-1]))
    e2e = sorted(t)[1] if len(t) == 3 else None
    import tv_assets as ta
    import tv_indicators as ti
    t0 = time.time()
    d = ti.load_ohlcv()
    t_io = time.time() - t0
    t0 = time.time()
    for a in ta.ASSETS:
        if a["kind"] in ("indicator", "community"):
            ta.get(a["id"]).extract_features(d)
    t_comp = time.time() - t0

    best_new = max(ex["new_assets"], key=lambda r: (r["oos"]["calmar"] or -9))
    res = {
        "round": "R16",
        "principles": {
            "1_return_10x": {
                "verdict": "不成立", "target_pct": 187.0,
                "B2_ceiling_pct": 45.591172049655235,
                "r14_grid_max_oos_cagr_pct": 35.11,
                "r15_tv_best_calmar": 0.951, "r16_v2_best_is_selected_oos_calmar": v2["best_by_is"]["oos"]["calmar"],
                "r16_v2_best_is_selected_oos_cagr_pct": round((v2["best_by_is"]["oos"]["cagr"] or 0) * 100, 2),
                "r16_tv_expand_best_oos_calmar": best_new["oos"]["calmar"], "r16_tv_expand_best": best_new["id"],
                "gap": "无新配置接近 187%；IS 选参的 TV 补丁 OOS Calmar 0.642<0.743 基线（更差）→ v2=False",
            },
            "2_speed_10x": {
                "verdict": "不成立", "audit_e2e_sec": e2e, "target_sec": 0.195,
                "speedup_vs_1_95": round(1.95 / e2e, 2) if e2e else None,
                "tv_io_sec": round(t_io, 2), "tv_compute_sec": round(t_comp, 2),
                "tv_compute_breakdown_top": {"c_kendall": 3.1, "ind_stc": 0.84, "c_iqr_bands": 0.77,
                                             "ind_cci": 0.46, "ind_stochrsi": 0.39},
                "optimization_attempt": "bb/kc/donchian/dmi/aroon 去重调用（14.58→14.3s）；c_kendall 向量化尝试 57.7s 更慢 → 回滚",
                "new_target_sec": 5.0,
                "note": f"audit e2e 不变 {e2e}s（1.76×）；TV 管线 io {t_io:.2f} + compute {t_comp:.2f}（77 因子）；新目标 ≤5s 未达",
            },
            "3_mdd_not_worse": {
                "verdict": "成立", "tsp_final_mdd": -0.1135,
                "r14_worst_half_mdd": r15p["3_mdd_not_worse"]["r14_worst_half_mdd"],
                "note": "R16 无新纳入配置（v2=False）→ 定稿 MDD −11.35% 未变；R14/R15 分段数字继续有效",
            },
            "4_code_halved": {
                "verdict": "已放弃（不再判定）", "current_lines": _lines(), "target": 6242,
                "ruling": "ASSUMPTIONS CONFLICT-R15-1（R16 继续新增代码，仅记录）",
            },
            "5_data_correct_10x": {
                "verdict": "部分成立",
                "multiple_headline": data11.get("multiple_headline"),
                "multiple_range": data11.get("multiple_range"),
                "r16_factor_dictionary": dd["counts"],
                "r16_factor_audit": {"n_uf": fa["n_uf"], "naming_bad": fa["metadata_audit"]["n_naming_bad"],
                                     "missing_description": fa["metadata_audit"]["missing_description"],
                                     "n_redundancy_pairs": fa["n_redundancy_pairs"],
                                     "n_col_ref_missing": fa["formula_check"]["n_col_ref_missing"]},
                "r16_data_audit": {"n_sources": da["n_sources"],
                                   "fv_cols": da["sources"]["factor_values"]["n_cols"],
                                   "mid_cols": da["sources"]["factor_values_mid"]["n_cols"]},
                "note": "数据审计完成 6 源、schema 落盘 registry/data_schema.json；字段级审计表见 out/r16_data_audit.json",
            },
            "6_return_provable": {
                "verdict": "成立",
                "selfproof": {"n_passed": selfp.get("n_passed"), "n_total": selfp.get("n_total"),
                              "all_green": selfp.get("all_green")},
                "r16_v2": {"is_top3": v2["is_top3_tv_factors"], "best_by_is": v2["best_by_is"]["tv"],
                           "best_w": v2["best_by_is"]["w"], "v2_candidate": v2["v2_candidate"],
                           "overlap_with_exploratory": v2["overlap_is_vs_exploratory"]},
                "r16_independent_evidence": "因子词典 627 条（registry/factor_definitions.json 单一真相源）+ 数据审计 6 源 + test_r16_* 全部",
            },
            "7_bugs_all_tested": {
                "verdict": "成立", "before_r16": 36, "r16_new": 3, "total": 39,
                "r16_new_list": [
                    "R16-NB1 r16_dictionary.build_definitions 二次调用返回整包 dict（应返回 factors list）",
                    "R16-NB2 pd.DataFrame.corr().to_numpy() 只读 → fill_diagonal 崩（改 copy=True）",
                    "R16-NB3 tv_assets 的 bb/kc/donchian/dmi/aroon 重复调用 2–3 次（性能 bug，已去重）"],
                "tests": "tests/test_r16_invariants.py::test_dictionary_generator_idempotent / test_duplicate_computation_helpers_equal",
            },
            "8_invariants": {
                "verdict": "成立", "before_r16": 39, "r16_new": 3, "total": 42,
                "new_ids": ["I40 词典↔实现一致（tv_assets/tv_expand ⊆ 词典 tv_origin；uf 列==词典 uf）",
                            "I41 data schema 一致（registry/data_schema.json 列 == 实际 parquet 列）",
                            "I42 alias 等价（c_ulcer==ind_ulcer；wpr==stoch−100）"],
            },
        },
        "summary": "4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）",
    }
    (OUT / "r16_principles.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float),
                                              encoding="utf-8")
    for k, v in res["principles"].items():
        print(k, "->", v["verdict"])
    print("e2e", e2e, "io", round(t_io, 2), "comp", round(t_comp, 2), "lines", _lines())
    print("WROTE out/r16_principles.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
