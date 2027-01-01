"""第四轮核心逻辑回归测试：选股 / 暴露度叠加 / 适应度。

在 backend venv 下运行（需要 numpy）：
    ../backend/.venv/bin/python -m pytest tests/test_adaptive_core.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy", reason="第四轮核心测试需要 numpy")
pytest.importorskip("polars", reason="adaptive_lab 依赖 polars")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adaptive_lab import (  # noqa: E402
    COST_RATE,
    HOLD,
    M_POS,
    OFFSETS,
    _ctx,
    evaluate,
    holdings_from_score,
    overlay_weights,
)


def _score(n_days: int = 300, n_sym: int = 80) -> np.ndarray:
    """构造确定性的分数矩阵：symbol j 在 t 日的分数 = j + 微小噪声。"""
    rng = np.random.default_rng(0)
    base = np.tile(np.arange(n_sym, dtype=float), (n_days, 1))
    return base + rng.normal(0, 0.01, size=(n_days, n_sym))


def test_holdings_respects_m_pos():
    sc = _score()
    for m in (10, 20, 50):
        hit = holdings_from_score(sc, 0, m)
        counts = hit.sum(axis=1)
        assert counts.max() == m, f"m={m} 时单期持仓数应等于 {m}，实际 {counts.max()}"


def test_holdings_only_on_rebalance_grid():
    sc = _score()
    hit = holdings_from_score(sc, 0, 20)
    for t in range(hit.shape[0]):
        if hit[t].any():
            assert t % HOLD == 0, f"非调仓日 {t} 出现建仓"


def test_holdings_picks_highest_scores():
    sc = _score()
    hit = holdings_from_score(sc, 0, 5)
    t = 0
    picked = np.flatnonzero(hit[t])
    top = np.argsort(-sc[t])[:5]
    assert set(picked.tolist()) == set(top.tolist())


def test_overlay_weights_bounded_and_causal():
    port = np.random.default_rng(1).normal(0.0003, 0.01, 400)
    breadth = np.linspace(0.2, 0.9, 400)
    ctx = _ctx(port, breadth)
    for cfg in (
        {"kind": "breadth", "thr": 0.55, "off": 0.4},
        {"kind": "vol_target", "target": 0.18},
        {"kind": "dd_ladder", "dd_a": 0.08, "dd_b": 0.12},
        {"kind": "vol_target_trend", "target": 0.2, "thr": 0.5},
    ):
        w = overlay_weights(port, cfg, ctx)
        assert w.shape == port.shape
        assert np.all(w >= 0.0) and np.all(w <= 1.0), f"{cfg} 暴露度越界"
    # 宽度择时：w 只由前一日宽度决定（t 日 w 对应 breadth[t-1]）
    cfg = {"kind": "breadth", "thr": 0.55, "off": 0.4}
    w = overlay_weights(port, cfg, ctx)
    for t in (100, 200, 300):
        expect = 1.0 if breadth[t - 1] > 0.55 else 0.4
        assert abs(w[t] - expect) < 1e-12, f"t={t} 暴露度非因果"


def test_evaluate_fitness_formula():
    sc = _score()
    ret = np.random.default_rng(2).normal(0.0004, 0.02, size=(300, 80))
    dates = np.array([f"2020-{1 + (i // 28) % 12:02d}-{1 + i % 28:02d}" for i in range(300)])
    breadth = np.full(300, 0.8)
    r = evaluate(sc, ret, dates, breadth, {}, 20, tag="t")
    assert r["fitness"] == pytest.approx(
        (r["oos_cagr"] or 0) - 0.5 * max(0.0, abs(r["oos_mdd"] or 0) - 0.15), abs=1e-12)
    assert len(r["per_offset"]) == len(OFFSETS)


def test_cost_constant_unchanged():
    """成本口径必须与第 3 轮一致，防止无意改动基准。"""
    assert pytest.approx(0.0014, abs=1e-12) == COST_RATE
    assert M_POS == 20
