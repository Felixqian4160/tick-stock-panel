"""B3：候选子集开关的测试。

要求：planner 支持只读 validated_signals.json 的候选子集，默认仍全量；
空子集必须显式报错（不得静默产出 0 条指令）。
"""
from __future__ import annotations

import json

import pytest

import bridge.runner as runner
from bridge.cli import _load_signal_subset
from bridge.planner import Limits
from bridge.runner import GuardConfig


class _Stub:
    """两只股票，只有 000001.SZ 命中（close=9 < 10），两个卖出信号都命中它。"""

    def health(self) -> bool:
        return True

    def signals(self):
        return [
            {"id": "ma10_breakdown", "name": "跌破MA10", "kind": "both", "timeframe": "daily",
             "column": "signal_ma10_breakdown", "enabled": True,
             "conditions": [{"left": "close", "op": "<", "right": 10,
                             "leftDays": 0, "rightDays": 0}]},
            {"id": "ma20_breakdown", "name": "跌破MA20", "kind": "both", "timeframe": "daily",
             "column": "signal_ma20_breakdown", "enabled": True,
             "conditions": [{"left": "close", "op": "<", "right": 10,
                             "leftDays": 0, "rightDays": 0}]},
        ]

    def daily(self, symbol: str, days: int = 60, as_of: str | None = None):
        price = 9.0 if symbol == "000001.SZ" else 11.0
        return [{"date": f"2026-12-{i:02d}", "symbol": symbol, "close": price,
                 "name": symbol[:6]} for i in range(1, 13)]


def _run(monkeypatch, **kw):
    monkeypatch.setattr(runner, "TspClient", lambda *a, **k: _Stub())
    return runner.run(pool=["000001.SZ", "000002.SZ"], positions={"000001.SZ": 0.2},
                      limits=Limits(max_positions=5),
                      guard=GuardConfig(min_universe=2), **kw)


def test_subset_limits_signals_to_validated_list(monkeypatch):
    res = _run(monkeypatch, signal_subset=["ma10_breakdown"])
    ids = {i.signal_source.split(":", 2)[2] for i in res.payload.instructions}
    assert ids == {"ma10_breakdown"}, f"子集未生效: {ids}"
    assert res.signals_total == 1


def test_default_is_full_library(monkeypatch):
    """不传 signal_subset 时行为不变（两个信号都参与）。"""
    res = _run(monkeypatch)
    assert res.signals_total == 2
    ids = {i.signal_source.split(":", 2)[2] for i in res.payload.instructions}
    assert "ma10_breakdown" in ids


def test_empty_subset_raises(tmp_path):
    """空候选子集必须显式报错，不能静默返回空清单。"""
    p = tmp_path / "validated.json"
    p.write_text(json.dumps({
        "solution_found": False, "candidates": [],
        "conclusion": "MDD<=15% 无解",
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="候选子集为空"):
        _load_signal_subset(str(p))


def test_subset_file_parses_candidates(tmp_path):
    p = tmp_path / "validated.json"
    p.write_text(json.dumps({
        "candidates": [{"signal_id": "a"}, {"signal_id": "b"}],
    }), encoding="utf-8")
    assert _load_signal_subset(str(p)) == ["a", "b"]
    assert _load_signal_subset("") is None
