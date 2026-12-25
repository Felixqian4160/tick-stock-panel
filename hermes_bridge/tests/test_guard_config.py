"""阶段 A1/A2 的单元测试（桩客户端，不依赖 TSP）。

A1 双条件 = 命中率 ≥ 阈值 **且** |收益区分度| < 阈值 才剔除。
两个分支都必须有测试，否则「双条件」只是文字承诺：
  - 高命中 + 无区分度 → 剔除
  - 高命中 + 有明显区分度 → 保留
A2 = 未命中方向词表的新信号必须落在 unclassified 桶，不能与「已知无方向」混为一谈。
"""
from __future__ import annotations

from dataclasses import replace

import bridge.runner as runner
from bridge.planner import Limits
from bridge.runner import GuardConfig

# 条件：close > 10.5 → 命中组（11 起涨），非命中组（9 起涨，12 天后仍 < 10.5）
_ENTRY = {
    "id": "hit_high", "name": "高命中买入", "kind": "entry", "timeframe": "daily",
    "column": "signal_hit_high", "enabled": True,
    "conditions": [{"left": "close", "op": ">", "right": 10.5,
                    "leftDays": 0, "rightDays": 0}],
}
_UNCLASSIFIED = {
    "id": "brand_new_signal", "name": "新信号", "kind": "both", "timeframe": "daily",
    "column": "signal_brand_new_signal", "enabled": True,
    "conditions": [{"left": "close", "op": ">", "right": 0,
                    "leftDays": 0, "rightDays": 0}],
}


class _Stub:
    """9 只命中（close=11）、1 只不命中（close=9）；收益曲线可配置。"""

    def __init__(self, hit_ret: float, miss_ret: float) -> None:
        self.hit_ret = hit_ret
        self.miss_ret = miss_ret

    def health(self) -> bool:
        return True

    def signals(self):
        return [_ENTRY, _UNCLASSIFIED]

    def daily(self, symbol: str, days: int = 60, as_of: str | None = None):
        hit = not symbol.endswith("000010.SZ")
        price0 = 11.0 if hit else 9.0
        ret = self.hit_ret if hit else self.miss_ret
        rows = []
        price = price0
        for i in range(12):
            rows.append({"date": f"2026-12-{i + 1:02d}", "symbol": symbol,
                         "close": round(price, 6), "name": symbol[:6]})
            price *= 1.0 + ret
        return rows


def _pool() -> list[str]:
    return [f"{i:06d}.SZ" for i in range(1, 11)]   # 10 只，第 10 只不命中


def _run(monkeypatch, stub, **kw):
    monkeypatch.setattr(runner, "TspClient", lambda *a, **k: stub)
    # 桩宇宙只有 10 只，显式声明小样本阈值，让守卫在测试里真正生效
    guard = replace(kw.pop("guard", GuardConfig()), min_universe=10)
    return runner.run(pool=_pool(), limits=Limits(max_positions=20), guard=guard, **kw)


def test_high_hit_zero_discrimination_is_excluded(monkeypatch):
    """高命中（90%）且命中/非命中收益相同 → 区分度≈0 → 必须剔除。"""
    res = _run(monkeypatch, _Stub(hit_ret=0.01, miss_ret=0.01),
               guard=GuardConfig(min_discrimination=0.002))
    g = res.guard_report
    row = next(r for r in g["signals"] if r["signal_id"] == "hit_high")
    assert row["hit_rate"] >= 0.9
    assert row["excluded"] is True
    assert g["excluded_count"] == 1
    assert g["excluded"][0]["hit_rate"] == row["hit_rate"]
    # 被剔除的信号不得产生任何指令
    assert all("hit_high" not in i.signal_source for i in res.payload.instructions)


