"""R14 新 bug 属性测试（R14-NB1..NB3，均为 R13 修复未同步到并行副本）。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402

RNG = np.random.default_rng(20261220)


def _mk():
    sc = RNG.normal(size=(40, 20))
    sc[RNG.random((40, 20)) < 0.3] = np.nan
    vv = RNG.uniform(0.01, 0.1, size=(40, 20))
    return sc, vv


# ── R14-NB1：build_wm(m<=0) 曾走 np.argsort 负切片（m=-1 选 39 只）→ 应 0 只 ──
@pytest.mark.parametrize("m", [-3, -1, 0])
def test_nb1_build_wm_m_nonpositive_zero_weights(m):
    sc, vv = _mk()
    w, cd = bt.build_wm(sc, 0, m, vv, 20, "invvol")
    assert (w > 0).sum() == 0
    assert not cd.any()


# ── R14-NB2：build_wm(hold<=0) 曾 ZeroDivisionError → 早退全 0 ──
@pytest.mark.parametrize("hold", [0, -1, -3])
def test_nb2_build_wm_hold_nonpositive_no_zerodiv(hold):
    sc, vv = _mk()
    w, cd = bt.build_wm(sc, 0, 5, vv, hold, "invvol")
    assert w.sum() == 0.0
    assert not cd.any()


# ── R14-NB3：gate_variant(l1>1) 曾漏成 w=1.5（违反无杠杆）→ 必须 raise ──
@pytest.mark.parametrize("l1", [-0.5, -0.1, 1.0001, 1.5, 2.0])
def test_nb3_gate_variant_l1_out_of_range_raises(l1):
    br = np.full(50, 0.5)
    mom = np.full(50, 0.05)
    with pytest.raises(ValueError):
        bt.gate_variant(br, mom, "dual", l1=l1)


# ── 对照：合法 l1 时 gate_variant 与 audit_r7.gate_indep 结果一致 ──
def test_nb3b_gate_variant_equals_gate_indep_within_domain():
    br = RNG.uniform(0, 1, 200)
    mom = RNG.normal(0, 0.05, 200)
    for kind in ("dual", "breadth", "momentum"):
        g1 = bt.gate_variant(br, mom, kind, l1=0.3)
        g2 = a.gate_indep(br, mom, l1=0.3)
        if kind == "dual":
            assert np.allclose(g1, g2, equal_nan=True)
        else:
            assert g1.shape == g2.shape
