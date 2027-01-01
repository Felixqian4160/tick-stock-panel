"""R22 回归测试: turnover_rate 单位契约 + ts_sma 因子层注册。

两个已确认的 bug（复现步骤写在各自 docstring 里）:

1. turnover_rate 被放大 10^6（混合两种错法）:
   - `volume` 的契约是「股」(field_contract.py), 公式却按「手」写
     `volume * 10000 / float_shares` → 数值放大 100 倍
   - `financials/shares/part.parquet` 的 float_shares 是「万股」(Tushare
     daily_basic.float_share), 下游当「股」用 → 再放大 10000 倍
   复现: 读 `data/kline_daily_enriched/date=2026-12-22`, 取 000001.SZ:
     volume=143,612,088, float_shares=1,940,568.5(万股) → 旧公式得 740,051%,
     实际当日换手 0.74%。修好后 turnover_rate = volume*100/float_shares(股)。

2. ts_sma 只在 _CHART_OPERATORS 里登记, 因子层 OPERATORS 漏登记:
   uf_gtja_024/067/068/079/102/151 六个因子注册报 E002「未知函数: ts_sma」
   并静默消失 (因子数 717 → 725)。
"""
from __future__ import annotations

from datetime import date

import polars as pl
import pytest

from app.factors import dsl
from app.indicators import pipeline
from app.share_capital import apply_historical_float_shares


def test_ts_sma_registered_in_factor_layer_operators() -> None:
    """ts_sma 必须在因子层 OPERATORS 里 (不只是 _CHART_OPERATORS)。"""
    assert "ts_sma" in dsl.OPERATORS
    assert "ts_sma" in dsl._ALL_OPERATORS
    assert "ts_sma" in dsl._ALL_TS_OPERATORS  # 窗口算子: 需进时序算子集合


def test_ts_sma_compiles_and_matches_weighted_ewm() -> None:
    """ts_sma(x, n, m) 语义 = TA-Lib SMA: ewm(alpha=m/n, adjust=False)。"""
    compiled = dsl.compile_formula("ts_sma(close, 5, 2)")
    assert compiled.ok, [e.to_dict() for e in compiled.errors]
    assert compiled.frame_transform is not None

    df = pl.DataFrame({
        "symbol": ["A"] * 8,
        "date": [date(2026, 1, d) for d in range(1, 9)],
        "close": [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0],
        "volume": [1000.0] * 8,
        "amount": [10000.0] * 8,
    })
    out = compiled.frame_transform(df)
    assert out is not None
    got = out[dsl.FACTOR_COLUMN].to_list()
    expect = (
        df["close"]
        .ewm_mean(alpha=2 / 5, adjust=False, min_samples=5)
        .to_list()
    )
    # 前 4 个窗口不足 → null; 第 5 个起必须与加权 ewm 完全一致
    assert got[:4] == [None, None, None, None]
    for a, b in zip(got[4:], expect[4:], strict=True):
        assert a == pytest.approx(b)


def test_turnover_rate_uses_share_unit_volume_and_float_shares() -> None:
    """换手率(%) = volume(股) * 100 / float_shares(股)。

    旧公式 volume*10000/float_shares 把 volume 当「手」→ 放大 100 倍。
    """
    bars = pl.DataFrame({
        "symbol": ["600000.SH"],
        "date": [date(2024, 4, 15)],
        "volume": [1_000_000.0],        # 100 万股
    })
    instruments = pl.DataFrame({
        "symbol": ["600000.SH"],
        "float_shares": [200_000_000.0],  # 2 亿股 → 换手 0.5%
    })
    out = pipeline.compute_limit_signals(
        bars, instruments, needed={"turnover_rate"},
    )
    assert out["turnover_rate"][0] == pytest.approx(0.5)


def test_share_table_wan_shares_converted_to_shares() -> None:
    """shares 表 float_shares 单位是「万股」, 必须 ×10000 变成「股」。

    旧代码直接当「股」用 → 换手率放大 10000 倍。
    """
    rows = pl.DataFrame({
        "symbol": ["600000.SH"],
        "date": [date(2024, 6, 1)],
        "float_shares": [200_000_000.0],  # instruments 口径: 股
    })
    shares = pl.DataFrame({
        "symbol": ["600000.SH"],
        "period_end": ["2024-03-31"],
        "announce_date": ["2024-04-15"],
        "float_shares": [10_000.0],       # 万股 → 10_000 万股 = 1 亿股
    })
    out = apply_historical_float_shares(rows, shares, today=date(2026, 1, 1))
    assert out["float_shares"].to_list() == [100_000_000.0]
