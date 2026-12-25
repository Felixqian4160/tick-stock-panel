"""R19 六层体检产物的不变量测试（I49–I52）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
sys.path.insert(0, str(HERE / "scripts"))


def _load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_r19_products_exist():
    for n in ("r19_audit_report.json", "r19_conclusion_ledger.json", "r19_pool_813_definition.json",
              "r19_phase_audit.json", "r19_data_inventory.json", "r19_fixed.json"):
        assert (OUT / n).is_file() and (OUT / n).stat().st_size > 0, n
    assert (HERE / "AUDIT_R19.md").is_file()
    assert (OUT / "r19_retro_labels.md").is_file()


def test_audit_report_six_layers():
    d = _load("r19_audit_report.json")
    assert set(d["layers"]) == {"1_data", "2_factor", "3_backtest", "4_code", "5_conclusion", "6_tsp"}
    for k, v in d["layers"].items():
        assert len(v) >= 3, k
    assert d["counts"]["P0"] >= 5
    assert d["counts"]["entries"] == sum(len(v) for v in d["layers"].values())


def test_pool_813_not_pit_and_pit_table():
    d = _load("r19_pool_813_definition.json")
    assert d["file_universe_813"]["pit_legit"] is False
    assert d["file_universe_pit"]["pit_legit"] is True
    assert d["file_universe_pit"]["per_snapshot_n"]["min"] == 800
    assert d["file_universe_pit"]["snapshots"] == 203
    assert d["old_panel_uses_static_813"] is True


def test_phase_audit_k_mod_20():
    d = _load("r19_phase_audit.json")
    assert d["mechanism"]["k_index_of_2019_01_02"] == 2187
    assert d["mechanism"]["k_mod_20"] == 7
    aff = [a["artifact"] for a in d["affected"]]
    assert "out/r17_d_backtest.json" in aff and "out/r18_is_opt_recheck.json" in aff


def test_fixed_merge_effective_743():
    """R19 那 7 对 exp_≡tv_c_ 合并必须仍然可追溯，且计数自洽。

    原实现把 `r19_fixed.json` 当「冻结历史证据」断言 before/after 等于
    754/11/743，但该文件由 `scripts/r19_merge_tv_dups.py` 每次重跑时重写
    （脚本会先 git-备份再改 registry），所以它不是冻结证据而是活体产物：
    面板从 538 列扩到 546 列、R17 侧多合并 2 对之后，硬编码的 754/743 必然
    误报。历史数字（R19 当轮 total=754, alias=11, effective=743）保留在本
    docstring 作为记录，断言改为对活体产物做自洽 + 与真相源交叉校验。
    """
    f = _load("r19_fixed.json")
    assert f["n_merged"] == 7
    assert len(f["pairs"]) == 7
    assert f["after"]["effective"] == f["after"]["total"] - f["after"]["alias"]
    assert f["before"]["total"] == f["after"]["total"], "合并不得增删定义，只加 alias"
    import factor_api as fa
    d = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    total = len(d["factors"])
    am = fa.alias_map()
    assert len(am) == f["after"]["alias"], (len(am), f["after"]["alias"])
    assert len(fa.list_effective_factors()) == total - len(am)
    for pr in f["pairs"]:
        assert am.get(pr["alias"]) == pr["canonical"], pr


def test_conclusion_ledger_status_legend():
    d = _load("r19_conclusion_ledger.json")
    assert d["n"] >= 20
    for e in d["ledger"]:
        assert e["status"] in ("成立", "部分成立", "不成立", "无法验证", "已作废"), e["id"]
        assert e["evidence"], e["id"]
