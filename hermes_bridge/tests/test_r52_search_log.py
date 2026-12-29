# ruff: noqa: N802
"""R52 搜索日志与多重比较校正报告的回归测试。

锁定不变量：
  S1 只读：脚本不得重跑回测、不得写 TSP 状态
  S2 不把尝试次数当业绩：产物必须含该声明
  S3 holdout 警告：产物必须声明「未通过 holdout 不得合入」
  S4 证伪分级：必须声明单次失败只记 path 级、不升级
  S5 BH 实现正确：单调性 + 拒绝集边界（用已知样例对拍）
  S6 全局校正覆盖所有尝试：n_with_p_value + 无 p 值 = n_attempts
  S7 假阳性期望 = 0.05 × n_attempts
  S8 产物 schema 与目标未降级（target 仍为 13.30，不得被改写）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r52_search_log.py"
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))
import r52_search_log as sl  # noqa: E402


def _src() -> str:
    if not SCRIPT.is_file():
        pytest.skip("脚本不存在")
    return SCRIPT.read_text(encoding="utf-8")


def _rec() -> dict:
    p = OUT / "r52_search_log.json"
    if not p.is_file():
        pytest.skip("未跑过搜索日志")
    return json.loads(p.read_text(encoding="utf-8"))


# ── S1 只读 ─────────────────────────────────────────────────────
def test_S1_read_only():
    src = _src()
    for bad in ("simulate(", "run_backtest", "settle_day", "create_order",
                'method="POST"', "paperOrderCreate"):
        assert bad not in src, f"搜索日志不得重跑回测或写状态: {bad}"


# ── S2 尝试次数不是业绩 ─────────────────────────────────────────
def test_S2_attempts_not_performance():
    rec = _rec()
    assert "attempts_are_not_performance" in rec
    assert "预算" in rec["attempts_are_not_performance"]
    assert "不是业绩" in rec["attempts_are_not_performance"]


# ── S3 holdout 警告 ─────────────────────────────────────────────
def test_S3_holdout_warning_present():
    rec = _rec()
    w = rec.get("no_holdout_warning") or ""
    assert "holdout" in w.lower(), "必须声明 holdout 要求"
    assert "不得进入交付" in w or "不得合入" in w, "必须声明未通过 holdout 不得交付"


# ── S4 证伪分级 ─────────────────────────────────────────────────
def test_S4_falsification_grading():
    rec = _rec()
    n = (rec.get("summary") or {}).get("falsification_grading_note") or ""
    assert "path 级" in n, "必须声明单次失败只记 path 级"
    assert "不执行任何升级判定" in n or "不执行" in n, "本脚本不得升级证伪"


# ── S5 BH 实现正确性 ────────────────────────────────────────────
def test_S5_bh_known_example():
    """已知样例：p = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205]
    q=0.05, n=8 → BH 拒绝前 2 个（0.001, 0.008）。"""
    pvals = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205]
    r = sl.bh_fdr(pvals, q=0.05)
    assert r["n"] == 8
    assert r["n_reject"] == 2, f"期望拒绝 2 条，实得 {r['n_reject']}"
    assert set(r["rejected_idx"]) == {0, 1}


def test_S5_bh_all_insignificant():
    pvals = [0.5, 0.6, 0.7, 0.8, 0.9]
    r = sl.bh_fdr(pvals, q=0.10)
    assert r["n_reject"] == 0, "全不显著时不应有拒绝"


def test_S5_bh_empty():
    r = sl.bh_fdr([], q=0.10)
    assert r["n"] == 0 and r["n_reject"] == 0


def test_S5_bh_all_significant():
    pvals = [0.0001, 0.0002, 0.0003]
    r = sl.bh_fdr(pvals, q=0.10)
    assert r["n_reject"] == 3


# ── S6 全局校正覆盖 ─────────────────────────────────────────────
def test_S6_global_correction_coverage():
    rec = _rec()
    n_total = (rec.get("search_space") or {}).get("n_attempts_total")
    gc = rec.get("global_correction") or {}
    n_with_p = gc.get("n_with_p_value")
    assert n_total is not None and n_with_p is not None
    assert n_with_p <= n_total, "有 p 值的条数不得多于总尝试数"
    assert n_total - n_with_p >= 0
    # ★ B10 回归：源产物里确实有 p 值时，全局 BH 不得在空集上跑
    src_has_p = 0
    for fn in ("r34_external_results.json", "r35_valuation_results.json",
               "r36_express_results.json", "r37_forecast_results.json",
               "r38_behavioral_results.json", "r39_analyst_results.json",
               "r40_neutral_results.json", "r41_fullu_results.json",
               "r42_sw_results.json", "r43_event_results.json",
               "r44_notice_results.json", "r45_indcap_results.json"):
        p = OUT / fn
        if not p.is_file():
            continue
        for r in (json.loads(p.read_text(encoding="utf-8")).get("results") or []):
            if r.get("vs_base_oos_p") is not None or r.get("vs_C20_oos_p") is not None:
                src_has_p += 1
    if src_has_p > 0:
        assert n_with_p > 0, (
            f"源产物有 {src_has_p} 条可用 p 值，产物却报 n_with_p_value=0 "
            "—— 典型的 p 值字段名错配（B10）")
        assert gc.get("status") == "executed", "有 p 值时全局 BH 必须真执行，status 应为 executed"
        assert isinstance(gc.get("n_reject"), int), "执行后 n_reject 必须是整数"


def test_S6_not_executed_must_not_claim_zero():
    """空集不得宣称「0 条显著」：status=not_executed 时 n_reject 必须为 None。"""
    rec = _rec()
    gc = rec.get("global_correction") or {}
    if gc.get("status") == "not_executed" or (gc.get("n_with_p_value") or 0) == 0:
        assert gc.get("n_reject") is None, "未执行时 n_reject 必须为 None，不得写成 0"
        assert "未执行" in str(gc.get("interpretation") or ""), "未执行时文案必须说明"
    else:
        assert gc.get("n_reject") is not None


# ── S7 假阳性期望 ───────────────────────────────────────────────
def test_S7_expected_false_positive():
    rec = _rec()
    n = (rec.get("search_space") or {}).get("n_attempts_total")
    exp = (rec.get("false_positive_risk") or {}).get("expected_fp_at_0.05_if_all_null")
    assert exp is not None and n
    assert abs(exp - round(0.05 * n, 2)) < 0.02, f"假阳性期望应 ≈0.05×{n}={0.05*n}，实得 {exp}"


# ── S8 目标不得降级 ─────────────────────────────────────────────
def test_S8_target_not_downgraded():
    rec = _rec()
    t = rec.get("target") or {}
    assert abs(t.get("oos_calmar_target", 0) - 13.30) < 1e-6, "10× 目标不得被改写"
    assert abs(t.get("base_oos_calmar", 0) - 1.3297) < 1e-6, "基线 Calmar 不得被改写"
    assert "10×" in (t.get("note") or ""), "必须声明 10×"


def test_S8_schema_present():
    rec = _rec()
    assert rec.get("schema") == "tsp.r52_search_log.v1"
    for k in ("target", "search_space", "summary", "per_round_correction",
              "global_correction", "false_positive_risk", "rounds", "candidates"):
        assert k in rec, f"缺字段 {k}"


# ── S9 单一基线全局 BH（R60 补）──────────────────────────────────
def test_S9_unified_single_baseline_blocks_present():
    """必须同时给出两个「单一基线」口径，且覆盖数与拒绝数自洽。"""
    rec = _rec()
    gc = rec.get("global_correction") or {}
    c20 = gc.get("unified_single_baseline_vs_c20")
    base = gc.get("unified_single_baseline_vs_base")
    assert c20 is not None and base is not None, "缺单一基线全局 BH 块"
    assert c20["n_with_p_value"] >= c20["n_reject"]
    assert base["n_with_p_value"] >= base["n_reject"]


def test_S9_vs_c20_unified_is_single_baseline_and_partial_coverage():
    """vs_C20 统一口径：p 全部来自 vs_C20，但只覆盖 R43/R44/R45（30/120）。"""
    rec = _rec()
    gc = rec.get("global_correction") or {}
    c20 = gc.get("unified_single_baseline_vs_c20") or {}
    cands = rec.get("candidates") or []
    have = [c for c in cands if c.get("p_value_vs_c20") is not None]
    assert c20["n_with_p_value"] == len(have) == 30
    assert len(c20.get("missing_p_candidates") or []) == len(cands) - 30
    # 单一基线：被拒候选必须都真的带 vs_C20 p
    for name in c20.get("rejected_candidates") or []:
        row = [c for c in have if c["name"] == name]
        assert row, f"{name} 被拒但没有 vs_C20 p"
    # 覆盖不足必须写在 note 里，不得冒充全局结论
    assert "覆盖" in c20.get("note", "") and "不能替代全局口径" in c20.get("note", "")


def test_S9_vs_base_unified_covers_all_120():
    rec = _rec()
    gc = rec.get("global_correction") or {}
    base = gc.get("unified_single_baseline_vs_base") or {}
    cands = rec.get("candidates") or []
    have = [c for c in cands if c.get("p_value_vs_base") is not None]
    assert base["n_with_p_value"] == len(have) == len(cands)
    assert "不是主判据" in base.get("note", "")
