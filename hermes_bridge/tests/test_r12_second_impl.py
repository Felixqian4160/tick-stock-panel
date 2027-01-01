"""R12-B：真·双实现互验（cohort 式 vs 矩阵式）的回归测试。

R11 的 S1 是快照对拍（读 out/result_r5.json），不是真正的独立实现。
本测试锁定 R12 的 cohort 实现与 audit_r7 的矩阵实现在同一输入下逐项一致。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import audit_r7 as a  # noqa: E402
import r12_second_impl as s  # noqa: E402


def _synth(ny: int = 260, ns: int = 36, seed: int = 3):
    rng = np.random.default_rng(seed)
    score = rng.normal(size=(ny, ns))
    score[rng.random((ny, ns)) < 0.3] = np.nan          # 部分缺失
    ret = rng.normal(0, 0.02, size=(ny, ns))
    ret[rng.random((ny, ns)) < 0.02] = np.nan           # 少量 NaN 收益
    x = np.where(np.isnan(ret), 0.0, ret)
    return score, ret, x


def test_vol_second_matches_audit():
    _score, ret, _ = _synth()
    v1 = a.stock_vol_indep(ret, 60)
    v2 = s.vol_second(ret, 60)
    m = np.isfinite(v1) & np.isfinite(v2)
    assert m.sum() > 1000
    assert np.nanmax(np.abs(v1[m] - v2[m])) < 1e-12


def test_gate_second_matches_audit():
    rng = np.random.default_rng(5)
    ny = 300
    br = rng.uniform(0.1, 0.9, size=ny)
    mom = rng.normal(0, 0.05, size=ny)
    w1 = a.gate_indep(br, mom)
    w2 = s.gate_second(br, mom)
    assert np.array_equal(w1, w2, equal_nan=True)


@pytest.mark.parametrize("offset", [0, 1, 2, 3, 4])
@pytest.mark.parametrize("mode", ["invvol", "equal"])
def test_cohort_matches_matrix(offset, mode):
    score, ret, x = _synth(seed=11)
    vol = a.stock_vol_indep(ret, 60)
    wmat, cd = a.wm_cached(score, offset, a.M_POS, vol, mode)
    p1 = a.simulate_indep_pretty(x, wmat, cd)
    p2 = s.sim_cohort(score, x, vol, offset, mode=mode)
    assert np.abs(p1 - p2).max() < 1e-12, f"{mode} offset={offset} 差 {np.abs(p1 - p2).max()}"


# ── R13 扩容：更多 m / hold / l1 / vol 窗口 / 成本变体 ──

@pytest.mark.parametrize("m_pos", [5, 15, 30])
def test_cohort_matches_matrix_m(m_pos):
    score, ret, x = _synth(seed=13)
    vol = a.stock_vol_indep(ret, 60)
    wmat, cd = a.build_weight_matrix(score, 0, m_pos, vol, "invvol")
    p1 = a.simulate_indep_pretty(x, wmat, cd)
    p2 = s.sim_cohort(score, x, vol, 0, m_pos=m_pos)
    assert np.abs(p1 - p2).max() < 1e-12


@pytest.mark.parametrize("hold", [5, 10])
def test_cohort_matches_matrix_hold(hold, monkeypatch):
    score, ret, x = _synth(seed=17)
    vol = a.stock_vol_indep(ret, 60)
    monkeypatch.setattr(a, "HOLD", hold)
    wmat, cd = a.build_weight_matrix(score, 1, 20, vol, "equal")
    p1 = a.simulate_indep_pretty(x, wmat, cd)
    p2 = s.sim_cohort(score, x, vol, 1, m_pos=20, hold=hold, mode="equal")
    assert np.abs(p1 - p2).max() < 1e-12


@pytest.mark.parametrize("l1", [0.2, 0.4])
def test_gate_second_matches_audit_l1(l1, monkeypatch):
    rng = np.random.default_rng(21)
    ny = 300
    br = rng.uniform(0.1, 0.9, size=ny)
    mom = rng.normal(0, 0.05, size=ny)
    monkeypatch.setattr(s, "L1", l1)
    w1 = a.gate_indep(br, mom, l1=l1)
    w2 = s.gate_second(br, mom)
    assert np.array_equal(w1, w2, equal_nan=True)


@pytest.mark.parametrize("n", [20, 120])
def test_vol_second_matches_audit_n(n):
    _score, ret, _ = _synth()
    v1 = a.stock_vol_indep(ret, n)
    v2 = s.vol_second(ret, n)
    m = np.isfinite(v1) & np.isfinite(v2)
    assert np.nanmax(np.abs(v1[m] - v2[m])) < 1e-12


@pytest.mark.parametrize("cost", [0.0007, 0.0028])
def test_expose_second_cost_variant(cost):
    rng = np.random.default_rng(23)
    port = rng.normal(0, 0.01, size=150)
    w = rng.choice([0.0, 0.3, 1.0], size=150)
    assert np.abs(a.exposure_indep(port, w, cost=cost) - s.expose_second(port, w, cost=cost)).max() < 1e-15


def test_metrics_second_window_boundaries():
    rng = np.random.default_rng(29)
    p = rng.normal(0.0002, 0.01, size=500)
    dates = np.array([f"2025-{i // 28 + 1:02d}-{i % 28 + 1:02d}" for i in range(500)])
    for (st, en) in (("2025-01-01", "2025-06-30"), ("2025-07-01", "2026-01-28")):
        m1 = a.m_metrics(p, dates, st, en)
        m2 = s.metrics_second(p, dates, st, en)
        for k in ("cagr", "mdd", "sharpe", "calmar"):
            assert abs(m1[k] - m2[k]) < 1e-12


def test_expose_second_matches_audit():
    rng = np.random.default_rng(7)
    ny = 200
    port = rng.normal(0, 0.01, size=ny)
    w = rng.choice([0.0, 0.3, 1.0], size=ny)
    e1 = a.exposure_indep(port, w)
    e2 = s.expose_second(port, w)
    assert np.abs(e1 - e2).max() < 1e-15


def test_metrics_second_matches_audit():
    rng = np.random.default_rng(9)
    p = rng.normal(0.0003, 0.01, size=400)
    dates = np.array([f"2025-01-{(i % 28) + 1:02d}" for i in range(400)])
    dates = np.sort(dates)
    m1 = a.m_metrics(p, dates, "2025-01-01", "2025-12-31")
    m2 = s.metrics_second(p, dates, "2025-01-01", "2025-12-31")
    for k in ("cagr", "mdd", "sharpe", "calmar"):
        assert abs(m1[k] - m2[k]) < 1e-12


def test_second_impl_artifact_verdict():
    """真实数据的双实现结果必须落盘且一致。"""
    f = HERE / "out" / "r12_second_impl.json"
    assert f.exists(), "缺 out/r12_second_impl.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["verdict"].startswith("双实现一致"), d["verdict"]
    assert d["tolerance_policy"]["all_within_tol"] is True
    assert d["exp_max_abs_diff"] < 1e-12
    assert d["port_max_abs_diff"] < 1e-12
    assert d["oos_metric_max_abs_diff"] < 1e-12
    assert d["gate"]["max_abs_diff"] == 0.0
