# ruff: noqa: N812
"""R28 A4 统计脚本的正确性回归测试。

锁两个已确认的坑：
1. `to_matrix` 必须按日期索引对齐 —— 若某因子在某采样日全空，该行会从
   pivot 结果里消失；按位置对齐会让后面所有行错位，IC 静默算错。
2. 换手代理与 IC 必须只对「同一行同一批标的」成立，NaN 成对剔除。
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pytest

pl = pytest.importorskip("polars")

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r28_factor_oos_stats as S  # noqa: E402

D1, D2, D3 = dt.date(2026, 1, 5), dt.date(2026, 1, 19), dt.date(2026, 2, 2)
DATES = [D1, D2, D3]
SYMS = ["A", "B", "C"]


def test_to_matrix_aligns_rows_by_date_not_position():
    """D2 整天缺失时，D3 的数据必须仍落在第 3 行（而不是被上提到第 2 行）。"""
    df = pl.DataFrame({
        "date": [D1, D1, D1, D3, D3, D3],
        "symbol": SYMS * 2,
        "v": [1.0, 2.0, 3.0, 7.0, 8.0, 9.0],
    }).with_columns(pl.col("date").cast(pl.Date))

    m = S.to_matrix(df, "v", DATES, SYMS)
    assert m.shape == (3, 3)
    assert list(m[0]) == [1.0, 2.0, 3.0]
    assert np.isnan(m[1]).all(), "D2 缺失必须是 NaN 行"
    assert list(m[2]) == [7.0, 8.0, 9.0], "D3 被上提到 D2 行 = 错位 bug"


def test_to_matrix_missing_symbol_becomes_nan_column():
    """缺某个标的时该列必须是 NaN，不能压缩列位置。"""
    df = pl.DataFrame({
        "date": [D1, D1],
        "symbol": ["A", "C"],
        "v": [1.0, 3.0],
    }).with_columns(pl.col("date").cast(pl.Date))
    m = S.to_matrix(df, "v", DATES, SYMS)
    assert m.shape == (3, 3)
    assert m[0, 0] == 1.0 and np.isnan(m[0, 1]) and m[0, 2] == 3.0


def test_row_rank_pct_skips_thin_days():
    """单日标的数不足 MIN_STOCKS 时必须返回 NaN，不能给出虚假 IC。"""
    m = np.array([[1.0, 2.0, 3.0], [np.nan, np.nan, 1.0]])
    pct = S.row_rank_pct(m)
    assert np.isnan(pct[1]).all(), "2 只股票的日子必须整行 NaN"


def test_rowwise_corr_requires_pairwise_valid():
    """成对有效值不足 MIN_STOCKS 时不给相关系数；够数时正常给。"""
    k = S.MIN_STOCKS + 10
    a = np.full((2, k), np.nan)
    a[0, :2] = 1.0                    # 第 0 行只有 2 个有效值
    a[1, :] = np.arange(k, dtype=float)
    b = np.tile(np.arange(k, dtype=float), (2, 1))
    c = S.rowwise_corr(a, b)
    assert np.isnan(c[0]), "2 个有效值必须返回 NaN"
    assert c[1] == pytest.approx(1.0)


def test_summarize_returns_none_on_too_few_dates():
    """样本不足时必须返回 None，不能拿 2 个观测编出 IC_IR。"""
    pct = np.full((3, 40), np.nan)
    fwd_rank = np.full((3, 40), np.nan)
    fwd = np.full((3, 40), np.nan)
    assert S.summarize("x", "w", pct, fwd_rank, fwd, 0.0) is None


def test_ls_spread_is_top_minus_bottom():
    """多空 = 前 10% 均值 − 后 10% 均值（方向不能反）。"""
    lo = np.linspace(0.02, 0.09, 20)
    hi = np.linspace(0.91, 0.98, 20)
    pct = np.concatenate([lo, hi])
    fwd = np.concatenate([np.full(20, -0.01), np.full(20, 0.02)])
    v = S.ls_spread(pct[None, :], fwd[None, :])
    assert v[0] == pytest.approx(0.03)


def test_drop_nulls_does_not_remove_nan_trap():
    """已确认 bug 的回归：polars 的 drop_nulls 不掉 float NaN。

    面板里空值多为 NaN；若只 drop_nulls 会把全 NaN 列当成有数据，
    再喂给 rank → 共享同一 NaN 行 → 该因子永远不会进统计或给出假统计。
    这里锁「过滤必须同时用 is_finite」这一写法。
    """
    df = pl.DataFrame({"x": [1.0, float("nan"), None, 2.0]})
    assert df.drop_nulls("x").height == 3, "drop_nulls 只掉 null，不掉 NaN"
    kept = df.filter(pl.col("x").is_not_null() & pl.col("x").is_finite())
    assert kept.height == 2


def test_summarize_handles_all_nan_matrix():
    """全 NaN 矩阵必须返回 None，不留假统计。"""
    n_d, n_s = 20, 40
    pct = np.full((n_d, n_s), np.nan)
    fwd_rank = np.full((n_d, n_s), np.nan)
    fwd = np.full((n_d, n_s), np.nan)
    assert S.summarize("u", "w", pct, fwd_rank, fwd, 0.0) is None
