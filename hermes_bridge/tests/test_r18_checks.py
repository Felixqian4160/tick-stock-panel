"""R18：五项遗留闭合 + 两项裁定的不变量测试（新不变量 I46–I48）。"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

PRODUCTS = ("r18_d_rootcause.json", "r18_is_oos_change.json", "r18_tv_numbers.json",
            "r18_principles_fix.json", "r18_is_opt_recheck.json", "r18_principles.json")


def _load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_r18_products_exist():
    for name in PRODUCTS:
        p = OUT / name
        assert p.is_file() and p.stat().st_size > 0, name


def test_d_rootcause_has_explicit_verdict():
    d = _load("r18_d_rootcause.json")
    v = d["verdict"]
    assert v["primary"].startswith("策略")
    assert "市场" in v["secondary"] and "数据" in v["excluded"]
    for y in ("2010", "2011", "2012", "2013", "2014", "2015", "2016", "2017", "2018"):
        assert y in d["yearly"]
        assert d["yearly"][y]["strategy"]["cagr"] is not None
    # 数据完整：2010-2018 每年 150 候选 / 日
    for y in ("2010", "2015", "2018"):
        assert abs(d["coverage"][y]["mean_candidates"] - 150.0) < 1e-9


def test_is_oos_change_decomposition_closes():
    d = _load("r18_is_oos_change.json")
    v = d["variants"]
    a, e = v["A_old_score"], v["E_new_gate"]
    for f in ("is_cagr", "oos_cagr", "is_mdd", "oos_mdd"):
        s = sum(st[f"d_{f}"] for st in d["steps"])
        assert abs(s - (e[f] - a[f])) < 1e-12, f
    assert d["evidenced"]["phase_shift_mod20"] == 7
    # 旧数字可复现
    assert abs(a["is_cagr"] - 0.0949) < 5e-4
    assert abs(a["oos_cagr"] - 0.1554) < 5e-4


def test_tv_numbers_reconcile():
    d = _load("r18_tv_numbers.json")
    c = d["counts"]
    assert c["total_pine_files"] == c["referenced_by_R15_community_assets"] + c["unreferenced"]
    assert c["unreferenced"] == c["non_portable"] + c["duplicate_of_r15"] + c["portable_new"]
    assert c["portable_new"] == c["ported_from_portable_new"] + c["remaining_portable_not_ported"]
    assert c["ported"] == c["ported_from_portable_new"] + c["extras_not_in_portable_new"]
    assert (c["portable_new"], c["ported"], c["remaining_portable_not_ported"]) == (139, 141, 10)
    dup = d["duplicate_exp_vs_tv_c"]
    assert dup["n"] == 7
    assert all(p["max_abs_diff"] == 0.0 for p in dup["pairs"].values())


def test_principles_fix_decision_not_counted():
    d = _load("r18_principles_fix.json")
    assert "不计入" in d["decision"]
    assert "部分成立" in d["decision"]
    assert d["unified_rerun"]["_score_r18_unified_w20.npy"]["is_cagr"] < 0.02


def test_rulings_recorded_in_assumptions():
    t = (HERE / "ASSUMPTIONS.md").read_text(encoding="utf-8")
    assert "RULING-R18-1" in t and "追认" in t
    assert "RULING-R18-2" in t and "Task 10a" in t


def test_inventory_dates_phase_alignment_invariant():
    """I46：跨轴对比必须对齐相位 —— 全轴起点使 2019-01-02 落在 index k=2187，k mod 20 = 7。"""
    md = json.loads((OUT / "_d_score_icw_w20_ext.meta.json").read_text(encoding="utf-8"))
    k = md["dates"].index("2019-01-02")
    assert k == 2187 and k % 20 == 7
