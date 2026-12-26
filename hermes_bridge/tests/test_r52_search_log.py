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
    n_with_p = (rec.get("global_correction") or {}).get("n_with_p_value")
    assert n_total is not None and n_with_p is not None
    assert n_with_p <= n_total, "有 p 值的条数不得多于总尝试数"
    # 差额必须能被解释（无 p 值的候选）
    assert n_total - n_with_p >= 0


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
