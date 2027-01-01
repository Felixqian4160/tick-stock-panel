"""R51 数据源台账：failover 规则（预注册 source_authority）——注入首选源不可用验证降级。

判据 ㉙ 的 gap「failover 真实故障未验证」：本测试用**注入的源状态**（不碰生产、不关源）
验证「首选源 status!=ok 时，权威顺序会落到次选源并记 failover 事件」。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "r51_ledger", HERE / "scripts" / "r51_datasource_ledger.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["r51_ledger"] = m
    spec.loader.exec_module(m)
    return m


def _patch(monkeypatch, m, *, plugins, builtin=None, status=None, health=None, prefs=None):
    def fake_api(path, timeout=20.0):
        if path == "/health":
            return health or {"status": "ok"}
        if path == "/api/settings/data-sources":
            return {"plugins": plugins, "builtin": builtin or []}
        if path == "/api/data/status":
            return status or {}
        if path == "/api/settings/preferences":
            return prefs or {}
        if path == "/api/screener/trading-dates":
            return {"available_dates": []}
        return None
    monkeypatch.setattr(m, "api", fake_api)


def test_failover_when_preferred_source_down(monkeypatch):
    """daily 预注册首选不可用 → 降级到次选并记 failover 事件（源名取自权威顺序）。"""
    m = _load()
    order = m.AUTHORITY_ORDER["daily"]
    first, second = order[0], order[1]
    plugins = [
        {"name": first, "origin": "builtin", "available": False, "status": "failed",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
        {"name": second, "origin": "builtin", "available": True, "status": "ok",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
        {"name": "tickflow", "origin": "builtin-core", "available": True, "status": "ok",
         "datasets": ["daily", "realtime"], "api_key_masked": None},
    ]
    _patch(monkeypatch, m, plugins=plugins)
    rec = m.build()
    a = rec["source_authority"]["daily"]
    assert a["chosen"] == second, a
    assert a["candidates_found"][0] == first
    ev = [e for e in rec["failover_events"] if e["dataset"] == "daily"]
    assert ev and ev[0]["preferred"] == first and ev[0]["fell_back_to"] == second


def test_no_failover_event_when_all_ok(monkeypatch):
    m = _load()
    plugins = [
        {"name": "fuyao", "origin": "builtin", "available": True, "status": "ok",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
        {"name": "tushare", "origin": "builtin", "available": True, "status": "ok",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
    ]
    _patch(monkeypatch, m, plugins=plugins)
    rec = m.build()
    assert rec["source_authority"]["daily"]["chosen"] == m.AUTHORITY_ORDER["daily"][0]
    assert [e for e in rec["failover_events"] if e["dataset"] == "daily"] == []


def test_blocked_when_all_sources_down(monkeypatch):
    """全部候选都不可用 → blocked=True（不猜、不静默用不可用源）。"""
    m = _load()
    plugins = [
        {"name": "fuyao", "origin": "builtin", "available": False, "status": "failed",
         "datasets": ["daily"], "api_key_masked": "x"},
        {"name": "tushare", "origin": "builtin", "available": False, "status": "failed",
         "datasets": ["daily"], "api_key_masked": "x"},
    ]
    _patch(monkeypatch, m, plugins=plugins)
    rec = m.build()
    a = rec["source_authority"]["daily"]
    assert a["chosen"] is None and a["blocked"] is True


def test_effective_provider_recorded_and_drift_flagged(monkeypatch):
    """台账必须记录生产实际生效的 provider，并在与预注册顺序不一致时标出。"""
    m = _load()
    plugins = [
        {"name": "fuyao", "origin": "builtin", "available": True, "status": "ok",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
        {"name": "tushare", "origin": "builtin", "available": True, "status": "ok",
         "datasets": ["daily", "adj_factor", "realtime"], "api_key_masked": "x"},
    ]
    prefs = {"daily_data_provider": "fuyao", "adj_factor_provider": "fuyao",
             "realtime_data_provider": "tickflow", "financial_data_provider": "tushare"}
    _patch(monkeypatch, m, plugins=plugins, prefs=prefs)
    rec = m.build()
    a = rec["source_authority"]["daily"]
    assert a["chosen"] == m.AUTHORITY_ORDER["daily"][0]  # 预注册顺序
    assert a["effective_provider"] == "fuyao"            # 生产实际（与预注册不同）
    assert a["preregistered_matches_effective"] is False
    assert rec["source_authority"]["adj_factor"]["preregistered_matches_effective"] is True
