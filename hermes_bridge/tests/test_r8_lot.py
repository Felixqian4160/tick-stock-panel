"""R8 适用性①：整手（100 股）约束下的真实可执行性。

锁定的语义：
- 目标金额按 100 股整手向下取整；不足一手 → 该标的不成交（记为买不起）；
- 实际暴露永远不超过名义暴露（向下取整只会更低）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


def test_lot_shares_floors_to_100():
    from r8_lot_audit import lot_shares

    assert lot_shares(3420.0, 50.0) == 0          # 68 股 → 0 手
    assert lot_shares(3420.0, 20.0) == 100        # 171 股 → 1 手
    assert lot_shares(10000.0, 9.99) == 1000      # 1001 股 → 10 手
    assert lot_shares(0.0, 10.0) == 0
    assert lot_shares(1000.0, float("nan")) == 0
    assert lot_shares(1000.0, 0.0) == 0
    assert lot_shares(-5.0, 10.0) == 0


def test_effective_exposure_counts_unaffordable():
    from r8_lot_audit import effective_exposure

    a = effective_exposure(500_000.0, 0.342, 50, np.full(50, 50.0))
    assert a["n_unaffordable"] == 50
    assert a["achieved_w"] == 0.0

    b = effective_exposure(500_000.0, 0.342, 50, np.full(50, 1.0))
    assert b["n_unaffordable"] == 0
    assert 0.30 < b["achieved_w"] <= 0.342


def test_achieved_never_exceeds_target():
    from r8_lot_audit import effective_exposure

    for cap in (1e5, 5e5, 1e7, 1e9):
        for price in (1.0, 7.7, 33.3, 250.0):
            r = effective_exposure(cap, 0.342, 50, np.full(50, price))
            assert r["achieved_w"] <= 0.342 + 1e-12


def test_nan_prices_are_skipped():
    from r8_lot_audit import effective_exposure

    px = np.array([10.0] * 49 + [np.nan])
    r = effective_exposure(1e7, 0.342, 50, px)
    assert r["n_total"] == 49
    assert r["n_unaffordable"] == 0
