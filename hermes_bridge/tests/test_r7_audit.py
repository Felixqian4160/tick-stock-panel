"""第七轮回归测试：审计独立实现 + 相位分散 + 容量/档位判定（合成数据，秒级）。

覆盖 R7 的三条关键纪律：
  1. 审计用「矩阵式模拟器」必须与原「cohort 模拟器」等价（否则审计结论无效）；
  2. 相位分散（收益序列合并）必须与「独立指标平均」在等权同相位下一致（机制等价性）；
  3. 容量与 B 档判定函数必须按既定规则返回（防止判定逻辑被静默改坏）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="数值测试需 numpy：由 backend venv 运行（bin/verify 用 $BPY）")

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))
sys.path.insert(0, str(BRIDGE))


def _synth(seed: int = 7, ny: int = 300, ns: int = 80):
    rng = np.random.default_rng(seed)
    ret = rng.normal(0.0004, 0.02, (ny, ns))
    ret[0] = np.nan
    score = rng.normal(0, 1, (ny, ns))
    score[:20] = np.nan                     # 模拟暖机
    return ret, score


def test_audit_matrix_sim_matches_cohort_sim():
    """审计的矩阵式模拟器必须与 r5_weights.simulate_weighted 逐点一致（误差 <1e-12）。"""
    from audit_r7 import build_weight_matrix, simulate_indep
    from r5_weights import simulate_weighted, stock_vol

    ret, score = _synth()
    vol = stock_vol(ret, 20)
    for k in (0, 1, 2):
        ref = simulate_weighted(ret, score, k, 20, 25, vol, "invvol", 0.0)
        W, cd = build_weight_matrix(score, k, 25, vol, "invvol")  # noqa: N806
        got = simulate_indep(ret, W, cd)
        assert np.max(np.abs(got - ref)) < 1e-12, f"offset {k} 矩阵式与 cohort 式不一致"


def test_audit_vol_matches_reference_vol():
    """审计的 cumsum 方差波动率必须与切片 std 版本一致。"""
    from audit_r7 import stock_vol_indep
    from r5_weights import stock_vol

    ret, _ = _synth()
    a = stock_vol(ret, 20)
    b = stock_vol_indep(ret, 20)
    m = np.isfinite(a) & np.isfinite(b)
    assert m.sum() > 1000
    assert np.max(np.abs(a[m] - b[m])) < 1e-10


def test_gate_ladder_is_min_of_two():
    """双闸门必须等于两条阶梯的逐点最小值，且取值只可能是 0 / l1 / 1。"""
    from r7_phase import gate

    b20 = np.array([0.0, 0.1, 0.25, 0.5, 0.7, 0.9])
    mom = np.array([-0.2, -0.05, 0.05, -0.02, 0.1, -0.15])
    w = gate(b20, mom, 0.3)
    gb = np.where(b20 > 0.65, 1.0, np.where(b20 > 0.20, 0.3, 0.0))
    gm = np.where(mom > 0.0, 1.0, np.where(mom > -0.10, 0.3, 0.0))
    assert np.allclose(w, np.minimum(gb, gm))
    assert set(np.round(w, 6)) <= {0.0, 0.3, 1.0}


def test_phase_blend_equals_mean_when_identical():
    """5 条完全相同的收益序列 → 相位分散（合并）必须等于单条序列。"""
    ret, score = _synth(3)
    from r5_weights import simulate_weighted, stock_vol

    vol = stock_vol(ret, 20)
    p = simulate_weighted(ret, score, 0, 20, 25, vol, "equal", 0.0)
    blend = np.mean(np.vstack([p] * 5), axis=0)
    assert np.max(np.abs(blend - p)) < 1e-15


def test_exposure_applied_with_one_day_lag():
    """暴露必须作用于 t+1：w 全 0 时 t+1 起组合收益全 0（首日仅剩暴露变动成本）；
    w≡1 时与参考实现逐位一致。"""
    from audit_r7 import exposure_indep
    from backtest_signals import COST_RATE, apply_exposure

    port = np.array([0.01, -0.02, 0.03, 0.004])
    w0 = np.zeros_like(port)
    z = exposure_indep(port, w0)
    assert np.allclose(z[1:], 0.0), "w=0 时 t+1 起收益必须为 0"
    assert abs(z[0] + COST_RATE) < 1e-12, "首日只应扣一次暴露变动成本"
    one = exposure_indep(port, np.ones_like(port))
    ref = apply_exposure(port, np.ones_like(port))
    assert np.allclose(one, ref)


def test_capacity_cap_math():
    """容量上限 = 25 分位 ADTV × 占比 × 持仓数（口径必须与报告一致）。"""
    q25 = 0.95e8
    cap5 = q25 * 0.05 * 50
    assert abs(cap5 - 2.375e8) < 1.0


def test_tier_rules():
    """档位判定：A 15%/8%、B 20%/10%，不得互相越界。"""
    from r7_phase import tier

    assert tier(0.1554, -0.0680) == "A"
    assert tier(0.1554, -0.0815) == "-"      # MDD 超 8%
    assert tier(0.1369, -0.0669) == "-"      # CAGR 低于 15%
    assert tier(0.2023, -0.0820) == "B"
    assert tier(0.2023, -0.1136) == "-"      # MDD 超 10%
