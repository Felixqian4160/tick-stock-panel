"""R13 一、边界用例：空输入 / 单元素 / 全 NaN / 极端值 / 停牌 / 涨跌停 /
跨年跨月 / 闰年 / 时区。"""

# ruff: noqa: N806
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

HERE = Path(__file__).resolve().parents[1]
for p in (HERE, HERE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_r7 as a  # noqa: E402

# ───────── 空输入 ─────────

def test_b_empty_m_metrics_returns_none():
    m = a.m_metrics(np.array([]), np.array([], dtype=str), "2025-01-01", "2025-12-31")
    assert m == {"cagr": None, "mdd": None, "sharpe": None, "calmar": None}


def test_b_empty_axis_preserves_shape():
    """空轴时长度必须仍为 0（不得被 np.r_ 拉成 1）。"""
    w = a.gate_indep(np.array([]), np.array([]))
    assert w.shape == (0,)
    v = a.stock_vol_indep(np.zeros((0, 0)), 60)
    assert v.shape == (0, 0)


def test_b_empty_prepare_ret_and_weight_matrix():
    x = a.prepare_ret(np.zeros((0, 5)))
    assert x.shape == (0, 5)
    W, cd = a.build_weight_matrix(np.zeros((0, 5)), 0, 5, np.zeros((0, 5)))
    assert W.shape == (0, 5) and cd.shape == (0,)


# ───────── 单元素 ─────────

def test_b_single_element_m_metrics():
    m = a.m_metrics(np.array([0.01]), np.array(["2025-01-02"]), "2025-01-01", "2025-12-31")
    assert m["cagr"] is None


def test_b_single_row_weight_matrix():
    score = np.array([[0.5, np.nan, 0.1]])
    vol = np.array([[0.02, 0.02, 0.02]])
    W, cd = a.build_weight_matrix(score, 0, 2, vol)
    assert W.shape == (1, 3) and not cd.any()
    assert (W == 0).all()


def test_b_single_symbol_universe():
    score = np.array([[1.0], [2.0], [3.0]])
    vol = np.ones((3, 1)) * 0.02
    W, cd = a.build_weight_matrix(score, 0, 5, vol)
    assert np.isclose(W[1, 0], 1.0) and cd[1]


# ───────── 全 NaN ─────────

def test_b_all_nan_vol_and_gate():
    ret = np.full((100, 4), np.nan)
    v = a.stock_vol_indep(ret, 60)
    assert np.isnan(v).all()
    w = a.gate_indep(np.full(100, np.nan), np.full(100, np.nan))
    assert np.all(w[np.isfinite(w)] == 0.0)


def test_b_all_nan_score_gives_no_weights():
    score = np.full((50, 4), np.nan)
    vol = np.ones((50, 4)) * 0.02
    W, cd = a.build_weight_matrix(score, 0, 2, vol)
    assert (W == 0).all() and not cd.any()


# ───────── 极端值 ±1e9 ─────────

def test_b_extreme_returns_no_exception():
    dates = np.array([f"2025-01-{i % 28 + 1:02d}" for i in range(30)])
    for r in (1e9, -1.0, 1.0):
        try:
            m = a.m_metrics(np.full(30, r), dates, "2025-01-01", "2025-12-31")
        except (OverflowError, FloatingPointError, ValueError) as e:  # pragma: no cover
            pytest.fail(f"极端收益 {r} 抛出 {e!r}")
        assert m["mdd"] is not None


def test_b_extreme_prices_lot():
    from r8_lot_audit import lot_shares

    assert lot_shares(1e9, 1e-9) % 100 == 0
    assert lot_shares(1e9, 1e9) == 0


# ───────── 停牌（NaN 收益） ─────────

def test_b_suspended_symbol_handled():
    ret = np.full((80, 3), 0.01)
    ret[:, 2] = np.nan              # 一只长期停牌
    x = a.prepare_ret(ret)
    assert np.all(x[:, 2] == 0.0)
    v = a.stock_vol_indep(ret, 60)
    assert np.isnan(v[:, 2]).all()


# ───────── 涨跌停（±10%） ─────────

def test_b_limit_moves_metrics():
    dates = np.array([f"2025-01-{i % 28 + 1:02d}" for i in range(30)])
    up = a.m_metrics(np.full(30, 0.10), dates, "2025-01-01", "2025-12-31")
    dn = a.m_metrics(np.full(30, -0.10), dates, "2025-01-01", "2025-12-31")
    assert up["mdd"] == 0.0 and dn["mdd"] < -0.9


# ───────── 跨年跨月 / 闰年 ─────────

def test_b_cross_year_boundary():
    dates = np.array(["2024-12-30", "2024-12-31", "2025-01-02", "2025-01-03"])
    m1 = a.m_metrics(np.full(4, 0.01), dates, "2024-12-01", "2024-12-31")
    m2 = a.m_metrics(np.full(4, 0.01), dates, "2025-01-01", "2025-12-31")
    assert m1["cagr"] is None and m2["cagr"] is None   # 都 <20 天


def test_b_leap_year_date_ok():
    dates = np.array(["2024-02-28", "2024-02-29", "2024-03-01"])
    m = a.m_metrics(np.full(3, 0.01), dates, "2024-02-01", "2024-02-29")
    assert m["cagr"] is None
    m2 = a.m_metrics(np.full(3, 0.01), dates, "2024-02-01", "2024-03-31")
    assert m2["cagr"] is None


# ───────── 时区 ─────────

def test_b_timezone_contract():
    from bridge.schema import Instruction, now_cst

    t = now_cst()
    assert t.tzinfo is not None
    instr = Instruction(
        symbol="000001.SZ", action="buy", qty_ratio=0.1,
        signal_source="tsp:strategy:x", strategy_version="v1", timestamp=t,
    )
    assert instr.timestamp.tzinfo is not None
    with pytest.raises(ValueError):
        Instruction(
            symbol="000001.SZ", action="buy", qty_ratio=0.1,
            signal_source="tsp:strategy:x", strategy_version="v1",
            timestamp=datetime(2026, 1, 1, 12, 0),
        )


# ───────── 退化输入（0 权重 / 负价） ─────────

def test_b_zero_weight_and_bad_prices():
    from r8_lot_audit import effective_exposure

    r = effective_exposure(1e6, 0.0, 50, np.array([10.0, 20.0]))
    assert r["achieved_w"] == 0.0
    r2 = effective_exposure(1e6, 0.5, 50, np.array([-1.0, 0.0, np.nan, 10.0]))
    assert 0 <= r2["achieved_w"] <= 0.5
