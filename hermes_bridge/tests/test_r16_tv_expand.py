"""R16 TV 扩展资产：防重绘 / 零值 / A股掩码 测试（tv_expand.EXPANDED 14 个）。"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import tv_expand as tve  # noqa: E402


def _mk(n=220, ns=4, seed=7):
    rng = np.random.default_rng(seed)
    c = 10.0 * np.exp(np.cumsum(rng.normal(0, 0.02, size=(n, ns)), axis=0))
    h = c * (1 + rng.uniform(0, 0.02, size=(n, ns)))
    lo = c * (1 - rng.uniform(0, 0.02, size=(n, ns)))
    o = np.r_[c[:1], c[:-1]]
    v = rng.uniform(1e5, 1e6, size=(n, ns))
    return {"open": o, "high": h, "low": lo, "close": c, "volume": v, "amount": c * v}


IDS = list(tve.EXPANDED)


@pytest.mark.parametrize("aid", IDS)
def test_no_repaint(aid):
    fn, _, params = tve.EXPANDED[aid]
    d = _mk()
    T = 150  # noqa: N806
    f1 = tve.run(fn, d, params)
    d2 = {k: v.copy() for k, v in d.items()}
    rng = np.random.default_rng(99)
    for k in ("open", "high", "low", "close"):
        d2[k][T:] = d2[k][T:] * (1 + rng.normal(0, 0.1, size=d2[k][T:].shape))
    d2["volume"][T:] *= 3.0
    f2 = tve.run(fn, d2, params)
    assert f1.shape == d["close"].shape
    assert np.allclose(f1[:T], f2[:T], equal_nan=True, atol=1e-12), aid


@pytest.mark.parametrize("kind", ["zeros", "nans"])
@pytest.mark.parametrize("aid", IDS)
def test_zero_input(aid, kind):
    fn, _, params = tve.EXPANDED[aid]
    d = _mk(n=120, ns=2)
    for k in ("open", "high", "low", "close", "volume"):
        d[k] = np.zeros_like(d[k]) if kind == "zeros" else np.full_like(d[k], np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with np.errstate(all="ignore"):
            f = tve.run(fn, d, params)
    assert f.shape == d["close"].shape


def test_ashare_mask_unchanged():
    import tv_strategies as ts
    close = np.array([[10.0], [11.0], [12.1], [12.2]])
    state = np.array([[False], [True], [True], [True]])
    out = ts.apply_ashare_mask(state, close)
    assert not out[1, 0]
