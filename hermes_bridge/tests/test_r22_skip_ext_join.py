"""回归测试：重建路径可跳过 ext join 的**前提**与**等价性**（I20）。

设计要点：
- `compute_enriched(..., attach_extensions=False)` 只允许用在「产物随后被
  `_select_storage_cols` 裁到 15 列」的重建路径（run_pipeline / 增量 / 修补）。
- 前提 1：`ENRICHED_STORAGE_COLS` 里**没有任何** `ext_*` / `signal_*` 列。
- 前提 2：跳过后 15 列存储列与不跳时**逐值相同**（否则这个优化就改变了落盘数据）。
- 反面：**评分/回测路径不得跳过**（它们的消费者要 ext 列，见 I17）。

若哪天 `ENRICHED_STORAGE_COLS` 加入了 ext 列，这组测试会立刻失败 ——
那意味着这个优化不再安全，必须回滚。
"""
from __future__ import annotations

from datetime import date

import pytest

pl = pytest.importorskip("polars")


def test_storage_cols_contain_no_ext_or_signal_columns():
    """前提 1：存储列不能含任何 ext_* / signal_* 列。"""
    from app.indicators import pipeline

    cols = list(pipeline.ENRICHED_STORAGE_COLS)
    bad = [c for c in cols if c.startswith("ext_") or c.startswith("signal_")]
    assert not bad, (
        f"ENRICHED_STORAGE_COLS 出现 {bad} —— attach_extensions=False 不再安全，必须回滚"
    )


def test_skip_ext_keeps_storage_columns_bit_identical(monkeypatch):
    """前提 2：attach_extensions=False 与 True 的存储列逐值相同。

    在受控小数据上做（不依赖生产数据目录），覆盖换手率与连板两条存储派生列。
    """
    from app.indicators import pipeline

    n = 5
    syms = ["600001.SH"] * n
    dates = [date(2026, 10, 1 + i) for i in range(n)]
    raw = pl.DataFrame({
        "symbol": syms,
        "date": dates,
        "open": [10.0, 10.2, 10.4, 10.1, 10.3],
        "high": [10.5, 10.6, 10.7, 10.5, 10.8],
        "low": [9.8, 10.0, 10.1, 9.9, 10.0],
        "close": [10.1, 10.3, 10.5, 10.2, 10.4],
        "volume": [1_000_000.0] * n,
        "amount": [10_000_000.0] * n,
    })
    instruments = pl.DataFrame({
        "symbol": ["600001.SH"],
        "float_shares": [1.0e9],
        "total_shares": [2.0e9],
        "name": ["测试"],
        "limit_up": [11.0],
        "limit_down": [9.0],
    })

    on = pipeline.compute_enriched(raw, instruments=instruments, attach_extensions=True)
    off = pipeline.compute_enriched(raw, instruments=instruments, attach_extensions=False)

    s_on = pipeline._select_storage_cols(on)
    s_off = pipeline._select_storage_cols(off)

    assert s_on.columns == s_off.columns, (s_on.columns, s_off.columns)
    assert s_on.equals(s_off), "跳过 ext join 改变了存储列 —— 优化不安全"


def test_rebuild_paths_pass_attach_extensions_false():
    """重建路径（产物会被裁到存储列）必须传 attach_extensions=False。"""
    import inspect

    from app.indicators import pipeline

    src = inspect.getsource(pipeline)
    # 三处重建调用点都应带 attach_extensions=False
    assert src.count("attach_extensions=False") >= 3, (
        "重建路径应显式跳过 ext join（否则每个 symbol 批都要读 74 张扩展表）"
    )
