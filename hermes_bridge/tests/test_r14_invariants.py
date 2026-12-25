"""R14 新增不变量 I35 / I36。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r13_expanded_backtest as bt  # noqa: E402
import r14_expanded_backtest as r14  # noqa: E402

RNG = np.random.default_rng(20261221)


# ── I35：vol_target 的 scale ∈ [floor, 1] 且严格因果（t 只用 < t 的数据）──
def test_inv_35_vol_target_scale_bounded_and_causal():
    p = RNG.normal(0, 0.01, 500)
    q = r14.apply_vol_target(p, target=0.20, win=60, floor=0.3)
    m = np.abs(p) > 1e-12
    s = q[m] / p[m]
    assert s.max() <= 1.0 + 1e-9, f"scale > 1: {s.max()}"
    assert s.min() >= 0.3 - 1e-9, f"scale < floor: {s.min()}"
    # 因果：扰动 300 之后 → 前 300 逐位不变
    p2 = p.copy()
    p2[300:] = RNG.normal(0, 0.05, 200)
    q2 = r14.apply_vol_target(p2, target=0.20, win=60, floor=0.3)
    assert np.allclose(q[:300], q2[:300], equal_nan=True)


# ── I36：cap_series 在 cap 不绑定时 == 无 cap 的 exposure 序列（逐位）──
def test_inv_36_cap_series_sanity_no_binding():
    ny, ns = 120, 6
    sc = RNG.normal(size=(ny, ns))
    vol = np.full((ny, ns), 0.02)
    x = RNG.normal(0, 0.01, size=(ny, ns))
    wmat, cd = bt.build_wm(sc, 0, 3, vol, 20, "equal")
    wg = np.ones(ny)
    adtv = np.full((ny, ns), 1e12)
    s_cap = r14.cap_series(wmat, cd, x, wg, adtv, 1e5)
    base = (wmat * x).sum(axis=1)
    base[cd] -= r14.COST
    assert np.allclose(s_cap, base, atol=1e-15)
