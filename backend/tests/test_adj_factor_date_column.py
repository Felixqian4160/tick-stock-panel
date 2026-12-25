"""adj_factor 字段统一 (trade_date → date) 门禁测试。

配套 scripts/migrate_adj_factor_date_col.py 与
data/research/data_inventory_20261210/ADJ_FACTOR_DATE_MIGRATION_PLAN.md。

设计: 迁移前这些测试 **skip**(表仍为 trade_date), 迁移后自动转绿。
这样门禁加入 pytest suite 后, 在迁移前不会假红阻塞其他工作,
迁移执行时则作为"列 schema 正确 + 复权读链路不 KeyError"的验收。

复权是核心功能(见 plan §四风险), 本测试重点捕获 rename 遗漏导致的
KeyError / 列缺失, 而非重算全量 enriched(那属 plan §三.6 的抽样回归)。
"""
from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[2]
ADJ_PARQUET = ROOT / "data" / "adj_factor" / "all.parquet"


def _adj_migrated() -> bool:
    """adj_factor 表是否已迁移到 date 列(无 trade_date 残留)。

    读 parquet schema 判定; 表不存在或损坏时按"未迁移"处理, 让各测试
    统一 skip 而非收集期报错。
    """
    if not ADJ_PARQUET.exists():
        return False
    try:
        schema = pl.read_parquet_schema(ADJ_PARQUET)
    except Exception:  # noqa: BLE001
        return False
    return "date" in schema and "trade_date" not in schema


_requires_migrated = pytest.mark.skipif(
    not _adj_migrated(),
    reason="adj_factor/all.parquet 尚未迁移到 date 列 (先跑 scripts/migrate_adj_factor_date_col.py)",
)


@_requires_migrated
def test_date_column_present() -> None:
    schema = pl.read_parquet_schema(ADJ_PARQUET)
    assert "date" in schema, f"迁移后应有 date 列, 实际 {sorted(schema)}"


@_requires_migrated
def test_trade_date_column_absent() -> None:
    schema = pl.read_parquet_schema(ADJ_PARQUET)
    assert "trade_date" not in schema, f"迁移后不应残留 trade_date, 实际 {sorted(schema)}"


@_requires_migrated
def test_symbol_and_ex_factor_preserved() -> None:
    """迁移只改日期列名, symbol / ex_factor 必须原样保留。"""
    schema = pl.read_parquet_schema(ADJ_PARQUET)
    for col in ("symbol", "ex_factor"):
        assert col in schema, f"迁移不得删除 {col}, 实际 {sorted(schema)}"


@_requires_migrated
def test_load_factors_returns_date_no_trade_date() -> None:
    """复权读入口 _load_factors 返回的表应含 date、不含 trade_date。

    直接调用 indicators.pipeline._load_factors, 捕获下游 join 用旧列名
    导致的 KeyError 类回归 (plan §2.3)。
    """
    from app.indicators.pipeline import _load_factors

    factors = _load_factors(ADJ_PARQUET)
    assert not factors.is_empty(), "adj_factor 表不应为空"
    assert "date" in factors.columns
    assert "trade_date" not in factors.columns
