"""R8 适用性③：换手与成本拖累。

锁定的语义（这是 v1 计划里被指出的 bug）：
- `COST_RT` 已经是「往返」成本（fees 0.0002 + slip 5bps，双边合计 0.0014）；
- 因此年化成本拖累 = (252/hold) * one_way_turnover * COST_RT，**不能再乘 2**。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


def test_annual_cost_drag_uses_round_trip_rate_directly():
    from r8_turnover import annual_cost_drag

    # 100% 换手、20 日持有、COST_RT=0.0014（已是往返）→ 12.6 × 0.0014 = 1.764%
    assert abs(annual_cost_drag(one_way=1.0, hold=20, cost_rt=0.0014) - 0.01764) < 1e-12
    assert abs(annual_cost_drag(one_way=0.5, hold=20, cost_rt=0.0014) - 0.00882) < 1e-12
    # 若有人误乘 2，会得到 3.528%，本测试就是拦这个
    assert abs(annual_cost_drag(1.0, 20, 0.0014) - 0.03528) > 1e-6


def test_annual_cost_drag_scales_with_hold():
    from r8_turnover import annual_cost_drag

    assert abs(annual_cost_drag(1.0, 40, 0.0014) - 0.00882) < 1e-12
    assert abs(annual_cost_drag(1.0, 10, 0.0014) - 0.03528) < 1e-12


def test_one_way_turnover_from_picks():
    """相邻两期 top-50 更换比例：完全相同 → 0，完全不相交 → 1。"""
    from r8_turnover import one_way_turnover

    a = [f"S{i:03d}" for i in range(50)]
    b = [f"S{i:03d}" for i in range(50)]
    assert one_way_turnover(a, b) == 0.0

    c = [f"T{i:03d}" for i in range(50)]
    assert one_way_turnover(a, c) == 1.0

    d = a[:25] + c[:25]
    assert abs(one_way_turnover(a, d) - 0.5) < 1e-12


def test_one_way_turnover_handles_unequal_sizes():
    """语义：单次换手 = 当期持仓中新进标的的比例。"""
    from r8_turnover import one_way_turnover

    assert one_way_turnover([], ["A"]) == 1.0          # 从空仓到建仓 = 全新
    assert one_way_turnover(["A", "B"], ["A"]) == 0.0  # 当期只有 A，且 A 本来就有
    assert one_way_turnover(["A"], ["A", "B"]) == 0.5  # 当期 2 只，1 只新进
