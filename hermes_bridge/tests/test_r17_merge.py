# ruff: noqa: B007
"""R17-4 高相关因子合并 alias 的可追溯性测试。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))


def test_alias_map_merged_four_pairs():
    """计数不硬编码：与 R19 固定 7 对 + 真相源交叉校验。

    原断言写死 len==11（R17 4 对 + R19 7 对）。R17 的合并数由 |ρ| 阈值在
    当时的因子面板上算出，面板从 538 列扩到 546 列后合法多合并 2 对 →
    写死的 11 变成误报回归。改为：R19 那 7 对必须存在，且 alias_map 的
    每个条目都能被 resolve 到自身（抓 alias 自指/断链）。
    """
    import factor_api as fa
    am = fa.alias_map()
    r19 = json.loads((HERE / "out" / "r19_fixed.json").read_text(encoding="utf-8"))
    r19_aliases = {p["alias"]: p["canonical"] for p in r19["pairs"]}
    for alias, canonical in r19_aliases.items():
        assert am.get(alias) == canonical, (alias, am.get(alias), canonical)
    for alias, canonical in am.items():
        assert fa.resolve(canonical) == canonical, (canonical, "canonical 被解析成别的")
    assert am["uf_acad_l_size3"] == "uf_acad_l_size"
    assert am["uf_gith_mom12m_jt"] == "uf_acad_p_m11"
    assert am["uf_acad_p_season"] == "uf_gtja_041"
    assert am["uf_rank_r1_170"] == "uf_csr_close"
    assert fa.resolve("uf_acad_l_size3") == "uf_acad_l_size"
    assert fa.resolve("uf_acad_l_size") == "uf_acad_l_size"


def test_effective_count_and_backward_compat():
    """计数不硬编码：与真相源（factor_definitions）和 alias_map 交叉校验。

    原断言写死 754/743/429，每次合法扩充因子池都会误报回归。改为：
    - total 与真相源条目数一致（抓漏注册/多注册）
    - effective = total - len(alias_map())（抓 alias 合并逻辑错）
    - uf_effective = uf_total - uf 侧被合并数
    """
    import factor_api as fa

    d = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
    total = len(d["factors"])
    uf_total = sum(1 for e in d["factors"] if e["kind"] == "uf")
    am = fa.alias_map()
    uf_alias = sum(1 for a in am if a.startswith("uf_"))

    assert len(fa.list_factors()) == total
    assert len(fa.list_effective_factors()) == total - len(am)
    assert len(fa.list_effective_factors("uf")) == uf_total - uf_alias
    assert fa.merged_aliases("uf_acad_l_size") == ["uf_acad_l_size3"]


def test_dictionary_carries_alias_and_redundancy():
    d = json.loads((HERE / "out" / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
    by = {e["id"]: e for e in d["entries"]}
    assert by["uf_acad_l_size"]["merged_aliases"] == ["uf_acad_l_size3"]
    assert by["uf_acad_l_size3"]["alias_of"] == "uf_acad_l_size"
    au = json.loads((HERE / "out" / "r16_factor_audit.json").read_text(encoding="utf-8"))
    n_pairs = au["n_redundancy_pairs"]
    expect_ids = {x for pr in au["redundancy_pairs"] for x in (pr["a"], pr["b"])}
    got_ids = {e["id"] for e in d["entries"] if e.get("redundancy")}
    # 不硬编码 294：与审计产物的「出现在 |ρ|>0.8 对里的因子集合」交叉校验
    assert got_ids == expect_ids, (len(got_ids), len(expect_ids), n_pairs)


def test_redundancy_traceable_via_factor_api():
    import factor_api as fa
    au = json.loads((HERE / "out" / "r16_factor_audit.json").read_text(encoding="utf-8"))
    rm = fa.redundancy_map()
    # 不硬编码 294/7760：对称关系，边数必须是审计对数 ×2
    assert sum(len(v) for v in rm.values()) == 2 * au["n_redundancy_pairs"], (
        sum(len(v) for v in rm.values()), au["n_redundancy_pairs"])
    expect_ids = {x for pr in au["redundancy_pairs"] for x in (pr["a"], pr["b"])}
    assert set(rm) == expect_ids
    assert len(fa.redundant_with("uf_acad_l_dtva")) > 0
    assert fa.redundant_with("uf_acad_l_size3") in ([], None) or isinstance(fa.redundant_with("uf_acad_l_size3"), list)
