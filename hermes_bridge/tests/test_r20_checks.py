"""R20 PIT 重做 + NaN 修 + 追溯落文的不变量测试（I53–I56）。

I53 PIT 宇宙一致性：813 非 PIT；factor_values 日截面 == universe_pit asof 快照；旧 panel ⊂813 但 ≠ 现 factor_values∩813
I54 PIT 定稿数字可复现：r20_pit_final 的模拟器 PIT 数字与 r20_grid_rerun 基线逐位一致
I55 NaN 盲统计已修：r17_d_panel.py 源码无 `(a == a).any() and (a == a).any()`；r20_nanfix 计数 3/27/218
I56 追溯标注全落文：r20_retro_landed 12 条 all_landed；RESULT.md 含 PIT 定稿表且明确「旧达标不成立」
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_r20_products_exist():
    for n in ("r20_pool_relation.json", "r20_nanfix.json", "r20_grid_rerun.json",
              "r20_pit_final.json", "r20_d_attribution.json", "r20_retro_landed.json",
              "r20_tsp_pit_trunc.json"):
        assert (OUT / n).is_file() and (OUT / n).stat().st_size > 0, n
    assert (HERE / "AUDIT_R20.md").is_file()


def test_i53_pit_universe_consistency():
    d = _load("r20_pool_relation.json")
    assert d["set_relation"]["n_813"] == 813
    assert d["set_relation"]["813_not_in_pit_union"] == 0
    # factor_values 年内并集 == PIT 年并集（至少 6/8 年逐集相等）
    eq = sum(1 for v in d["per_year"].values() if v["fv_equals_pit_year"])
    assert eq >= 6, eq
    # 旧 panel ⊂813 但 ≠ 现 factor_values∩813
    assert all(v["equals_fv_intersect_813"] is False for v in d["old_panel_relation"].values())
    assert d["conclusion"]["direction"].startswith("PIT 重做")


def test_i54_pit_final_reproducible():
    f = _load("r20_pit_final.json")
    g = _load("r20_grid_rerun.json")
    a = f["simulator"]["pit"]
    b = g["baseline_pit"]["oos"]
    assert abs(a["oos_cagr"] - b["cagr"]) < 1e-12
    assert abs(a["oos_mdd"] - b["mdd"]) < 1e-12
    assert abs(a["oos_calmar"] - b["calmar"]) < 1e-9
    assert f["tier_A_pass"]["pit_simulator"] is False
    assert f["tier_A_pass"]["pit_tsp"] is False
    assert "不成立" in f["verdict"]


def test_i55_nan_blind_fixed():
    src = (HERE / "scripts" / "r17_d_panel.py").read_text(encoding="utf-8")
    assert "(a == a).any() and (a == a).any()" not in src
    assert "(a == a) & (b == b)" in src
    d = _load("r20_nanfix.json")
    assert d["n_equal_1e-6"] == 3
    assert d["n_differ"] == 27
    assert d["n_nocompare"] == 218
    assert d["n_equal_1e-6"] + d["n_differ"] + d["n_nocompare"] == d["n_cols"]


def test_i56_retro_all_landed():
    d = _load("r20_retro_landed.json")
    assert d["all_landed"] is True
    assert len(d["landed"]) == 12
    assert all(e["status"].startswith("已落文") for e in d["landed"])
    res = (HERE / "RESULT.md").read_text(encoding="utf-8")
    assert "旧达标" in res and "不成立" in res
    assert "out/r20_pit_final.json" in res
    assert "3 列一致 / 27 列有差 / 218 列无可比" in res


def test_d_attribution_decomposition_closes():
    d = _load("r20_d_attribution.json")
    dec = d["decomposition_2019_2026"]
    # 三段可加和闭合：old + 数据代际 + 宇宙差 == PIT
    tot = (dec["A_old_static813"]["oos_cagr"] + dec["data_generation_effect_oos_cagr"]
           + dec["universe_effect_oos_cagr"])
    assert abs(tot - dec["C_pit"]["oos_cagr"]) < 1e-12
    # 逐格：unit 列至多 1 个（turna），corr>0.99 的 152 列均非逐值相等
    assert d["A_percell"]["categories"]["equal"] == 4
    assert len(d["A_percell"]["unit_shift_cols"]) == 1
    assert d["A_percell"]["unit_shift_cols"][0]["col"] == "uf_acad_l_turna__w20"
    # D 过滤 813 后 CAGR 转正
    assert d["C_d_universe"]["dseg"]["cagr"] > 0
