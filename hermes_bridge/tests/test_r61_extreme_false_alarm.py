"""R61 极端行情误报率分析（离线模拟）：锁关键数字与口径声明。

反例/踩坑记录：
  - 「误报率」不能用触发后 20 日收益 > 0 直接当误报（样本里 warn 段 fwd20 平均 +3.50%，
    但这只是「回撤底部附近」的结果，不是「假警报」的判据）。
  - 序列里 60 日跌幅 < -15% 的情形从未发生 → 该定义下漏报必须写「未验证」，不能写 0。
  - nav 峰值从序列第一天起（与 r50_monitor_gate.py 的 peak 遍历一致），
    不加前置 NAV=1.0 —— 否则 md 与 json 数字会与 r50 逻辑不一致。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r61_extreme_false_alarm.json"
MD = HERE / "R61_EXTREME_FALSE_ALARM.md"


def _rec():
    assert OUT.is_file(), "缺 out/r61_extreme_false_alarm.json（跑 scripts/r61_extreme_false_alarm.py）"
    return json.loads(OUT.read_text(encoding="utf-8"))


def test_sample_numbers_locked():
    d = _rec()
    assert d["n_days"] == 1927
    assert abs(d["total_return"] - 0.9778) < 1e-3
    assert abs(d["max_drawdown"] + 0.1534) < 1e-3


def test_baseline_triggers_locked():
    b = _rec()["baseline"]
    assert b["warn_days"] == 120 and b["warn_episodes"] == 16
    assert b["crit_days"] == 3 and b["crit_episodes"] == 2
    assert b["warn_mean_lead_days"] == 1.625
    fwd = b["warn_fwd20"]
    assert fwd["n"] == 14 and abs(fwd["mean"] - 0.03502) < 1e-4
    assert fwd["pos"] == 12 and fwd["neg"] == 2


def test_missed_detection_reports_unverified_for_absent_scenario():
    md = _rec()["missed_detection"]
    a = md["extreme_def_A_single_day_lt_-3pct"]
    assert a["n_days"] == 12 and a["silent_days"] == 9
    assert abs(a["miss_rate"] - 0.75) < 1e-6
    # 序列内未发生的情形必须显式标未验证，不得写 0
    txt = json.dumps(md, ensure_ascii=False)
    assert "未验证" in txt or "unverified" in txt.lower()


def test_threshold_scan_is_monotonic_in_days():
    scan = _rec()["threshold_scan"]
    assert len(scan) >= 10
    days = [s["warn_days"] for s in scan]
    assert all(days[i] >= days[i + 1] for i in range(len(days) - 1)), "阈值越松触发天数应越多"


def test_md_declares_offline_caliber():
    assert MD.is_file()
    t = MD.read_text(encoding="utf-8")
    assert "离线" in t and ("不是真实账户" in t or "非在线误报率" in t)
    assert "未验证" in t
