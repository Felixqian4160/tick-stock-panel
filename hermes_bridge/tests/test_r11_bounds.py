"""R11 ①：收益 ×10 上界的性质测试（目标 190%）。

锁死三件事，防止报告把「近似」写成「精确」：
  1. B0 是恒真上界，但它**不排除** 190%（不得用它宣称不可达）。
  2. B1 **线性依赖** sigma_p ⇒ 不是严格上界；给出 sigma_p 临界值。
  3. B2 用实测 tail IC ⇒ 才是排除 190% 的那一层。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import r9_bounds as rb  # noqa: E402

TARGET = 190.0
BOUNDS = json.loads((BRIDGE / "out" / "r11_bounds.json").read_text(encoding="utf-8"))


def test_b0_is_strict_but_does_not_exclude_target():
    """B0（oracle）恒真，但数值远大于 190% ⇒ 不得用它宣称 10× 不可达。"""
    assert BOUNDS["B0_excludes_target"] is False
    assert BOUNDS["B0_structural_oracle_cagr_pct"] > TARGET


def test_b1_is_not_a_strict_bound():
    """B1 必须自报 is_strict_bound=False，且给出 sigma_p 临界值与倍数。"""
    b1 = BOUNDS["B1"]
    assert b1["is_strict_bound"] is False
    assert b1["sigma_p_critical_for_target"] > 0
    assert b1["sigma_p_multiple_needed"] > 0


def test_b1_is_linear_in_sigma_p():
    """B1 = IR_ceiling(1) * sigma_p，对 sigma_p 严格线性（性质测试，任意输入）。"""
    ir = rb.ir_ceiling(1.0, 50, 20)
    for sig in (0.05, 0.1, 0.2221, 0.5, 1.0):
        assert rb.b1_cagr(1.0, 50, 20, sig) == pytest.approx(ir * sig, rel=0, abs=1e-15)


def test_ir_ceiling_rejects_illegal_ic():
    """IC 是相关系数：>1 或 <0 必须抛错，不得静默截断。"""
    with pytest.raises(ValueError):
        rb.ir_ceiling(1.5, 50, 20)
    with pytest.raises(ValueError):
        rb.ir_ceiling(-0.1, 50, 20)


def test_b2_tail_excludes_target_and_linear_does_not():
    """B2 用 tail 口径才排除 190%；linear 口径对 U 型分布不适用（值为负→截零）。"""
    b2 = BOUNDS["B2"]
    assert b2["ic_tail"] > 0
    assert b2["cagr_ceiling_max_pct"] < TARGET, "B2 必须排除 190%"
    assert b2["ic_linear"] < 0, "全截面线性 IC 为负（U 型因子族），必须如实报"


def test_verdict_matches_written_criteria():
    """判定必须是「结构可达但现实不可达」，且 action 指向逼近 B2。"""
    assert BOUNDS["verdict"] == "R-结构可达但现实不可达"
    assert "B2" in BOUNDS["action"]


def test_required_sharpe_and_ic_consistency():
    """所需 IC = 所需 Sharpe / IR_ceiling，且必须落在 (0,1] 才算合法目标。"""
    req = BOUNDS["required"]
    assert req["ic_needed_at_base_config"] == pytest.approx(
        req["sharpe_at_sigma_base"] / BOUNDS["B1"]["ir_ceiling_ic1"], rel=1e-12)
    assert 0 < req["ic_needed_at_base_config"] <= 1.0
    assert req["ic_is_valid_correlation"] is True
