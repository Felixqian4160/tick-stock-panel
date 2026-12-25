"""R28 字典 schema 契约测试（对应审计缺口 A1/A2/A3/A5、B11/B13）。

这些用例锁的是**结构性不变量**，不是快照数字：
- 每张表都必须有 frequency 与 dedup_key（新增表若漏登记会直接失败）；
- dedup_key 必须真的唯一（对真实 parquet 用 unique().height 验证）；
- 因子条目必须能解析出 panel_column，218 条 tv_* 必须显式 in_panel=false。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
FIELD = HERE / "registry" / "field_definitions.json"
FACTOR = HERE / "registry" / "factor_definitions.json"
PROJECT = HERE.parent


@pytest.fixture(scope="module")
def field_dict() -> dict:
    return json.loads(FIELD.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def factor_dict() -> dict:
    return json.loads(FACTOR.read_text(encoding="utf-8"))


def test_field_dict_has_timezone(field_dict):
    """A2：全局时区必须显式声明，不能靠读者猜。"""
    assert field_dict.get("timezone") == "Asia/Shanghai"


def test_every_table_has_frequency_and_dedup_key(field_dict):
    """A1/A3：19 张表逐张必须有 frequency + dedup_key，漏登记直接失败。"""
    tables = field_dict["tables"]
    assert len(tables) >= 10
    for name, meta in tables.items():
        assert meta.get("frequency"), f"{name} 缺 frequency"
        dk = meta.get("dedup_key")
        assert isinstance(dk, list) and dk, f"{name} 缺 dedup_key"


def test_quote_ts_declares_epoch_unit(field_dict):
    """A2：quote_ts 是 epoch 毫秒，字典必须写清楚单位与时区。"""
    hit = 0
    for meta in field_dict["tables"].values():
        col = meta["columns"].get("quote_ts")
        if col:
            hit += 1
            assert col.get("epoch_unit") == "ms", col
            assert col.get("timezone") == "Asia/Shanghai", col
    assert hit > 0, "没有任何表含 quote_ts，用例失效"


def test_dedup_key_is_actually_unique(field_dict):
    """A3 的验收核心：去重键必须真唯一，不能只是写进字典。

    对真实 parquet 断言 unique().height == height。只读 2023 年面板，
    避免全量扫描。
    """
    p = PROJECT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        pytest.skip("缺少 factor_values 快照")
    key = field_dict["tables"]["factor_values"]["dedup_key"]
    df = pl.read_parquet(p, columns=key)
    assert df.unique().height == df.height, (
        f"{key} 不唯一: {df.height - df.unique().height} 行重复")


def test_factor_entries_schema_keys(factor_dict):
    """A5/B11/B13：条目级 schema、频率、复权口径、面板列解析必须齐备。"""
    entries = factor_dict["factors"]
    assert entries
    for e in entries:
        assert e.get("schema") == "tsp.factor.v2", e["id"]
        assert e.get("frequency") == "1d", e["id"]
        assert e.get("adjust_basis"), e["id"]
        assert "in_panel" in e, e["id"]
        assert "panel_column" in e, e["id"]
        # 一致性：in_panel 与 panel_column 必须互相印证
        assert e["in_panel"] == (e["panel_column"] is not None), e["id"]
        assert (e.get("panel_table") == "factor_values") == e["in_panel"], e["id"]


def test_tv_factors_marked_not_in_panel(factor_dict):
    """B11：218 条 tv_* 在面板里没有列，必须显式标 in_panel=false。

    否则「762 条定义」会被误读成 762 个可评估因子。
    """
    entries = factor_dict["factors"]
    tv = [e for e in entries if e["id"].startswith("tv_")]
    assert len(tv) > 0
    bad = [e["id"] for e in tv if e["in_panel"]]
    assert not bad, f"tv 因子不该命中面板列: {bad[:5]}"


def test_panel_column_really_exists_in_panel(factor_dict):
    """A5 的反向校验：字典说命中的面板列，必须真在面板 schema 里。"""
    p = PROJECT / "data" / "factor_values" / "2023.parquet"
    if not p.is_file():
        pytest.skip("缺少 factor_values 快照")
    cols = set(pl.scan_parquet(p).collect_schema().names())
    claimed = {e["panel_column"] for e in factor_dict["factors"] if e["in_panel"]}
    missing = sorted(claimed - cols)
    assert not missing, f"字典声称的面板列不存在: {missing[:5]}"
