"""R11 · 生产配置 ≡ 审计配置（D3 回归测试）。

审查发现的实质缺陷：`scripts/final_orders.py` 曾用 `icw_small` 分数 + 单闸门
（breadth 0.55/0.40），实测 OOS **+11.12% / MDD −13.47% / Calmar 0.826**；
而被审计的定稿是 `w20` 分数 + 双闸门，OOS **+15.54% / MDD −6.80% / Calmar 2.285**。
即「按生产指令下单，风险是审计报告的两倍」。

本测试锁死：生产脚本的分数文件、持仓数、闸门常量必须全部等于审计口径。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))


def _load_final_orders():
    import importlib

    import final_orders

    return importlib.reload(final_orders)


def test_d3_production_score_matches_audit():
    """生产用的分数文件必须是审计用的那个（w20），不能是 icw_small。"""
    fo = _load_final_orders()
    assert fo.FINAL_SCORE == "_score_icw_w20.npy", (
        f"生产分数文件是 {fo.FINAL_SCORE}，审计口径是 _score_icw_w20.npy（D3 回归）")
    assert "icw_small" not in fo.FINAL_SCORE, "生产仍在使用已作废的 icw_small 分数"


def test_d3_production_gate_matches_audit_constants():
    """生产的闸门常量必须直接取自 audit_r7，不能写死另一套。"""
    import audit_r7 as audit

    fo = _load_final_orders()
    assert fo.FINAL_B_HI == audit.B_HI, f"B_HI {fo.FINAL_B_HI} != 审计 {audit.B_HI}"
    assert fo.FINAL_B_LO == audit.B_LO, f"B_LO {fo.FINAL_B_LO} != 审计 {audit.B_LO}"
    assert fo.FINAL_L1 == audit.L1, f"L1 {fo.FINAL_L1} != 审计 {audit.L1}"
    assert fo.FINAL_M == audit.M_POS, f"M {fo.FINAL_M} != 审计 {audit.M_POS}"


def test_d3_production_uses_audit_gate_function():
    """生产脚本必须调用 audit.gate_indep，而不是自己实现一套暴露逻辑。"""
    src = (BRIDGE / "scripts" / "final_orders.py").read_text(encoding="utf-8")
    assert "audit.gate_indep(" in src, "生产未调用 audit.gate_indep（D3 回归：两套实现）"
    assert "overlay_weights" not in src, "生产仍在用 adaptive_lab 的单闸门 overlay"


def test_d4_stale_check_exists():
    """D4：出指令前必须有 stale 检查，数据落后超过 HOLD 就报错。"""
    src = (BRIDGE / "scripts" / "final_orders.py").read_text(encoding="utf-8")
    assert "STALE" in src, "缺少 stale 检查（D4）"
    assert "lag_days > HOLD" in src, "stale 阈值不是 HOLD"
