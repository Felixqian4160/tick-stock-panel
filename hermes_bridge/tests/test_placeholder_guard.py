"""恒真信号守卫的回归测试（不依赖 TSP，用桩客户端）。

背景: `cash_slot_t1` 的条件是 `close > 0`，对全池恒真，命中率 100%。
若不过滤，它会被当成卖出信号，把每一只持仓都判成 sell（实测产生 6 条假卖出）。
"""
from __future__ import annotations

import bridge.runner as runner
from bridge.planner import Limits
from bridge.runner import GuardConfig


class _StubClient:
    def __init__(self, *_a, **_kw) -> None:
        pass

    def health(self) -> bool:
        return True

    def signals(self):
        return [
            {
                "id": "always_on", "name": "恒真占位", "kind": "entry", "timeframe": "daily",
                "column": "signal_always_on", "enabled": True,
                "conditions": [{"left": "close", "op": ">", "right": 0,
                                "leftDays": 0, "rightDays": 0}],
            },
            {
                "id": "ambiguous_both", "name": "方向不明", "kind": "both", "timeframe": "daily",
                "column": "signal_ambiguous_both", "enabled": True,
                "conditions": [{"left": "close", "op": ">", "right": "ma20",
                                "leftDays": 0, "rightDays": 0}],
            },
            {
                "id": "ma_entry", "name": "站上均线", "kind": "entry", "timeframe": "daily",
                "column": "signal_ma_entry", "enabled": True,
                "conditions": [{"left": "close", "op": ">", "right": "ma20",
                                "leftDays": 0, "rightDays": 0}],
            },
            {
                "id": "ma_exit", "name": "跌破均线", "kind": "exit", "timeframe": "daily",
                "column": "signal_ma_exit", "enabled": True,
                "conditions": [{"left": "close", "op": "<", "right": "ma20",
                                "leftDays": 0, "rightDays": 0}],
            },
        ]

    def daily(self, symbol: str, days: int = 60, as_of: str | None = None):
        # 000001 站上均线（买信号），000002 跌破均线（卖信号）
        close = 11.0 if symbol.startswith("000001") else 8.0
        return [
            {"date": "2026-12-15", "symbol": symbol, "name": symbol[:6],
             "close": close, "ma20": 9.0},
            {"date": "2026-12-16", "symbol": symbol, "name": symbol[:6],
             "close": close, "ma20": 9.0},
        ]


def test_always_true_signal_is_excluded(monkeypatch):
    monkeypatch.setattr(runner, "TspClient", _StubClient)
    res = runner.run(pool=["000001.SZ", "000002.SZ"], positions={"000002.SZ": 0.1},
                     limits=Limits(max_positions=10), guard=GuardConfig(min_universe=2))
    payload = res.payload

    used = {i.signal_source for i in payload.instructions}
    assert not any("always_on" in u for u in used), f"恒真信号不应进入指令: {used}"
    assert payload.summary["excluded_placeholder_signals"] == 1

    reasons = [s.get("reason", "") for s in payload.skipped]
    assert any("恒真" in r for r in reasons), payload.skipped

    # 真正的买卖信号仍然生效
    assert ("000001.SZ", "buy") in {(i.symbol, i.action) for i in payload.instructions}
    assert ("000002.SZ", "sell") in {(i.symbol, i.action) for i in payload.instructions}


def test_normal_signal_under_threshold_kept(monkeypatch):
    """命中率低于阈值（这里是 50%）的正常信号必须保留。"""
    monkeypatch.setattr(runner, "TspClient", _StubClient)
    res = runner.run(pool=["000001.SZ", "000002.SZ"], limits=Limits(max_positions=10), guard=GuardConfig(min_universe=2))
    ids = {i.signal_source.split(":", 2)[2] for i in res.payload.instructions}
    assert "ma_entry" in ids
    assert "always_on" not in ids


def test_ambiguous_direction_signal_is_excluded(monkeypatch):
    """回归：kind=both 的信号方向不明确（「跌破MA20」曾被当成买入），不得生成指令。"""
    monkeypatch.setattr(runner, "TspClient", _StubClient)
    res = runner.run(pool=["000001.SZ", "000002.SZ"],
                     positions={"000002.SZ": 0.1},   # 卖出只对持仓生效
                     limits=Limits(max_positions=10), guard=GuardConfig(min_universe=2))
    payload = res.payload

    ids = {i.signal_source.split(":", 2)[2] for i in payload.instructions}
    assert "ambiguous_both" not in ids
    assert payload.summary["excluded_undirected_signals"] == 1
    assert any("方向不明确" in s.get("reason", "") for s in payload.skipped)

    # 方向明确的 entry / exit 仍然正常工作
    assert ("000001.SZ", "buy") in {(i.symbol, i.action) for i in payload.instructions}
    assert ("000002.SZ", "sell") in {(i.symbol, i.action) for i in payload.instructions}