"""R14 产物契约测试（11 项扩大回测 + 八条原则）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _j(name):
    p = OUT / name
    if not p.exists():
        pytest.skip(f"缺 out/{name}")
    return json.loads(p.read_text(encoding="utf-8"))


def test_r14_items_all_present():
    d = _j("r14_expanded_backtest.json")
    it = d["items"]
    for k in ("1_long_history", "2_rolling_half", "3_regimes", "4_grid", "5_variants",
              "6_sensitivity", "7_capacity", "8_phase", "9_extremes", "10_turnover",
              "11_controls"):
        assert k in it, k


def test_r14_grid_ge_500_and_six_dims():
    g = _j("r14_expanded_backtest.json")["items"]["4_grid"]
    assert g["n"] >= 500 and g["n"] == 1350
    assert set(g["surface"]) == {"K", "L", "M", "hold", "l1", "vol_target"}
    assert "best_by_is" in g and "best_by_oos" in g and "max_oos_cagr_row" in g
    assert "is_oos_rank_corr" in g["overfit"]


def test_r14_variants_ge_64():
    v = _j("r14_expanded_backtest.json")["items"]["5_variants"]
    assert v["n_total"] >= 64
    assert v["n"] + v["n_universe"] + v["n_phase_weight"] == v["n_total"]


def test_r14_rolling_half_ge_8():
    r = _j("r14_expanded_backtest.json")["items"]["2_rolling_half"]
    assert len(r["rows"]) >= 8
    assert r["stats"]["n"] == len(r["rows"])
    assert "worst_mdd" in r["stats"] and "win_rate" in r["stats"]


def test_r14_regimes_four_classes():
    rg = _j("r14_expanded_backtest.json")["items"]["3_regimes"]["regimes"]
    for k in ("牛市", "熊市", "震荡", "单边下跌"):
        assert k in rg and rg[k]["n_blocks"] >= 1
        assert "excess_cagr_pp" in rg[k] and "excess_mdd_pp" in rg[k]


def test_r14_sensitivity_scenarios():
    s = _j("r14_expanded_backtest.json")["items"]["6_sensitivity"]
    assert len(s["scenarios"]) == 10
    assert len(s["ranking_flip"]) == 4


def test_r14_capacity_and_turnover():
    it = _j("r14_expanded_backtest.json")["items"]
    assert len(it["7_capacity"]["adtv_filter"]) >= 5
    assert "invvol" in it["7_capacity"]["capital"] and "equal" in it["7_capacity"]["capital"]
    t = it["10_turnover"]
    assert t["n_trades"] == 664
    assert "sim_cost_drag_pp" in t and "est_cost_annual_pct" in t


def test_r14_phase_and_extremes():
    it = _j("r14_expanded_backtest.json")["items"]
    assert len(it["8_phase"]["rows"]) == 5
    ex = it["9_extremes"]
    for k in ("crash_real", "crash_synth", "suspension", "limit_up", "ex_dividend"):
        assert k in ex


def test_r14_principles_verdicts():
    d = _j("r14_principles.json")
    pr = d["principles"]
    assert len(pr) == 8
    assert pr["3_mdd_not_worse"]["verdict"] == "成立"
    assert pr["1_return_10x"]["verdict"] == "不成立"
    assert pr["2_speed_10x"]["verdict"] == "不成立"
    assert pr["4_code_halved"]["verdict"] == "不成立"


def test_r14_counterexample_ext():
    c = _j("r14_counterexample.json")
    assert len(c["extended_probes"]) >= 4
    assert c["extended_found"] == 0
    assert "I1" in c["premise_amendments"] and "I4" in c["premise_amendments"]
