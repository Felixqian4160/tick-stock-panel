# ruff: noqa: N802
"""R50 实时监控门控的回归测试。

锁定不变量：
  M1 不调 LLM：源码不得 import 任何模型客户端
  M2 只读：源码只允许 GET，不得出现 POST/PUT/DELETE 请求
  M3 阈值预注册：TH 字典存在且键集固定，改动须走变更单
  M4 自检可跑：--self-test 返回 0
  M5 门控语义：无事件时 run() 不产生 stdout（静默退出）
  M6 时间不可逆：数据日期晚于真实今天必须判 crit
  M7 事件队列 append-only：jsonl 每行合法 JSON 且含 checked_at
  M8 不产出参数建议：事件里不得含 strategy/param/tune 类调参字段
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r50_monitor_gate.py"
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))
import r50_monitor_gate as gate  # noqa: E402


def _src() -> str:
    if not SCRIPT.is_file():
        pytest.skip("脚本不存在")
    return SCRIPT.read_text(encoding="utf-8")


# ── M1 不调 LLM ─────────────────────────────────────────────────
def test_M1_no_llm_client():
    """只看 import 语句——注释/文档串里出现「不调 LLM」字样不算违规。"""
    import_lines = [
        ln for ln in _src().splitlines()
        if re.match(r"\s*(import|from)\s+\S", ln)
    ]
    joined = " ".join(import_lines).lower()
    banned = ["openai", "anthropic", "llm", "completion", "deepseek",
              "minimax", "tokenhub", "aicodee", "transformers", "langchain"]
    hits = [b for b in banned if b in joined]
    assert not hits, f"门控脚本不得 import 任何 LLM 客户端，命中: {hits}"
    # 也不得用 urllib 之外的方式发起模型调用
    assert "requests.post" not in _src(), "门控只读，不得发 POST"


# ── M2 只读 ─────────────────────────────────────────────────────
def test_M2_read_only_requests():
    src = _src()
    for bad in ('method="POST"', "method='POST'", 'method="PUT"', "method='PUT'",
                'method="DELETE"', "method='DELETE'"):
        assert bad not in src, f"门控只读，发现写请求: {bad}"


# ── M3 阈值预注册 ───────────────────────────────────────────────
def test_M3_thresholds_preregistered():
    assert set(gate.TH) == {
        "nav_drawdown_warn", "nav_drawdown_crit", "single_position_warn",
        "stale_days_warn", "cash_idle_days_warn",
    }, f"阈值键集变动需走变更单: {sorted(gate.TH)}"
    assert gate.TH["nav_drawdown_warn"] < gate.TH["nav_drawdown_crit"], "警戒阈值必须小于严重阈值"


# ── M4 自检可跑 ─────────────────────────────────────────────────
def test_M4_self_test_passes():
    p = subprocess.run([sys.executable, str(SCRIPT), "--self-test"],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, f"自检失败: {p.stdout} {p.stderr}"


# ── M5 无事件静默 ───────────────────────────────────────────────
def test_M5_silent_when_no_events(monkeypatch, capsys):
    """把 api() 打桩成「一切正常」，run() 必须零输出。"""
    def fake_api(path, timeout=15.0):
        if path == "/health":
            return {"status": "ok", "version": "0.5.3"}
        if path == "/api/paper/accounts":
            return {"accounts": []}
        if path == "/api/screener/trading-dates":
            return {"available_dates": [str(date.today())]}
        return None

    monkeypatch.setattr(gate, "api", fake_api)
    rc = gate.run(verbose=False)
    out = capsys.readouterr()
    assert rc == 0
    assert out.out.strip() == "", f"无事件时必须静默，实际输出: {out.out[:200]!r}"


# ── M6 时间不可逆 ───────────────────────────────────────────────
def test_M6_future_data_is_crit(monkeypatch):
    today = date.today()
    future = str(today + timedelta(days=3))

    def fake_api(path, timeout=15.0):
        if path == "/health":
            return {"status": "ok", "version": "0.5.3"}
        if path == "/api/paper/accounts":
            return {"accounts": [{"id": "t_future"}]}
        if path.startswith("/api/paper/overview"):
            return {"total": 1e6, "cash": 1e6, "holdings": []}
        if path.startswith("/api/paper/nav"):
            return {"nav": [{"date": "2020-01-02", "nav": 1e6, "mv": 0},
                            {"date": future, "nav": 1e6, "mv": 0}]}
        if path == "/api/screener/trading-dates":
            return {"available_dates": [str(today)]}
        return None

    monkeypatch.setattr(gate, "api", fake_api)
    events: list[dict] = []
    diag: dict = {}
    gate.check_account("t_future", today, events, diag)
    kinds = [(e["kind"], e["severity"]) for e in events]
    assert ("future_dated_data", "crit") in kinds, f"未来日期必须判 crit，实得 {kinds}"


# ── M7 事件队列格式 ─────────────────────────────────────────────
def test_M7_event_log_is_valid_jsonl():
    p = OUT / "r50_events.jsonl"
    if not p.is_file():
        pytest.skip("尚无事件")
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        assert "checked_at" in rec, "每条事件必须带 checked_at"
        assert "kind" in rec and "severity" in rec


# ── M8 不产出调参建议 ───────────────────────────────────────────
def test_M8_no_param_tuning_fields():
    """监控反馈只用于执行链路/数据质量诊断，不得出现调参字段。"""
    p = OUT / "r50_monitor_latest.json"
    if not p.is_file():
        pytest.skip("尚未运行门控")
    d = json.loads(p.read_text(encoding="utf-8"))
    for e in d.get("events") or []:
        for bad in ("suggested_param", "tune", "new_parameter", "reoptimize",
                    "recommended_weight", "strategy_param"):
            assert bad not in e, f"监控事件不得含调参字段 {bad}: {e}"


# ── M9 阈值判定边界（纯逻辑，不联网）───────────────────────────
def test_M9_drawdown_boundary():
    """回撤判定边界：警戒 -10%、严重 -15%。"""
    def classify(dd: float):
        if dd <= -gate.TH["nav_drawdown_crit"]:
            return "crit"
        if dd <= -gate.TH["nav_drawdown_warn"]:
            return "warn"
        return None

    assert classify(-0.099) is None
    assert classify(-0.10) == "warn"
    assert classify(-0.149) == "warn"
    assert classify(-0.15) == "crit"
    assert classify(-0.30) == "crit"


# ── M10 账户 API 失败不得静默（B8 同类盲区）─────────────────────
def test_M10_accounts_api_failure_is_not_silent(monkeypatch, tmp_path):
    """api() 返回 None 时不得折叠成「0 个账户」静默退出——必须出事件。

    背景：曾出现 n_accounts=0 静默（api 瞬时失败被 `or []` 吞掉），与 B8
    「未验证当通过」同形状。修法：出 accounts_api_unavailable 事件 + diag 标记。
    """
    def fake_api(path, timeout=15.0):
        if path == "/health":
            return {"status": "ok", "version": "0.5.3"}
        if path == "/api/paper/accounts":
            return None                      # 失败
        if path == "/api/screener/trading-dates":
            return {"available_dates": [str(date.today())]}
        return None

    monkeypatch.setattr(gate, "api", fake_api)
    monkeypatch.setattr(gate, "OUT", tmp_path)
    rc = gate.run(verbose=False)
    assert rc == 0
    d = json.loads((tmp_path / "r50_monitor_latest.json").read_text(encoding="utf-8"))
    kinds = [e["kind"] for e in d["events"]]
    assert "accounts_api_unavailable" in kinds, f"账户 API 失败必须出事件，实得 {kinds}"
    assert d["diagnostics"].get("accounts_api_ok") is False
    # 反向：正常返回空账户列表时不得报该事件（不能把合法空当失败）
    def fake_api_ok(path, timeout=15.0):
        if path == "/health":
            return {"status": "ok", "version": "0.5.3"}
        if path == "/api/paper/accounts":
            return {"accounts": []}
        if path == "/api/screener/trading-dates":
            return {"available_dates": [str(date.today())]}
        return None

    monkeypatch.setattr(gate, "api", fake_api_ok)
    gate.run(verbose=False)
    d2 = json.loads((tmp_path / "r50_monitor_latest.json").read_text(encoding="utf-8"))
    kinds2 = [e["kind"] for e in d2["events"]]
    assert "accounts_api_unavailable" not in kinds2, f"合法空账户列表不得误报，实得 {kinds2}"
    assert d2["diagnostics"].get("accounts_api_ok") is True


# ── M11 日K自检待修项必须被门控发现（2026-12-25 事故盲区）────────────
def test_M11_daily_integrity_pending_emits_event(monkeypatch):
    """pending_issues 非空 → crit 事件；空 → 不出事件；run() 必须调用该检查。

    背景：2026-12-25 起日K缺 1 天，TSP 读接口全被 daily_integrity 挡住，
    而当时的门控只看「行情落后天数」，抓不到。本测试锁死这条检查存在且生效。
    """
    src = (HERE / "scripts" / "r50_monitor_gate.py").read_text(encoding="utf-8")
    assert "check_daily_integrity(events, diag)" in src, "run() 未调用日K自检检查"
    assert "/api/data/integrity" in src, "未读取 TSP 自检状态"

    # 正例：有 pending → crit
    monkeypatch.setattr(gate, "api", lambda path, timeout=15.0: {
        "pending_issues": [{"asset_type": "index", "day": "2026-12-25"},
                           {"asset_type": "stock", "day": "2026-12-25"}],
        "blocking_assets": ["index", "stock"],
    } if path == "/api/data/integrity" else None)
    ev: list[dict] = []
    diag: dict = {}
    gate.check_daily_integrity(ev, diag)
    assert len(ev) == 1 and ev[0]["kind"] == "daily_integrity_blocked", ev
    assert ev[0]["severity"] == "crit"
    assert diag["daily_integrity"]["pending"] == 2

    # 反例：空 pending → 不得误报
    monkeypatch.setattr(gate, "api", lambda path, timeout=15.0: {
        "pending_issues": [], "blocking_assets": []})
    ev2: list[dict] = []
    gate.check_daily_integrity(ev2, {})
    assert ev2 == [], f"空 pending 不得报事件，实得 {ev2}"
