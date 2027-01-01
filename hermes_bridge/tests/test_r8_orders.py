"""R8 落地：整手感知的指令生成器。

锁定语义：
- 每笔股数必须是 100 的整数倍；
- 现金不能为负；
- 买不起的标的不生成指令，计入 n_dropped；
- 逆波动权重先归一化（和不为 1 也一致；全零/全 NaN 退回等权）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


def test_orders_are_100_share_lots_and_cash_non_negative():
    from r8_orders import build_orders

    out = build_orders(capital=500_000.0, exposure=1.0,
                       picks=[("000001.SZ", 10.0), ("600000.SH", 50.0)], invvol=[0.6, 0.4])
    assert out["instructions"], "应当生成指令"
    for o in out["instructions"]:
        assert o["qty"] % 100 == 0
        assert o["qty"] > 0
    assert out["cash_after"] >= 0.0


def test_unaffordable_names_are_dropped_and_counted():
    from r8_orders import build_orders

    out = build_orders(capital=20_000.0, exposure=1.0,
                       picks=[("600519.SH", 1500.0)], invvol=[1.0])
    assert out["instructions"] == []
    assert out["n_dropped"] == 1


def test_weights_normalized_when_invvol_not_summing_to_one():
    from r8_orders import build_orders

    a = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [1.0, 1.0])
    b = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [5.0, 5.0])
    assert [o["value"] for o in a["instructions"]] == [o["value"] for o in b["instructions"]]


def test_degenerate_weights_fall_back_to_equal():
    from r8_orders import build_orders

    c = build_orders(1_000_000.0, 1.0, [("A", 10.0), ("B", 20.0)], [0.0, 0.0])
    assert len(c["instructions"]) == 2
    # 等权：单只目标金额 ≈ capital*exposure/2
    assert abs(c["instructions"][0]["target_value"] - 500_000.0) < 1e-6


def test_exposure_zero_means_all_cash():
    from r8_orders import build_orders

    out = build_orders(1_000_000.0, 0.0, [("A", 10.0)], [1.0])
    assert out["instructions"] == []
    assert out["cash_after"] == 1_000_000.0


def test_partial_exposure_scales_target_value():
    from r8_orders import build_orders

    out = build_orders(1_000_000.0, 0.3, [("A", 10.0)], [1.0])
    assert abs(out["instructions"][0]["target_value"] - 300_000.0) < 1e-6
    assert out["cash_after"] > 0
