"""R13 三、新 bug 搜索：本轮找到 7 条新 bug（R13-NB1..NB7），每条一个回归测试。

| ID | 位置 | 症状 |
|---|---|---|
| NB1 | audit_r7.gate_indep / stock_vol_indep | 空轴（ny=0）返回长度 1 / (1,0) |
| NB2 | r8_lot_audit.effective_exposure | m_pos=0 时 slots=max(1,..)=1 → 仍买 1 只 exposure=0.5 |
| NB3 | audit_r7.stock_vol_indep | n<2 除零 → NaN 乱值（无守卫） |
| NB4 | audit_r7.gate_indep | l1>1 时不报错 → w>1（违反无杠杆 I1） |
| NB5 | audit_r7.wm_cached | key 不含 HOLD → 改 HOLD 后命中旧矩阵（stale） |
| NB6 | audit_r7.build_weight_matrix | m_pos=-1 时 argsort 负切片 → 59 只（应 0 只） |
| NB7 | audit_r7.m_metrics | 输入含 NaN → 静默返回 mdd=nan（应显式报错） |
"""

# ruff: noqa: N806
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

HERE = Path(__file__).resolve().parents[1]
for p in (HERE, HERE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_r7 as a  # noqa: E402


def test_nb1_empty_axis_shapes():
    assert a.gate_indep(np.array([]), np.array([])).shape == (0,)
    assert a.stock_vol_indep(np.zeros((0, 0)), 60).shape == (0, 0)


def test_nb2_effective_exposure_zero_slots():
    from r8_lot_audit import effective_exposure

    r = effective_exposure(1e6, 0.5, 0, np.array([10.0, 20.0]))
    assert r["achieved_w"] == 0.0


def test_nb3_vol_window_less_than_2():
    v = a.stock_vol_indep(np.random.default_rng(1).normal(size=(40, 3)), 1)
    assert np.isnan(v).all()


def test_nb4_gate_l1_out_of_range_raises():
    with pytest.raises(ValueError):
        a.gate_indep(np.full(30, 0.5), np.zeros(30), l1=1.5)


def test_nb5_wm_cached_key_includes_hold(monkeypatch):
    score = np.random.default_rng(1).normal(size=(60, 5))
    vol = np.ones((60, 5)) * 0.02
    a._WM_CACHE.clear()
    a.wm_cached(score, 0, 2, vol)
    monkeypatch.setattr(a, "HOLD", 10)
    w_direct, _ = a.build_weight_matrix(score, 0, 2, vol)
    w_cached, _ = a.wm_cached(score, 0, 2, vol)
    assert np.array_equal(w_direct, w_cached)


def test_nb6_weight_matrix_negative_m_returns_zero():
    score = np.random.default_rng(1).normal(size=(60, 5))
    vol = np.ones((60, 5)) * 0.02
    W, cd = a.build_weight_matrix(score, 0, -1, vol)
    assert (W == 0).all() and not cd.any()


def test_nb7_m_metrics_non_finite_raises():
    dates = np.array([f"2025-01-{i:02d}" for i in range(1, 31)])
    p = np.full(30, 0.001)
    p[5] = np.nan
    with pytest.raises(ValueError):
        a.m_metrics(p, dates, "2025-01-01", "2025-12-31")
