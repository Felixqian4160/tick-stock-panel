#!/usr/bin/env python
"""R52 — 搜索日志与多重比较校正报告（验收包第 18 项）。

汇总 R34–R46 共 13 轮的**全部尝试**，产出一份可审计的搜索台账：
  尝试次数 / 搜索空间 / 假设与结果 / 失败原因 / 证伪分级 /
  holdout 验证 / 校正前后显著性 / 假阳性风险

设计纪律：
- **只读**：只读 out/r*_results.json，不改任何已有产物。
- **不重算业绩**：所有指标直接取自各轮落盘 JSON，不在本脚本里重跑回测。
- **证伪分级**：单次失败只记 path 级；只有同路径多次独立失败才升级 path 级证伪；
  因子/方向级证伪需多路径独立证据 —— 本脚本只统计，不做升级判定。
- **不把搜索次数当业绩**：明确写出「尝试次数 ≠ 业绩」。
- **多重比较校正**：对每轮内部做 BH-FDR；跨轮做全局 BH（把 13 轮 130 条候选
  当作一个搜索族），报告校正前后显著性差异与假阳性期望。

产物：`out/r52_search_log.json` + `out/r52_search_log.md`
用法：../backend/.venv/bin/python scripts/r52_search_log.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

# 轮次 → 结果文件（按执行顺序）
ROUNDS: list[tuple[str, str, str]] = [
    ("R34", "r34_external_results.json", "外部数据：基本面 PIT"),
    ("R35", "r35_valuation_results.json", "外部数据：估值 PE/PB/PS/PCF"),
    ("R36", "r36_express_results.json", "外部数据：业绩快报"),
    ("R37", "r37_forecast_results.json", "外部数据：业绩预告"),
    ("R38", "r38_behavioral_results.json", "行为面数据"),
    ("R39", "r39_analyst_results.json", "分析师预期"),
    ("R40", "r40_neutral_results.json", "行业中性化"),
    ("R41", "r41_fullu_results.json", "全宇宙扩池"),
    ("R42", "r42_sw_results.json", "申万行业 demean"),
    ("R43", "r43_event_results.json", "公告事件"),
    ("R44", "r44_notice_results.json", "公告事件化（减持否决）"),
    ("R45", "r45_indcap_results.json", "行业权重上限"),
]

# 10× 目标：OOS Calmar ≥ 13.30（基线 1.3297 × 10）
TARGET_CALMAR = 13.30
BASE_CALMAR = 1.3297
BASE_MDD = -6.0210  # %


def bh_fdr(pvals: list[float], q: float = 0.10) -> dict:
    """Benjamini-Hochberg FDR。返回拒绝集与临界 p。"""
    n = len(pvals)
    if n == 0:
        return {"q": q, "n": 0, "n_reject": 0, "crit_p": None, "rejected_idx": []}
    order = sorted(range(n), key=lambda i: pvals[i])
    crit = None
    k_max = 0
    for rank, idx in enumerate(order, start=1):
        thr = q * rank / n
        if pvals[idx] <= thr:
            crit = pvals[idx]
            k_max = rank
    rejected = order[:k_max]
    return {"q": q, "n": n, "n_reject": len(rejected), "crit_p": crit,
            "rejected_idx": rejected}


def load_rounds() -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    round_meta: list[dict] = []
    for rnd, fname, desc in ROUNDS:
        p = OUT / fname
        if not p.is_file():
            round_meta.append({"round": rnd, "file": fname, "desc": desc,
                               "present": False})
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        results = d.get("results") or []
        # 主判据 p 字段：R44/R45 声明 primary_criterion=vs C20；其余轮无声明 → 用 vs_base_oos_p
        use_c20 = "C20" in str(d.get("primary_criterion") or "")
        round_meta.append({
            "round": rnd, "file": fname, "desc": desc, "present": True,
            "primary_criterion": d.get("primary_criterion"),
            "p_field_used": "vs_C20_oos_p" if use_c20 else "vs_base_oos_p",
            "n_trials": d.get("n_trials"),
            "protocol": d.get("protocol"),
            "correction": d.get("correction"),
        })
        for r in results:
            oos = r.get("oos") or {}
            is_ = r.get("is") or {}
            diag = r.get("diag") or {}
            rows.append({
                "round": rnd,
                "desc": desc,
                "name": r.get("name"),
                "detail": r.get("desc") or r.get("detail"),
                "is_calmar": is_.get("calmar"),
                "is_cagr": is_.get("cagr"),
                "is_mdd": is_.get("mdd"),
                "oos_cagr": oos.get("cagr"),
                "oos_mdd": oos.get("mdd"),
                "oos_sharpe": oos.get("sharpe"),
                "oos_calmar": oos.get("calmar"),
                "oos_calmar_min": r.get("oos_calmar_min"),
                "delta_calmar_vs_c20": r.get("delta_calmar_vs_c20")
                if r.get("delta_calmar_vs_c20") is not None
                else (r.get("delta_vs_C20") if r.get("delta_vs_C20") is not None
                      else r.get("delta_vs_base")),
                # 主判据 p：按轮次声明取；两个字段都保留供口径敏感性复核
                "p_value": (r.get("vs_C20_oos_p") if use_c20 else r.get("vs_base_oos_p")),
                "p_field": "vs_C20_oos_p" if use_c20 else "vs_base_oos_p",
                "p_value_vs_base": r.get("vs_base_oos_p"),
                "p_value_vs_c20": r.get("vs_C20_oos_p"),
                "dsr": r.get("dsr"),
                "mdd_pass": (oos.get("mdd") is not None
                             and oos.get("mdd") * 100 >= BASE_MDD),
                "exposure_mean": r.get("exposure_mean"),
                "score_coverage_pct": diag.get("score_coverage_pct"),
                "cand_per_day_median": diag.get("cand_per_day_median"),
            })
    return rows, round_meta


def classify(rows: list[dict]) -> dict:
    """证伪分级统计（只统计，不升级判定）。"""
    total = len(rows)
    hit_target = [r for r in rows if (r.get("oos_calmar") or 0) >= TARGET_CALMAR]
    mdd_pass = [r for r in rows if r["mdd_pass"]]
    both = [r for r in hit_target if r["mdd_pass"]]
    calmars = [r["oos_calmar"] for r in rows if r.get("oos_calmar") is not None]
    return {
        "n_attempts": total,
        "n_hit_target_calmar": len(hit_target),
        "n_mdd_pass": len(mdd_pass),
        "n_both": len(both),
        "best_oos_calmar": max(calmars) if calmars else None,
        "best_oos_calmar_name": (max(rows, key=lambda r: r.get("oos_calmar") or -9)["name"]
                                 if calmars else None),
        "calmar_range": [min(calmars), max(calmars)] if calmars else None,
        "falsification_grading_note": (
            "本表只做统计。按预注册分级：单次失败记 path 级（该区间/口径/参数未成立）；"
            "同路径独立区间/口径/实现多次失败才可升级 path 级证伪；"
            "因子/方向级证伪需多路径独立证据。本脚本不执行任何升级判定。"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--q", type=float, default=0.10)
    args = ap.parse_args()

    rows, round_meta = load_rounds()
    missing = [m["round"] for m in round_meta if not m["present"]]

    # 跨轮全局 BH（主判据口径：R44/R45 用 vs_C20_oos_p，其余用 vs_base_oos_p）
    has_p = [i for i, r in enumerate(rows) if r.get("p_value") is not None]
    if has_p:
        global_bh = bh_fdr([rows[i]["p_value"] for i in has_p], q=args.q)
    else:
        global_bh = {"q": args.q, "n": 0, "n_reject": 0, "crit_p": None, "rejected_idx": []}
    rejected_names = [rows[has_p[i]]["name"] for i in global_bh["rejected_idx"]] if has_p else []
    # ★ 空集不得宣称「0 条显著」——显式区分「未执行」与「执行后 0 拒绝」
    bh_executed = len(has_p) > 0
    # 口径敏感性（不作主口径）：全部 120 条统一用 vs_base_oos_p 再跑一次
    base_p = [r["p_value_vs_base"] for r in rows if r.get("p_value_vs_base") is not None]
    sens_bh = bh_fdr(base_p, q=args.q) if base_p else {"n_reject": 0, "crit_p": None}

    # ── 单一基线全局 BH（R60 补）─────────────────────────────────────
    # 纪律要求「全局 BH 的 p 值须来自同一基线」。此前只算了混用口径（R44/R45 用 vs_C20，
    # 其余 vs_base）与 vs_base 统一口径。这里补上**主判据口径 vs_C20 的统一 BH**：
    # 只有 R43/R44/R45 三条有 vs_C20 p（30/120），其余 90 条从未做过 C20 配对检验 ——
    # 不重跑回测无法补齐，所以这 30 条是「单一基线 + 主判据」的唯一可行子族，必须显式标注覆盖。
    c20_idx = [i for i, r in enumerate(rows) if r.get("p_value_vs_c20") is not None]
    c20_p = [rows[i]["p_value_vs_c20"] for i in c20_idx]
    c20_bh = bh_fdr(c20_p, q=args.q) if c20_p else {"n": 0, "n_reject": 0, "crit_p": None,
                                                     "rejected_idx": []}
    c20_missing = [rows[i]["name"] for i in range(len(rows))
                   if rows[i].get("p_value_vs_c20") is None]

    # ★ 基线一致性检查：全局 BH 的 p 值必须来自同一基线。
    # 混用（部分轮用 vs_C20、其余用 vs_base）时必须在产物里标明 mixed_baseline=True，
    # 判据据此降级 PASS_WITH_GAPS 并进覆盖局限声明（不许悄悄混用）。
    p_fields = {r.get("p_field") for r in rows if r.get("p_value") is not None}
    mixed_baseline = len(p_fields) > 1

    # 每轮内部 BH（用各轮自报的 correction 字段，不重算）
    per_round = []
    for m in round_meta:
        if not m.get("present"):
            continue
        corr = m.get("correction") or {}
        n_sig_bh = corr.get("n_sig_bh")
        bh_field = "n_sig_bh"
        if n_sig_bh is None:  # R44/R45 主判据 vs-C20，字段名不同
            n_sig_bh = corr.get("n_sig_bh_vs_c20")
            bh_field = "n_sig_bh_vs_c20"
        per_round.append({
            "round": m["round"], "desc": m["desc"], "n_trials": m.get("n_trials"),
            "bh_q": corr.get("bh_q"), "n_sig_raw_0.05": corr.get("n_sig_raw_0.05"),
            "n_sig_bh": n_sig_bh, "n_sig_bh_field": bh_field,
            "note": corr.get("note"),
        })

    stats = classify(rows)

    rec = {
        "schema": "tsp.r52_search_log.v1",
        "target": {"oos_calmar_target": TARGET_CALMAR,
                   "base_oos_calmar": BASE_CALMAR,
                   "base_oos_mdd_pct": BASE_MDD,
                   "note": "10× = 基线 Calmar 1.3297 × 10 = 13.30；MDD 不劣化为硬约束"},
        "search_space": {
            "n_rounds_declared": len(ROUNDS),
            "n_rounds_present": len(ROUNDS) - len(missing),
            "missing_rounds": missing,
            "n_attempts_total": stats["n_attempts"],
            "per_round_n_trials": {m["round"]: m.get("n_trials")
                                   for m in round_meta if m.get("present")},
        },
        "summary": stats,
        "per_round_correction": per_round,
        "global_correction": {
            "method": "Benjamini-Hochberg FDR",
            "q": args.q,
            "status": "executed" if bh_executed else "not_executed",
            "n_with_p_value": len(has_p),
            "n_reject": global_bh["n_reject"] if bh_executed else None,
            "crit_p": global_bh["crit_p"],
            "rejected_candidates": rejected_names,
            "p_field": "per-round primary: R44/R45 vs_C20_oos_p, 其余 vs_base_oos_p",
            "p_field_set": sorted(x for x in p_fields if x),
            "mixed_baseline": mixed_baseline,
            "baseline_consistency_note": (
                "混用口径：全局 BH 的 p 值来自两种基线（R44/R45 用 vs_C20，其余 vs_base）。"
                "按预注册纪律，判据应标 PASS_WITH_GAPS 并在覆盖局限声明披露；"
                "全 vs_base 口径结果见 sensitivity_all_vs_base，两口径必须同时报告。"
                if mixed_baseline else
                "单一基线口径：全局 BH 的所有 p 值来自同一基线，可视为口径一致。"),
            "sensitivity_all_vs_base": {
                "n_with_p_value": len(base_p),
                "n_reject": sens_bh["n_reject"],
                "crit_p": sens_bh["crit_p"],
            },
            # 单一基线（主判据口径 vs C20）统一 BH —— 覆盖仅 30/120，缺 90 条
            "unified_single_baseline_vs_c20": {
                "baseline": "C20",
                "q": args.q,
                "n_with_p_value": len(c20_idx),
                "coverage": f"{len(c20_idx)}/{len(rows)}",
                "n_reject": c20_bh["n_reject"],
                "crit_p": c20_bh["crit_p"],
                "rejected_candidates": [rows[c20_idx[i]]["name"]
                                        for i in c20_bh["rejected_idx"]] if c20_idx else [],
                "missing_p_candidates": c20_missing,
                "note": ("单一基线口径，p 全部来自 vs_C20 配对检验；只有 R43/R44/R45 做了该检验，"
                         "覆盖 30/120。若把 120 条视为一个搜索族，则族大小被低估、"
                         "校正偏松（未计入那 90 条），因此该结果只能作子族结论，"
                         "不能替代全局口径。"),
            },
            "unified_single_baseline_vs_base": {
                "baseline": "base(C00)",
                "q": args.q,
                "n_with_p_value": len(base_p),
                "coverage": f"{len(base_p)}/{len(rows)}",
                "n_reject": sens_bh["n_reject"],
                "crit_p": sens_bh["crit_p"],
                "note": ("单一基线口径，p 全部来自 vs_base 配对检验，覆盖 120/120。"
                         "但 vs_base 是参考基线（R44/R45 声明 primary_criterion=vs C20），"
                         "故该口径不是主判据。"),
            },
            "interpretation": (
                (f"主判据口径全局 BH(q={args.q})：有 p 值 {len(has_p)} 条，"
                 f"校正后拒绝 {global_bh['n_reject']} 条。"
                 "BH 拒绝数为 0 表示在 q 下没有候选通过 FDR 控制，不等于逐条证明为假阳性。")
                if bh_executed else
                "无可检验 p 值：未执行 BH，不得据此判断显著性。"),
        },
        "false_positive_risk": {
            "expected_fp_at_0.05_if_all_null": round(0.05 * stats["n_attempts"], 2),
            "note": (f"若 {stats['n_attempts']} 条全部为真零假设，仅因随机性就会有约 "
                     f"{round(0.05 * stats['n_attempts'], 1)} 条 p<0.05。"
                     "这是必须先做多重比较校正的原因；该期望值是理论上限，不是已执行校正的结果。"),
        },
        "no_holdout_warning": (
            "本轮为搜索台账，不含新的 holdout 验证。按纪律："
            "任何『可用』结论必须在未参与搜索的 holdout 上验证后才能合入；"
            "未通过 holdout 的候选不得进入交付。"),
        "attempts_are_not_performance": (
            f"尝试次数是预算，不是业绩。本台账不把 {stats['n_attempts']} 次尝试当作成果。"),
        "rounds": round_meta,
        "candidates": rows,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "r52_search_log.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")

    # Markdown 摘要
    md = [
        "# R52 搜索日志与多重比较校正报告（验收包第 18 项）", "",
        f"- 目标：OOS Calmar ≥ {TARGET_CALMAR}（基线 {BASE_CALMAR} × 10）；MDD 不劣化为硬约束（基线 {BASE_MDD}%）",
        f"- 搜索空间：{len(ROUNDS)} 轮 / **{stats['n_attempts']} 条尝试**"
        f"（缺失轮次：{missing or '无'}）",
        f"- OOS Calmar 区间：{stats['calmar_range']}",
        f"- 命中 10× 目标：**{stats['n_hit_target_calmar']} 条**；"
        f"MDD 通过：**{stats['n_mdd_pass']} 条**；两者同时：**{stats['n_both']} 条**",
        f"- 最高 OOS Calmar：**{stats['best_oos_calmar']:.4f}**（{stats['best_oos_calmar_name']}）",
        "", "## 逐轮多重比较校正（各轮内部 BH）", "",
        "| 轮次 | 方向 | n_trials | raw p<0.05 | BH 后显著 |",
        "|---|---|---|---|---|",
    ]
    for m in per_round:
        md.append(f"| {m['round']} | {m['desc']} | {m['n_trials']} | "
                  f"{m['n_sig_raw_0.05']} | {m['n_sig_bh']} |")
    md += [
        "", f"## 全局校正（{len(ROUNDS)} 轮视为一个搜索族）", "",
        f"- 方法：{rec['global_correction']['method']}，q={args.q}，status={rec['global_correction']['status']}",
        f"- 有 p 值的候选：{rec['global_correction']['n_with_p_value']} 条",
        f"- **校正后显著：{rec['global_correction']['n_reject']} 条**",
        f"- 口径敏感性（全部 vs_base_oos_p）：{rec['global_correction']['sensitivity_all_vs_base']}",
        f"- 解读：{rec['global_correction']['interpretation']}",
        "", "## 假阳性风险", "",
        f"- {rec['false_positive_risk']['note']}",
        "", "## 证伪分级纪律", "",
        f"- {stats['falsification_grading_note']}",
        "", "## 两条不得违反的纪律", "",
        f"- **holdout**：{rec['no_holdout_warning']}",
        f"- **尝试次数**：{rec['attempts_are_not_performance']}",
    ]
    (OUT / "r52_search_log.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"轮次 {len(ROUNDS) - len(missing)}/{len(ROUNDS)}"
          f"{'（缺 ' + ','.join(missing) + '）' if missing else ''}")
    print(f"尝试总数 {stats['n_attempts']} · OOS Calmar 区间 {stats['calmar_range']}")
    print(f"命中 10× 目标（Calmar≥{TARGET_CALMAR}）：{stats['n_hit_target_calmar']} 条")
    print(f"MDD 不劣化通过：{stats['n_mdd_pass']} 条 · 两者同时：{stats['n_both']} 条")
    print(f"最高 OOS Calmar：{stats['best_oos_calmar']:.4f}（{stats['best_oos_calmar_name']}）")
    print(f"全局 BH(q={args.q}) 校正后显著：{rec['global_correction']['n_reject']} 条")
    print("WROTE out/r52_search_log.json + out/r52_search_log.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
