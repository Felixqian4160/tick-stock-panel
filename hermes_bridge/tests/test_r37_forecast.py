"""R37：业绩预告（Tushare forecast）路线的语义与结果结构不变量。

为什么要有这组测试：
  1. `type` 序数是**预注册写死**的映射，新增类型必须显式进表，不能静默变 None。
  2. `rev`（预告修正）只在同一 (symbol, end_date) 有 ≥2 次公告时才定义；
     单次公告不能凭空造出「修正」。
  3. 抓取脚本必须「失败不落盘」——否则被限流的空分块会被当成完成，
     后续所有结论都建立在残缺数据上（R37 §9 的事故）。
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

from r37_forecast_lab import TYPE_SCORE, revision_events  # noqa: E402


def test_type_score_covers_all_known_types():
    """预注册 §3 的 11 个类型必须都在表里（新增类型要显式进表）。"""
    known = {"预增", "略增", "扭亏", "续盈", "减亏", "不确定",
             "略减", "预减", "首亏", "续亏", "增亏"}
    assert known == set(TYPE_SCORE), set(TYPE_SCORE) ^ known
    assert TYPE_SCORE["预增"] > 0 and TYPE_SCORE["首亏"] < 0


def test_type_score_ordering_is_monotone_in_direction():
    """同方向内顺序不能反：预增 > 略增 > 续盈 ≥ 不确定 > 略减 > 预减。"""
    assert TYPE_SCORE["预增"] > TYPE_SCORE["略增"] > TYPE_SCORE["续盈"]
    assert TYPE_SCORE["续盈"] > TYPE_SCORE["略减"] > TYPE_SCORE["预减"]
    assert TYPE_SCORE["不确定"] == 0


def _fc(rows):
    return pl.DataFrame(rows, schema={
        "symbol": pl.String, "end_date_d": pl.Date, "ann_date_d": pl.Date,
        "pc_mid": pl.Float64}, orient="row")


def test_revision_requires_two_announcements():
    """只有一次公告 → 不能定义修正（必须被过滤掉）。"""
    single = _fc([("A", _dt.date(2025, 6, 30), _dt.date(2025, 7, 10), 10.0)])
    assert revision_events(single).height == 0


def test_revision_is_last_minus_first_and_uses_last_ann_date():
    """两次公告：rev = 最新 − 首次；事件时点 = 最晚 ann_date。"""
    two = _fc([
        ("A", _dt.date(2025, 6, 30), _dt.date(2025, 7, 10), 10.0),
        ("A", _dt.date(2025, 6, 30), _dt.date(2025, 7, 20), 25.0),
    ])
    g = revision_events(two)
    assert g.height == 1
    assert g["rev"][0] == pytest.approx(15.0)
    assert g["ann_date_d"][0] == _dt.date(2025, 7, 20)


def test_revision_is_per_period_not_across_periods():
    """不同报告期各自独立：不能把上期公告当成本期的「首次」。"""
    mixed = _fc([
        ("A", _dt.date(2025, 6, 30), _dt.date(2025, 7, 10), 10.0),
        ("A", _dt.date(2025, 12, 31), _dt.date(2026, 1, 20), -5.0),
    ])
    assert revision_events(mixed).height == 0


def test_fetch_script_does_not_persist_incomplete_chunk():
    """抓取脚本必须「有失败就不落盘」（R37 §9 限流事故的回归）。"""
    src = (SCRIPTS / "r37_fetch_forecast.py").read_text(encoding="utf-8")
    assert "if fails:" in src
    assert "不落盘" in src
    assert "time.sleep(args.sleep)" in src


def test_r37_results_shape_and_target_not_met():
    p = HERE / "out" / "r37_forecast_results.json"
    if not p.is_file():
        pytest.skip("r37 结果未跑")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    assert d["baseline"]["oos"]["calmar"] == pytest.approx(1.3297, abs=2e-3)
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30
    for r in d["results"]:
        dsr = r["dsr"]["dsr"] if isinstance(r["dsr"], dict) else r["dsr"]
        assert dsr < 0.95


def test_r37_prereg_sections_frozen_structure():
    t = (HERE / "PREREG_FORECAST_R37.md").read_text(encoding="utf-8")
    for sec in ("## 2. 冻结的测量口径", "## 3. 预注册假设",
                "## 4. 判定规则", "## 8. 结果", "## 9. 数字自更正"):
        assert sec in t
    for i in range(1, 11):
        assert f"H{i:02d}" in t