def test_high_hit_but_discriminating_is_kept(monkeypatch):
    """同样是 90% 命中，但命中组收益显著高于非命中组 → 双条件不成立 → 保留。"""
    res = _run(monkeypatch, _Stub(hit_ret=0.01, miss_ret=-0.05),
               guard=GuardConfig(min_discrimination=0.002))
    g = res.guard_report
    row = next(r for r in g["signals"] if r["signal_id"] == "hit_high")
    assert row["hit_rate"] >= 0.9
    assert row["discrimination"] is not None and abs(row["discrimination"]) > 0.002
    assert row["excluded"] is False
    assert g["excluded_count"] == 0
    assert any("hit_high" in i.signal_source for i in res.payload.instructions)


def test_threshold_is_configurable(monkeypatch):
    """阈值调低后，原本 90% 命中的信号不再触发守卫。"""
    res = _run(monkeypatch, _Stub(hit_ret=0.01, miss_ret=0.01),
               guard=GuardConfig(hit_threshold=0.95))
    row = next(r for r in res.guard_report["signals"] if r["signal_id"] == "hit_high")
    assert row["excluded"] is False           # 0.90 < 0.95，条件一不成立
    assert res.guard_report["thresholds"]["hit_threshold"] == 0.95


def test_unclassified_signal_is_reported(monkeypatch):
    """未命中词表且不在已知无方向名单 → 必须进 unclassified，且不生成指令。"""
    res = _run(monkeypatch, _Stub(hit_ret=0.01, miss_ret=0.01))
    u = res.unclassified
    ids = [x["signal_id"] for x in u["unclassified"]]
    assert "brand_new_signal" in ids
    assert u["count"] == len(ids) >= 1
    assert u["wordlist_version"]
    assert all(x["signal_id"] != "brand_new_signal" for x in u["known_undirected"])
    assert all("brand_new_signal" not in i.signal_source for i in res.payload.instructions)


def test_guard_report_has_hit_rate_distribution(monkeypatch):
    """A1 要求：每次剔除的命中率分布必须落进报告。"""
    res = _run(monkeypatch, _Stub(hit_ret=0.01, miss_ret=0.01))
    dist = res.guard_report["hit_rate_distribution"]
    for key in ("population", "min", "p25", "median", "p75", "max",
                "excluded_mean", "excluded_min", "excluded_max"):
        assert key in dist, key
    assert dist["excluded_mean"] is not None      # 本次确有剔除
    assert res.guard_report["excluded"][0]["hit_rate"] >= 0.9


class _SmallStub:
    """只有 1 只标的：任何信号命中率非 0 即 100%，命中率在此毫无统计意义。"""

    def health(self) -> bool:
        return True

    def signals(self):
        return [{
            "id": "ma10_breakdown", "name": "跌破MA10", "kind": "both", "timeframe": "daily",
            "column": "signal_ma10_breakdown", "enabled": True,
            "conditions": [{"left": "close", "op": "<", "right": 999,
                            "leftDays": 0, "rightDays": 0}],
        }]

    def daily(self, symbol: str, days: int = 60, as_of: str | None = None):
        return [{"date": f"2026-12-{i:02d}", "symbol": symbol, "close": 10.0,
                 "name": symbol[:6]} for i in range(1, 13)]


def test_small_universe_does_not_trigger_guard(monkeypatch):
    """回归：单标的宇宙里定向信号命中率 100%，守卫必须不生效，卖出照常产出。

    缺陷背景：A1 首版守卫只看命中率，扫描 1 只股票时任何触发过的信号都是 100%，
    合法的「跌破MA10」被当成恒真占位而剔除，卖出指令消失。
    """
    monkeypatch.setattr(runner, "TspClient", lambda *a, **k: _SmallStub())
    res = runner.run(pool=["600519.SH"], positions={"600519.SH": 0.25},
                     limits=Limits(max_positions=5))
    g = res.guard_report
    assert g["guard_active"] is False
    assert "min_universe" in g["guard_skipped_reason"]
    assert g["excluded_count"] == 0
    sells = [i for i in res.payload.instructions if i.action == "sell"]
    assert len(sells) == 1, f"小样本宇宙不得误杀定向信号，实际 {len(sells)} 条卖出"
    assert sells[0].qty_ratio == 0.25