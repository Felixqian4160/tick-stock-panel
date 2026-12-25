"""第三轮 A：允许现金的 harness 的回归测试。

三条硬性质：
  1. w ≡ 1 时必须与旧版逐位一致（回归容差 1e-6，实测应为 0）；
  2. 暴露度缩放是线性的（w=0.5 → 日收益恰为一半，Sharpe 不变）；
  3. 暴露度下降时 MDD 必须单调改善。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# 本文件在 backend venv 下运行（bridge venv 无 numpy/polars）
np = pytest.importorskip("numpy", reason="A 阶段测试需要 numpy")
pytest.importorskip("polars", reason="simulate 依赖 polars")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from backtest_signals import apply_exposure, metrics, simulate  # noqa: E402


def _synthetic(seed: int = 7, n_days: int = 400, n_sym: int = 30):
    rng = np.random.default_rng(seed)
    ret = rng.normal(0.0004, 0.02, size=(n_days, n_sym))
    hit = np.zeros((n_days, n_sym), dtype=bool)
    for t in range(0, n_days, 5):
        pick = rng.choice(n_sym, size=5, replace=False)
        hit[t, pick] = True
    return ret, hit


def test_exposure_one_is_bitwise_identical():
    """w≡1 必须与不乘暴露度完全一致（0 误差，不是 1e-6 内的近似）。"""
    ret, hit = _synthetic()
    port, _ = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=20)
    same = apply_exposure(port, np.ones_like(port))
    assert np.array_equal(port, same), "w≡1 改变了收益序列"
    assert abs(np.max(np.abs(port - same))) <= 1e-12


def test_exposure_scales_linearly():
    """w=0.5 → 每日收益恰为一半，Sharpe 不变。"""
    ret, hit = _synthetic(seed=11)
    port, _ = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=20)
    half = apply_exposure(port, np.full(port.size, 0.5))
    assert np.allclose(half, port * 0.5, atol=1e-12)
    dates = np.array([f"2020-{1 + (i // 28) % 12:02d}-{1 + i % 28:02d}" for i in range(port.size)])
    m_full = metrics(port, dates, "2020-01-01", "2021-12-31")
    m_half = metrics(half, dates, "2020-01-01", "2021-12-31")
    assert abs(m_full["sharpe"] - m_half["sharpe"]) < 1e-9, "纯缩放不应改变 Sharpe"


def test_exposure_reduces_drawdown_monotonically():
    """暴露度越低，|MDD| 越小（允许相等，不允许反向）。"""
    ret, hit = _synthetic(seed=3, n_days=600)
    dates = np.array([f"2020-{1 + (i // 28) % 12:02d}-{1 + i % 28:02d}" for i in range(600)])
    port, _ = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=20)
    mdds = []
    for w in (1.0, 0.8, 0.6, 0.4):
        pw = apply_exposure(port, np.full(port.size, w))
        mdds.append(abs(metrics(pw, dates, "2020-01-01", "2022-12-31")["mdd"]))
    assert all(mdds[i] >= mdds[i + 1] - 1e-12 for i in range(len(mdds) - 1)), mdds


def test_exposure_zero_is_cash():
    """w≡0 → 全程空仓，收益为 0。"""
    ret, hit = _synthetic(seed=5)
    port, _ = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=20)
    flat = apply_exposure(port, np.zeros_like(port))
    assert np.allclose(flat, 0.0, atol=1e-15)


def test_tranche_20_equals_full_rebalance():
    """tranche=hold 时同一时点只有一个 cohort（全仓调仓），不应有重叠加成。"""
    ret, hit = _synthetic(seed=9)
    port, trades = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=20)
    assert trades == int(np.ceil((ret.shape[0] - 1) / 20))
    port5, trades5 = simulate(ret, hit, 0, hold=20, max_pos=20, tranche=5)
    assert trades5 > trades, "tranche=5 应有更多建仓次数"
    assert not np.allclose(port, port5)