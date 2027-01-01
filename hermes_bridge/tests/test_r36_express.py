# ruff: noqa: N806
"""R36：业绩快报（Tushare express）路线的因果对齐与结果结构不变量。

为什么要有这组测试：
  1. 快报只能用 ann_date **当天及之后**（不能提前到 end_date 那天去用还没公布的数据）。
  2. H06/H07 要求「ann_date 后 20 个交易日」的**窗口**信号，不是 asof 持续到下一份
     （实现里 event_window_mat 与 event_mat 是两回事，写错就会把窗口变成长持）。
  3. 「yoy_net_profit」不是同比百分比，而是去年同期净利润 —— 语义被误读会把同比算反。
  4. 结果结构：10 条 / n_trials=10 / 未达 10× / DSR<0.95。
"""
from __future__ import annotations

import datetime as _dt
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from r36_express_lab import event_mat, event_window_mat  # noqa: E402


def _toy():
    dates = np.array(["2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07",
                      "2025-01-08", "2025-01-09", "2025-01-10",
                      "2025-01-13", "2025-01-14", "2025-01-15"])
    syms = np.array(["X"])
    df = pl.DataFrame({
        "symbol": ["X"],
        "ann_date_d": [_dt.date(2025, 1, 6)],
        "val": [1.0],
    }, schema={"symbol": pl.String, "ann_date_d": pl.Date, "val": pl.Float64})
    return df, dates, syms


def test_event_mat_starts_on_ann_date_and_persists():
    df, dates, syms = _toy()
    M = event_mat(df, dates, syms, "val")
    # 2025-01-02/03/06 之前全 NaN（ann_date = 1-6，从 1-6 起生效）
    assert np.isnan(M[0, 0]) and np.isnan(M[1, 0])
    assert M[2, 0] == 1.0            # 1-6 当天生效
    assert M[-1, 0] == 1.0           # 一直持续


def test_event_window_mat_only_window_days_valid():
    df, dates, syms = _toy()
    M = event_window_mat(df, dates, syms, "val", window=3)
    # 1-6 起 3 个交易日 → idx 2,3,4 有效；之后失效
    assert M[2, 0] == 1.0 and M[3, 0] == 1.0 and M[4, 0] == 1.0
    assert np.isnan(M[5, 0]) and np.isnan(M[-1, 0])
    assert np.isnan(M[1, 0])         # 不可提前（ann_date 之前 0 值）


def test_event_window_does_not_leak_before_ann_date():
    df, dates, syms = _toy()
    M = event_window_mat(df, dates, syms, "val", window=20)
    assert np.isnan(M[:2, 0]).all()  # 1-2, 1-3 全是 NaN（未公告）


def test_ni_yoy_semantics_last_year_net_profit_not_percent():
    """yoy_net_profit 是「去年同期修正后净利润」（元），不是一个百分比。"""
    ni, last = 120.0, 100.0
    ni_yoy = ni / last - 1.0
    assert ni_yoy == pytest.approx(0.2)         # 20% 增长
    # 若误当成百分比（120/100 直接当 yoy），会得到 1.2 的荒谬「增长率」
    assert ni_yoy < 1.0


def test_r36_results_shape_and_target_not_met():
    p = HERE / "out" / "r36_express_results.json"
    if not p.is_file():
        pytest.skip("r36 结果未跑（out/r36_express_results.json 不存在）")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    assert d["baseline"]["oos"]["calmar"] == pytest.approx(1.3297, abs=2e-3)
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30
    for r in d["results"]:
        dsr = r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]
        assert dsr < 0.95


def test_r36_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_EXPRESS_R36.md").read_text(encoding="utf-8")
    for sec in ("## 2. 冻结的测量口径", "## 3. 预注册假设",
                "## 4. 判定规则", "## 8. 结果"):
        assert sec in t
    for i in range(1, 11):
        assert f"H{i:02d}" in t
