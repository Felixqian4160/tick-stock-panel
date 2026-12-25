"""集成测试 — 在真实产物上验证核心功能。

依赖已生成的 17GB 窗口面板与回测账本；缺失时自动 skip（不误报失败）。

运行:
    cd scripts && ../backend/.venv/bin/python -m pytest dynic/tests -q
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dynic.audit import check_bt, check_ext
from dynic.stage5_backtest import metrics

PROJ = Path(__file__).resolve().parents[3]
RUNDIR = PROJ / "data/research/dynic_runs"

CASES = [
    # cfg, 区间, 期望收益, 期望成交数
    ("w60_K15L250_o0", "s2324", 52.09, 702),
    ("w60_K15L250_o0", "s1920", 55.19, 257),
    ("w20_K15L250_o0", "s2324", 48.93, 823),
]


@pytest.mark.parametrize("cfg,seg,ret,trades", CASES)
def test_real_backtest_ledger(cfg, seg, ret, trades):
    p = RUNDIR / cfg / f"{seg}.json"
    if not p.exists():
        pytest.skip(f"缺少账本 {p}")
    r = metrics(json.loads(p.read_text()))
    assert r["ok"], r
    assert r["ret_pct"] == pytest.approx(ret, abs=0.01)
    assert r["trades"] == trades
    assert abs(r["reconcile"]) < 1.0, "Σpnl 与 NAV 增量不一致"
    assert r["same_day_entry"] == 0 and r["same_day_exit"] == 0
    assert r["max_hold"] <= 70
    assert r["w_gt_4pct"] > 0, "排名加权未生效（被 1/M 钳制）"


@pytest.mark.parametrize("cfg", ["w60_K15L250_o0", "w20_K15L250_o0"])
def test_real_ext_semantics(cfg):
    ext = PROJ / f"data/ext_data/{cfg}/timeseries"
    if not ext.exists() or not any(ext.glob("date=*")):
        pytest.skip(f"缺少 ext {ext}")
    rows = check_ext(ext)
    bad = [r for r in rows if not r[1]]
    assert not bad, bad


def test_real_ext_beyond_coverage_has_no_gate_violation():
    """ext 起点必须晚于 IC 暖机完成日；否则说明用了未结算的 IC。"""
    ext = PROJ / "data/ext_data/w60_K15L250_o0/timeseries"
    if not ext.exists():
        pytest.skip("缺少 ext")
    first = sorted(p.name[5:] for p in ext.glob("date=*"))[0]
    # L=250 + LAG=21 + 2019 年 242 个交易日 ≈ 2020-04
    assert first >= "2020-04-01", f"ext 起点 {first} 早于暖机完成日"
