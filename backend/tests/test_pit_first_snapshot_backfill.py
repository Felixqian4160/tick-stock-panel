"""回归测试: PIT 首快照之前的交易日不得被整段丢弃。

背景缺陷: `_filter_pit` 用 join_asof(strategy="backward"), 早于 PIT 首个快照的
交易日拿不到 snapshot_date (null), 随后 semi join 一条都匹配不上, 整段静默消失。
实测 2010-01-04~01-28 共 19 个交易日、31,221 行日K从未进入 factor_values。

修复语义: 早于首个快照的日子按"最早已知成分股"回填, 与前向 asof 语义一致
(只使用已发生的快照, 不引入未来信息)。
"""
from __future__ import annotations

from datetime import date

import polars as pl

from app.services.factor_values_build import _filter_pit


def _panel() -> pl.DataFrame:
    return pl.DataFrame({
        "date": [date(2026, 1, 2), date(2026, 1, 5), date(2026, 2, 2), date(2026, 2, 3)],
        "symbol": ["A", "A", "A", "A"],
    })


def test_dates_before_first_snapshot_are_kept() -> None:
    pit = pl.DataFrame({
        "snapshot_date": [date(2026, 1, 30), date(2026, 2, 2)],
        "symbol": ["A", "A"],
    })
    out = _filter_pit(_panel(), pit)
    # 2026-01-02 / 01-05 早于首个快照 01-30, 必须回填首个快照而不是被丢弃
    assert out.height == 4
    assert set(out["date"].to_list()) == {
        date(2026, 1, 2), date(2026, 1, 5), date(2026, 2, 2), date(2026, 2, 3)
    }


def test_symbol_not_in_first_snapshot_is_dropped_before_it() -> None:
    """回填不等于"不过滤": 首个快照里没有的股票, 在早于快照的日子仍应被剔除。"""
    pit = pl.DataFrame({
        "snapshot_date": [date(2026, 1, 30)],
        "symbol": ["A"],
    })
    panel = pl.DataFrame({
        "date": [date(2026, 1, 2), date(2026, 1, 2)],
        "symbol": ["A", "B"],
    })
    out = _filter_pit(panel, pit)
    assert out["symbol"].to_list() == ["A"]


def test_backward_asof_still_uses_most_recent_snapshot() -> None:
    """正常区间的映射语义不受影响: 用 <= 当日的最近快照。"""
    # 2026-01-30 快照只有 A; 2026-02-05 快照只有 B
    pit = pl.DataFrame({
        "snapshot_date": [date(2026, 1, 30), date(2026, 2, 5)],
        "symbol": ["A", "B"],
    })
    panel = pl.DataFrame({
        "date": [date(2026, 2, 3), date(2026, 2, 6)],
        "symbol": ["A", "B"],
    })
    out = _filter_pit(panel, pit).sort("date")
    # 02-03 落在 01-30 快照 → 保留 A; 02-06 落在 02-05 快照 → 保留 B
    assert out["symbol"].to_list() == ["A", "B"]
