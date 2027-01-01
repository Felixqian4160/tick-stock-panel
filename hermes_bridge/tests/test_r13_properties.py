"""R13 一、扩大属性测试：既有 bug 的第二个/第三个变体（不同参数/形状/边界）。

对应 R9/R11 的 bug ID 见 `tests/test_properties_*.py` 与 `AUDIT_R9.md`。
每条断言统一为「对任意输入该性质成立」，用固定种子的随机采样循环，
跑在 `../backend/.venv`（numpy + polars）。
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

rng = np.random.default_rng(20261219)


# ───────────────── #10 整手：第二/第三变体 ─────────────────

def test_10v2_lot_shares_extreme_capital():
    """任意大资金（至 1e12）下股数仍是 100 的整数倍。"""
    from r8_lot_audit import lot_shares

    for cap in [1e3, 1e6, 1e9, 1e12]:
        for px in [0.01, 0.5, 3.7, 300.0, 5000.0]:
            q = lot_shares(cap, px)
            assert q % 100 == 0 and q >= 0


def test_10v3_lot_shares_nan_inf_price_returns_zero():
    from r8_lot_audit import lot_shares

    for px in [float("nan"), float("inf"), float("-inf"), 0.0, -1.0]:
        assert lot_shares(1e6, px) == 0


def test_10v4_lot_shares_never_exceeds_target():
    """整手向下取整 ⇒ 买入金额 ≤ 目标金额。"""
    from r8_lot_audit import lot_shares

    for _ in range(2000):
        cap = float(rng.uniform(1, 1e9))
        px = float(rng.uniform(0.1, 3000))
        q = lot_shares(cap, px)
        assert q * px <= cap + 1e-6


def test_10v5_lot_shares_monotone_in_capital():
    from r8_lot_audit import lot_shares

    for _ in range(500):
        px = float(rng.uniform(0.5, 500))
        c1 = float(rng.uniform(1e3, 1e8))
        c2 = c1 * float(rng.uniform(1.01, 3.0))
        assert lot_shares(c2, px) >= lot_shares(c1, px)


# ───────────────── #21 有效暴露：第二/第三变体 ─────────────────

def test_21v2_effective_exposure_bounded_many_shapes():
    from r8_lot_audit import effective_exposure

    for _ in range(400):
        n = int(rng.integers(1, 90))
        m = int(rng.integers(1, 61))
        px = rng.uniform(0.5, 800, size=n)
        cap = float(10 ** rng.uniform(4, 9))
        w = float(rng.uniform(0.05, 1.0))
        r = effective_exposure(cap, w, m, px)
        assert r["achieved_w"] <= w + 1e-9
        assert r["achieved_w"] >= 0


def test_21v3_effective_exposure_price_subset_truncation():
    """price 不止 slots 只时，超出部分不得被买入（不得超配）。"""
    from r8_lot_audit import effective_exposure

    px = np.array([10.0] * 30 + [1e6] * 30)   # 后 30 只买不起
    r = effective_exposure(1e6, 1.0, 30, px)
    assert r["achieved_w"] <= 1.0 + 1e-9


def test_21v4_effective_exposure_monotone_in_capital_small():
    from r8_lot_audit import effective_exposure

    px = rng.uniform(5, 100, size=30)
    w = []
    for cap in [1e5, 3e5, 1e6, 3e6, 1e7]:
        w.append(effective_exposure(cap, 0.5, 30, px)["achieved_w"])
    assert all(w[i] <= w[i + 1] + 1e-9 for i in range(len(w) - 1))


# ───────────────── #13 MDD：第二/第三变体 ─────────────────

def test_13v2_mdd_reflects_first_day_loss():
    import audit_r7 as a

    dates = np.array([f"2025-01-{i:02d}" for i in range(1, 21)])
    p = np.full(20, -0.05)
    m = a.m_metrics(p, dates, "2025-01-01", "2025-01-31")
    assert m["mdd"] < -0.05 * 2          # 初始 NAV=1 已前置，首日亏也在 MDD 内


def test_13v3_mdd_never_positive():
    import audit_r7 as a

    dates = np.array([f"2025-01-{i:02d}" for i in range(1, 31)])
    for _ in range(100):
        p = rng.normal(0.001, 0.02, size=30)
        m = a.m_metrics(p, dates, "2025-01-01", "2025-01-31")
        assert m["mdd"] <= 1e-12


def test_13v4_metrics_too_short_returns_none():
    import audit_r7 as a

    dates = np.array(["2025-01-01", "2025-01-02"])
    m = a.m_metrics(np.array([0.01, 0.02]), dates, "2025-01-01", "2025-01-31")
    assert m["cagr"] is None and m["mdd"] is None


# ───────────────── vol ─────────────────

def test_vol_v2_never_negative():
    import audit_r7 as a

    ret = rng.normal(0, 0.02, size=(200, 5))
    v = a.stock_vol_indep(ret, 60)
    f = v[np.isfinite(v)]
    assert (f >= 0).all()


def test_vol_v3_lag_causality():
    """vol[t] 只依赖 ret[:t]（扰动 t 之后不变）。"""
    import audit_r7 as a

    ret = rng.normal(0, 0.02, size=(120, 4))
    v1 = a.stock_vol_indep(ret, 60)
    ret2 = ret.copy()
    ret2[80:] = rng.normal(0, 0.05, size=(40, 4))
    v2 = a.stock_vol_indep(ret2, 60)
    assert np.array_equal(v1[:80], v2[:80], equal_nan=True)


def test_vol_v4_all_nan_input_is_all_nan():
    import audit_r7 as a

    ret = np.full((100, 3), np.nan)
    v = a.stock_vol_indep(ret, 60)
    assert np.isnan(v).all()


# ───────────────── gate ─────────────────

def test_gate_v2_values_in_closed_set():
    import audit_r7 as a

    ny = 400
    br = rng.uniform(0, 1, size=ny)
    mom = rng.normal(0, 0.05, size=ny)
    w = a.gate_indep(br, mom)
    vals = set(np.round(w[np.isfinite(w)], 6))
    assert vals <= {0.0, a.L1, 1.0}


def test_gate_v3_t_minus_one_causality():
    import audit_r7 as a

    ny = 300
    br = rng.uniform(0.1, 0.9, size=ny)
    mom = rng.normal(0, 0.05, size=ny)
    w1 = a.gate_indep(br, mom)
    br2 = br.copy()
    mom2 = mom.copy()
    br2[200:] = rng.uniform(0.1, 0.9, size=ny - 200)
    mom2[200:] = rng.normal(0, 0.05, size=ny - 200)
    w2 = a.gate_indep(br2, mom2)
    assert np.array_equal(w1[:201], w2[:201], equal_nan=True)


def test_gate_v4_high_threshold_never_worse():
    """l1 更大 ⇒ 同一输入下暴露逐点 ≥。"""
    import audit_r7 as a

    ny = 300
    br = rng.uniform(0.1, 0.9, size=ny)
    mom = rng.normal(0, 0.05, size=ny)
    w_lo = a.gate_indep(br, mom, l1=0.2)
    w_hi = a.gate_indep(br, mom, l1=0.4)
    m = np.isfinite(w_lo) & np.isfinite(w_hi)
    assert (w_hi[m] >= w_lo[m]).all()


# ───────────────── exposure_indep ─────────────────

def test_exposure_v2_constant_weight_has_no_cost():
    import audit_r7 as a

    port = rng.normal(0, 0.01, size=100)
    w = np.ones(100)
    out = a.exposure_indep(port, w)
    assert np.allclose(out[1:], port[1:], atol=1e-15)


def test_exposure_v3_cost_equals_abs_diff():
    import audit_r7 as a

    port = np.zeros(200)
    w = rng.choice([0.0, 0.3, 1.0], size=200)
    out = a.exposure_indep(port, w, cost=0.0014)
    dw = np.abs(np.diff(np.r_[1.0, w]))
    assert np.allclose(out, -0.0014 * dw, atol=1e-15)


def test_exposure_v4_zero_portfolio_zero_return_if_w_zero():
    import audit_r7 as a

    port = np.zeros(50)
    w = np.zeros(50)
    out = a.exposure_indep(port, w)
    assert abs(out[0] + 0.0014) < 1e-12   # 从 1.0 变到 0 扣一次成本
    assert np.allclose(out[1:], 0, atol=1e-15)


# ───────────────── simulate_indep_pretty ─────────────────

def test_sim_pretty_v2_raises_on_nan():
    import audit_r7 as a

    x = np.zeros((10, 3))
    x[2, 1] = np.nan
    W = np.zeros((10, 3))
    cd = np.zeros(10, dtype=bool)
    with pytest.raises(ValueError):
        a.simulate_indep_pretty(x, W, cd)


def test_sim_pretty_v3_linearity_without_cost():
    import audit_r7 as a

    x = rng.normal(0, 0.01, size=(50, 10))
    W = np.zeros((50, 10))
    W[:, :5] = 0.2
    cd = np.zeros(50, dtype=bool)
    p1 = a.simulate_indep_pretty(x, W, cd)
    p2 = a.simulate_indep_pretty(2 * x, W, cd)
    assert np.allclose(p2, 2 * p1, atol=1e-15)


def test_sim_pretty_v4_cost_on_cost_days_only():
    import audit_r7 as a

    x = np.zeros((30, 4))
    W = np.zeros((30, 4))
    W[5, 0] = 1.0
    cd = np.zeros(30, dtype=bool)
    cd[5] = True
    p = a.simulate_indep_pretty(x, W, cd)
    assert abs(p[5] + a.COST_RT) < 1e-15 and np.allclose(np.delete(p, 5), 0)


# ───────────────── weight matrix ─────────────────

def test_wmatrix_v2_rows_sum_zero_or_one():
    import audit_r7 as a

    score = rng.normal(size=(80, 20))
    score[rng.random((80, 20)) < 0.3] = np.nan
    vol = rng.uniform(0.01, 0.1, size=(80, 20))
    W, _cd = a.build_weight_matrix(score, 0, 10, vol, "invvol")
    s = W.sum(axis=1)
    assert np.allclose(s[(s > 1e-12)], 1.0, atol=1e-12)
    assert (np.abs(s) < 1e-12).sum() > 0


def test_wmatrix_v3_no_weight_on_nan_score():
    import audit_r7 as a

    score = rng.normal(size=(80, 20))
    score[:, :5] = np.nan
    vol = rng.uniform(0.01, 0.1, size=(80, 20))
    W, _ = a.build_weight_matrix(score, 0, 10, vol, "equal")
    assert (W[:, :5] == 0).all()


def test_wmatrix_v4_count_never_exceeds_m():
    import audit_r7 as a

    score = rng.normal(size=(80, 20))
    vol = rng.uniform(0.01, 0.1, size=(80, 20))
    for m in (1, 3, 7, 20):
        W, _ = a.build_weight_matrix(score, 0, m, vol, "invvol")
        assert (W > 0).sum(axis=1).max() <= m


# ───────────────── prepare_ret / wm_cached ─────────────────

def test_prepare_ret_v2_idempotent_and_nan_free():
    import audit_r7 as a

    ret = rng.normal(0, 0.01, size=(100, 5))
    ret[rng.random((100, 5)) < 0.1] = np.nan
    x = a.prepare_ret(ret)
    assert not np.isnan(x).any()
    assert np.array_equal(a.prepare_ret(x), x)


def test_wm_cached_v2_matches_direct_for_various_params():
    import audit_r7 as a

    score = rng.normal(size=(80, 20))
    vol = rng.uniform(0.01, 0.1, size=(80, 20))
    for mode in ("invvol", "equal"):
        for off in (0, 2, 4):
            for m in (5, 10):
                a._WM_CACHE.clear()
                Wc, cc = a.wm_cached(score, off, m, vol, mode)
                Wd, cdd = a.build_weight_matrix(score, off, m, vol, mode)
                assert np.array_equal(Wc, Wd) and np.array_equal(cc, cdd)


# ───────────────── signal resolve ─────────────────

def test_signal_v2_ambiguous_kind_both_never_buy():
    from bridge.signals import SignalDef, resolve_side

    for sid in ["sig_alpha", "x_y", "signal_123"]:
        s = SignalDef(id=sid, name=sid, kind="both", timeframe="1d", column=None)
        assert resolve_side(s) is None


def test_signal_v3_explicit_kind_maps_direction():
    from bridge.signals import SignalDef, resolve_side

    e = SignalDef(id="entry_alpha", name="e", kind="entry", timeframe="1d", column=None)
    x = SignalDef(id="exit_alpha", name="x", kind="exit", timeframe="1d", column=None)
    assert resolve_side(e) == "buy" and resolve_side(x) == "sell"


# ───────────────── score 矩阵边界 ─────────────────

def test_score_matrix_has_no_inf():
    f = HERE / "out" / "_score_icw_w20_i19fix.npy"
    if not f.exists():
        pytest.skip("缺 score 矩阵")
    s = np.load(f)
    assert not np.isinf(s).any()
    assert np.nanmax(np.abs(s[np.isfinite(s)])) < 1e6
