"""R9 上界推导的性质测试。

三条锁定的语义：
1. B0（结构上界）是**恒真**上界：非负权重、行和 <=1 的组合日收益 <= 当日个股最大收益。
   加了杠杆（行和 >1）必须违反它 —— 证明这个上界不是废话。
2. B1（宽度/IR 上界）依赖 sigma_p 取值，**不是**严格上界；IC 是相关系数故 IC<=1 恒真，
   IC>1 必须被拒绝。B1 越过 1554% 所需的 sigma_p 临界值必须可算。
3. B0 不排除 1554%：oracle 的数值必须远大于 1554%。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="需要 numpy：用 backend/.venv 运行")
pytest.importorskip("polars", reason="需要 polars：用 backend/.venv 运行")

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


# ───────────── B0：结构上界（恒真） ─────────────

def test_b0_structural_bound_holds_for_any_nonneg_underweight_portfolio():
    """I2：任意非负、权重行和 <=1 的组合，日收益 <= 当日个股最大收益。"""
    from r9_bounds import structural_bound_holds

    rng = np.random.default_rng(0)
    for _ in range(200):
        ret = rng.normal(0, 0.03, size=(20, 30))
        w = rng.random((20, 30))
        w = w / w.sum(axis=1, keepdims=True)      # 先归一，保证行和 == 1
        w = w * rng.random((20, 1))               # 再乘 [0,1) 的现金比例 ⇒ 行和 <= 1
        assert np.all(np.nansum(w, axis=1) <= 1.0 + 1e-12)
        assert structural_bound_holds(ret, w) is True


def test_b0_violated_by_leverage():
    """加杠杆（行和 >1）必须违反 B0 —— 说明它不是空不等式。"""
    from r9_bounds import structural_bound_holds

    ret = np.array([[0.01, -0.02]])
    w = np.array([[3.0, 3.0]])                    # 行和 = 6 > 1
    assert structural_bound_holds(ret, w) is False


def test_b0_rejects_negative_weights():
    """负权重（做空）不满足 B0 前提。"""
    from r9_bounds import structural_bound_holds

    ret = np.array([[0.01, 0.02]])
    w = np.array([[2.0, -1.0]])                   # 行和 = 1，但有负权重
    assert structural_bound_holds(ret, w) is False


def test_b0_oracle_cagr_matches_analytic():
    """完美预知·每日单票：CAGR = prod(1+max)^(252/T) - 1。"""
    from r9_bounds import oracle_cagr

    ret = np.zeros((252, 5))
    ret[:, 0] = 0.001                             # 每天 +0.1%
    got = oracle_cagr(ret)
    assert abs(got - (1.001 ** 252 - 1)) < 1e-9


def test_b0_oracle_is_far_above_target():
    """B0 必须远大于 1554%（即 B0 不排除 1554%）。"""
    from r9_bounds import oracle_cagr

    rng = np.random.default_rng(1)
    ret = rng.normal(0.0, 0.05, size=(504, 200))
    assert oracle_cagr(ret) > 15.54


# ───────────── B1：宽度上界（依赖 sigma_p，非严格上界） ─────────────

def test_b1_ir_ceiling_is_sqrt_breadth():
    """IC=1（相关系数上界）时 IR_ceiling = sqrt(M*252/hold)。"""
    from r9_bounds import ir_ceiling

    assert abs(ir_ceiling(ic=1.0, m_pos=50, hold=20) - np.sqrt(50 * 252 / 20)) < 1e-12
    assert abs(ir_ceiling(ic=1.0, m_pos=50, hold=20) - 25.0998) < 1e-3


def test_b1_rejects_ic_above_one():
    """IC 是相关系数 ⇒ IC > 1 必须拒绝（这是恒真约束，不是估计）。"""
    from r9_bounds import ir_ceiling

    with pytest.raises(ValueError):
        ir_ceiling(ic=1.5, m_pos=50, hold=20)
    with pytest.raises(ValueError):
        ir_ceiling(ic=-0.1, m_pos=50, hold=20)


def test_b1_critical_sigma_p_is_computable():
    """B1 越过 1554% 所需的 sigma_p 临界值：sigma_p_crit = 15.54 / IR_ceiling。"""
    from r9_bounds import critical_sigma_p

    got = critical_sigma_p(target_cagr_pct=1554.0, ic=1.0, m_pos=50, hold=20)
    assert abs(got - 15.54 / 25.0998) < 1e-4
    # 该临界值必须远大于实测组合波动（否则 B1 早就越线了）
    assert got > 0.5


def test_b1_ceiling_scales_with_sigma_p():
    """B1 是 sigma_p 的线性函数 —— 这正是它「不是严格上界」的原因。"""
    from r9_bounds import b1_cagr

    ic, m, h = 1.0, 50, 20
    lo = b1_cagr(ic, m, h, 0.05)
    hi = b1_cagr(ic, m, h, 0.60)
    assert abs(hi / lo - 0.60 / 0.05) < 1e-9


# ───────────── 目标换算 ─────────────

def test_required_sharpe_for_1554pct():
    """sigma_p=10.3% 时达到 1554% 需要 Sharpe ≈ 150.87（cagr 以百分数传入）。"""
    from r9_bounds import required_sharpe

    assert abs(required_sharpe(1554.0, 0.103) - 150.8738) < 1e-3


def test_required_daily_return_for_1554pct():
    """1554% CAGR ⇒ 每日净收益 ≈ 1.12%（cagr 以百分数传入）。"""
    from r9_bounds import required_daily_return

    got = required_daily_return(1554.0)
    assert abs(got - (16.54 ** (1 / 252) - 1)) < 1e-12
    assert abs(got - 0.011196) < 1e-5


# ───────────── IC 三种口径（B2 的前提） ─────────────

def test_ic_linear_detects_perfect_monotone_signal():
    """完美单调信号 ⇒ 全截面线性 rank IC ≈ 1。"""
    from r9_bounds import ic_measures

    rng = np.random.default_rng(3)
    ny, ns = 60, 80
    ret = rng.normal(0, 0.01, size=(ny, ns))
    score = np.tile(np.arange(ns, dtype=float), (ny, 1))     # 每期打分 = 真实收益排名
    ret = np.tile(np.arange(ns, dtype=float) * 0.001, (ny, 1)) + ret * 0.0
    got = ic_measures(score, ret, m_pos=20, hold=1, lag=1)
    assert got["ic_linear"] > 0.99


def test_ic_linear_blind_to_u_shape():
    """U 型关系（两端都好、中间差）⇒ 线性 IC 接近 0，但尾部 IC 为正。

    这正是该因子族的实际形态：线性口径会把 B2 误判为 0。
    """
    from r9_bounds import ic_measures

    ny, ns = 60, 100
    x = np.tile(np.arange(ns, dtype=float), (ny, 1))
    mid = ns / 2.0
    # 收益 = |rank - 中位|（两端高、中间低）
    fwd = np.abs(x - mid)
    got = ic_measures(x, fwd, m_pos=20, hold=1, lag=1)
    assert abs(got["ic_linear"]) < 0.2          # 线性近 0
    assert got["excess_topm_per_hold"] > 0      # top-M 仍高于均值


def test_ic_measures_reports_all_three_keys():
    """三种口径必须同时给出，不得只挑一个。"""
    from r9_bounds import ic_measures

    rng = np.random.default_rng(5)
    got = ic_measures(rng.normal(size=(40, 60)), rng.normal(size=(40, 60)),
                      m_pos=15, hold=1, lag=1)
    assert {"ic_linear", "ic_tail", "excess_topm_per_hold", "n_periods"} <= set(got)
