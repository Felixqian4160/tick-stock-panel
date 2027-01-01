"""R13 一、配置组合测试：从扩大回测产物校验 ≥20 组 M×hold×K×L 交叉验证。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _d():
    p = OUT / "r13_expanded_backtest.json"
    if not p.exists():
        pytest.skip("缺 out/r13_expanded_backtest.json")
    return json.loads(p.read_text(encoding="utf-8"))


def test_combos_grid_has_at_least_20():
    d = _d()
    assert d["grid"]["n"] >= 20
    assert d["grid"]["n"] == 225


def test_combos_rows_have_is_and_oos():
    d = _d()
    g = d["grid"]
    assert "best_by_is" in g and "best_by_oos" in g
    bis = g["best_by_is"]
    for k in ("K", "L", "M", "hold"):
        assert k in bis
    for w in ("is", "oos"):
        for m in ("cagr", "mdd", "sharpe", "calmar"):
            assert bis[w][m] is not None


def test_combos_best_by_is_is_baseline():
    """IS 最优点必须就是定稿基线（K25 L120 M50 hold20）——一格都没偏。"""
    d = _d()
    bis = d["grid"]["best_by_is"]
    assert (bis["K"], bis["L"], bis["M"], bis["hold"]) == (25, 120, 50, 20)


def test_combos_surface_has_four_dims():
    d = _d()
    s = d["grid"]["surface"]
    assert set(s) == {"K", "L", "M", "hold"}
    for dim in s:
        assert len(s[dim]) >= 3


def test_combos_variants_at_least_12():
    d = _d()
    assert d["variants"]["n"] >= 12
    assert d["variants"]["n"] == 32
    assert len(d["variants"]["rows"]) == 32


def test_combos_rolling_segments_at_least_5():
    d = _d()
    r = d["rolling_windows"]
    assert len(r["years"]) >= 5
    assert r["n_total"] == 7


def test_combos_cross_intervals_four():
    d = _d()
    assert len(d["cross_intervals"]) == 4


def test_combos_baseline_numbers_present():
    d = _d()
    b = d["baseline_final_config"]
    assert b["is"]["cagr"] is not None and b["oos"]["cagr"] is not None
    assert 0 < b["oos"]["cagr"] < 1
