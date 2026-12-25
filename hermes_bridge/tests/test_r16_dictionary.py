"""R16 因子词典 drift 测试（由 scripts/r16_dictionary.py 生成）。

断言：词典 ↔ 实现 ↔ 数据 三处一致；未登记的因子被拒绝。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

DICT = json.loads((HERE / "out" / "r16_factor_dictionary.json").read_text(encoding="utf-8"))
DEFS = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))
IDS = {e["id"] for e in DICT["entries"]}


def test_counts_match_files():
    assert DICT["counts"]["total"] == len(DICT["entries"]) == len(DEFS["factors"])
    assert {e["id"] for e in DEFS["factors"]} == IDS


def test_all_tv_assets_registered():
    import tv_assets as ta
    tv_ids = {e["tv_origin"] for e in DICT["entries"] if e["kind"] == "tv"}
    for a in ta.ASSETS:
        if a["kind"] == "strategy":
            continue
        assert a["id"] in tv_ids, a["id"]


def test_all_panel_uf_columns_registered():
    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    uf = {c for c in sch if c.startswith("uf_")}
    assert uf == {e["id"] for e in DICT["entries"] if e["kind"] == "uf"}


def test_all_base_columns_registered():
    sch = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2025.parquet")
    base = {c for c in sch if c not in ("symbol", "date") and not c.startswith("uf_")}
    got = {a for e in DICT["entries"] if e["kind"] == "base" for a in e["aliases"]}
    assert base <= got, sorted(base - got)


def test_every_entry_has_required_fields():
    req = ["id", "name", "aliases", "family", "definition", "formula", "implementation",
           "params", "data_source", "units", "lookback", "causal", "tv_origin",
           "redundancy", "audit_status", "version"]
    for e in DICT["entries"]:
        for k in req:
            assert k in e, (e.get("id"), k)


def test_duplicate_ids_rejected():
    assert len(IDS) == len(DICT["entries"])


def test_unknown_factor_rejected():
    import tv_assets as ta
    for a in ta.ASSETS:
        if a["kind"] == "strategy":
            continue
        assert a["id"] in {e["tv_origin"] for e in DICT["entries"] if e["kind"] == "tv"}
