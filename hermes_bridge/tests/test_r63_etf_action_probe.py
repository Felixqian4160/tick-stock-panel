"""R63 ETF 除权实测：锁「总成本守恒」口径与 fail-closed 对照。

反例记录（2026-12-28 自踩）：
  我最初把 ETF 折算后的 avg_cost 期望写成 `cost/factor`（7.838/0.948126035 = 8.26683），
  实测引擎给的是 **8.25922** = 1000×7.838/949 —— 引擎口径是**总成本守恒**
  （qty_after × cost_after = qty_before × cost_before），折算后份额变少、每股成本上升。
  错的期望值 → 探针报 pass=False，但引擎行为是对的。本测试锁住正确口径。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r63_etf_action_probe.json"


def _rec():
    assert OUT.is_file(), "缺 out/r63_etf_action_probe.json（跑 scripts/r63_etf_action_probe.py --run）"
    return json.loads(OUT.read_text(encoding="utf-8"))


def test_probe_all_pass():
    d = _rec()
    assert d["n_total"] >= 2 and d["n_pass"] == d["n_total"], d.get("results")


def test_actions_written_are_real_notice_params():
    """公告参数必须来自引擎 _NOTICES / _CASH_NOTICES（真实公告），不是编造的。"""
    a = _rec()["actions_written"]
    sp = a["split"]
    assert sp["symbol"] == "159934.SZ"
    assert sp["ex_date"] == "2025-09-22"
    assert sp["fraction_policy"] == "ceil"
    assert sp["notice"].startswith("https://static.cninfo.com.cn/")
    assert abs(float(sp["quantity_ratio"]) - 0.948126035) < 1e-9
    c = a["cash"]
    assert c["symbol"] == "159901.SZ"
    assert c["ex_date"] == "2025-11-17"
    assert abs(float(c["dividend"]) - 0.085) < 1e-9
    assert c["payment_date"] == "2025-11-19"
    assert c["notice"].startswith("https://static.cninfo.com.cn/")


def test_cash_dividend_payment_credits_cash():
    """R63c：现金分红 — 除息登记 → 发放日现金 +qty×dividend，且有 dividend_payment 台账。"""
    r = next(x for x in _rec()["results"] if x["id"] == "R63c")
    assert r["pass"] is True
    o = r["observed"]
    assert abs(o["cash_delta"] - 85.0) < 0.01, f"期望 1000×0.085=85，实得 {o['cash_delta']}"
    assert o["corp_action"] and o["corp_action"][0]["date"] == "2025-11-17"
    assert o["dividend_payment"] and o["dividend_payment"][0]["payment_date"] == "2025-11-19"


def test_corp_action_total_cost_conserved():
    """总成本守恒：qty_after×cost_after == qty_before×cost_before（不是 cost/factor）。"""
    r = next(x for x in _rec()["results"] if x["id"] == "R63a")
    o = r["observed"]
    q0, c0 = o["before"]["qty"], o["before"]["avg_cost"]
    q1, c1 = o["after"]["qty"], o["after"]["avg_cost"]
    assert q1 == 949, f"ceil(1000×0.948126035) 应为 949，实得 {q1}"
    assert abs(q1 * c1 - q0 * c0) < 1e-2, "总成本不守恒"
    # 反例：错的期望 cost/factor = 8.26683 必须 != 实测
    assert abs(c1 - c0 / 0.948126035) > 1e-3


def test_without_actions_fail_closed():
    """对照：无 etf_actions → 必须 ValueError 含 etf_actions（不静默猜）。"""
    r = next(x for x in _rec()["results"] if x["id"] == "R63b")
    assert r["pass"] is True
    assert "etf_actions" in (r["observed"].get("value_error") or "")
