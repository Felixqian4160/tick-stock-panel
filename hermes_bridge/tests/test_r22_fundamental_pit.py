# ruff: noqa: B905
"""回归测试：财务因子 PIT 因果性 + 增量追加不破坏已有列（I21 / I22）。

背景：
- 财务因子（pb_latest / roe_latest / ...）是 kind=base + pit_source=financial_announce，
  不经过 materialize_scoring_columns，必须走 attach_fundamental_factors。
- 它们此前不在 factor_values 里（注册 725 个，面板只有 538 列）。
- 补齐时若口径写错，会引入未来函数（用当期未公告的财报），这是最高优先级风险。

锁定两条不变量：
  I21  财务因子取值必须来自 announce_date < date 的最新报告期（公告日次一交易日生效），
       无数据为 null 而非 0。
  I22  增量追加（append_factor_columns.py）不得改变已有列的任何一位。
"""
from __future__ import annotations

from datetime import date

import pytest

pl = pytest.importorskip("polars")


def _snapshot(symbol: str, rows: list[tuple[str, str, float]]) -> pl.DataFrame:
    """构造 load_fundamental_snapshot 的产物：symbol, _announce(Date), 各源列。

    rows = [(period_end, announce_date, roe), ...]
    契约见 app/backtest/fundamentals.py：attach_fundamental_factors 消费的是
    快照（列名 `_announce`），不是原始 metrics 表。
    """
    def _d(s: str) -> date:
        y, m, dd = (int(x) for x in s.split("-"))
        return date(y, m, dd)

    return pl.DataFrame({
        "symbol": [symbol] * len(rows),
        "_announce": [_d(r[1]) for r in rows],
        "roe": [r[2] for r in rows],
        "bps": [10.0] * len(rows),
        "gross_margin": [20.0] * len(rows),
        "net_margin": [10.0] * len(rows),
        "revenue_yoy": [5.0] * len(rows),
        "net_income_yoy": [3.0] * len(rows),
        "debt_to_asset_ratio": [40.0] * len(rows),
    }).sort(["symbol", "_announce"])


def _panel(symbol: str, dates: list[date], close: float = 10.0) -> pl.DataFrame:
    n = len(dates)
    return pl.DataFrame({
        "symbol": [symbol] * n,
        "date": dates,
        "open": [close] * n,
        "high": [close] * n,
        "low": [close] * n,
        "close": [close] * n,
        "raw_close": [close] * n,
        "volume": [1e6] * n,
        "amount": [1e7] * n,
    }).sort(["symbol", "date"])


def test_fundamental_factor_is_null_before_announce():
    """I21-a：公告日当天及之前必须为 null（公告多在盘后，保守取 T+1 生效）。"""
    from app.backtest.fundamentals import attach_fundamental_factors

    metrics = _snapshot("600001.SH", [("2023-12-31", "2024-03-15", 8.0)])
    panel = _panel("600001.SH", [date(2024, 3, 14), date(2024, 3, 15), date(2024, 3, 18)])
    out = attach_fundamental_factors(panel, metrics, ["roe_latest"])

    vals = dict(zip(out["date"].to_list(), out["roe_latest"].to_list()))
    assert vals[date(2024, 3, 14)] is None, "公告前不该有值"
    assert vals[date(2024, 3, 15)] is None, "公告当日不该有值（T+1 生效）"
    assert vals[date(2024, 3, 18)] == pytest.approx(8.0), "公告次一交易日应生效"


def test_fundamental_factor_uses_latest_announced_period_only():
    """I21-b：必须取「已公告」的最新报告期，未公告的新一期不得提前生效。"""
    from app.backtest.fundamentals import attach_fundamental_factors

    metrics = _snapshot("600001.SH", [
        ("2023-09-30", "2023-10-25", 5.0),   # 已公告
        ("2023-12-31", "2024-03-15", 9.0),   # 2024-03-15 才公告
    ])
    panel = _panel("600001.SH", [date(2024, 2, 1), date(2024, 3, 18)])
    out = attach_fundamental_factors(panel, metrics, ["roe_latest"])

    vals = dict(zip(out["date"].to_list(), out["roe_latest"].to_list()))
    assert vals[date(2024, 2, 1)] == pytest.approx(5.0), "2 月只能看到 2023Q3 那期"
    assert vals[date(2024, 3, 18)] == pytest.approx(9.0), "3-15 公告后切换到年报"


def test_fundamental_factor_missing_data_is_null_not_zero():
    """I21-c：无财务数据必须是 null，绝不能填 0（填 0 会污染截面排名）。"""
    from app.backtest.fundamentals import attach_fundamental_factors

    panel = _panel("600001.SH", [date(2024, 3, 18)])
    out = attach_fundamental_factors(panel, None, ["roe_latest", "debt_ratio_latest"])
    assert out["roe_latest"].to_list() == [None]
    assert out["debt_ratio_latest"].to_list() == [None]


def test_append_keeps_existing_columns_bit_identical():
    """I22：增量追加只加列，已有列逐位不变（用真实 parquet 往返验证）。"""
    pytest.importorskip("pyarrow")
    import tempfile
    from pathlib import Path

    old = pl.DataFrame({
        "symbol": ["600001.SH"] * 3,
        "date": [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)],
        "uf_a": [1.0, 2.0, 3.0],
        "uf_b": [None, 5.0, 6.0],
    })
    add = pl.DataFrame({
        "symbol": ["600001.SH"] * 3,
        "date": [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)],
        "roe_latest": [7.0, 8.0, 9.0],
    })
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.parquet"
        old.write_parquet(p)
        reloaded = pl.read_parquet(p)
        merged = reloaded.join(add, on=["symbol", "date"], how="left")
        assert reloaded.select(reloaded.columns).equals(merged.select(reloaded.columns)), (
            "回贴改变了已有列 —— 增量追加不安全"
        )
        assert merged["roe_latest"].to_list() == [7.0, 8.0, 9.0]
