"""R21 日更脚本的健壮性回归测试。

锁死 2026-12-22 22:38 实测踩到的坑：tsp.service 被 OOM killer 杀掉后
systemd 自动拉起，重启瞬间连接 reset，旧版 `_http` 只捕获 HTTPError →
整轮日更直接崩。这里用 monkeypatch 模拟各种 backend 故障，断言脚本可恢复。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
for p in (HERE, HERE / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

r21 = pytest.importorskip("r21_daily_refresh")


# ── _http：连接层错误必须变成可重试的 _http_error ────────────────────────

def test_http_wraps_connection_reset(monkeypatch):
    """ConnectionResetError（backend 重启瞬间）不能抛出去，要转成 _http_error=conn。"""
    import urllib.request

    def _boom(*a, **kw):
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    r = r21._http("GET", "/api/pipeline/jobs/x")
    assert r.get("_http_error") == "conn"
    assert "ConnectionResetError" in r.get("_body", "")


def test_http_wraps_url_error(monkeypatch):
    """URLError（backend 还没起来）同样要可重试。"""
    import urllib.error
    import urllib.request

    def _boom(*a, **kw):
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    r = r21._http("GET", "/api/pipeline/jobs/x")
    assert r.get("_http_error") == "conn"


# ── wait_job：区分「重启后能查到终态」与「job 随进程被杀」 ────────────────

def _seq(monkeypatch, responses):
    """让 _http 依次返回 responses，用完后重复最后一个。"""
    state = {"i": 0}

    def _fake(method, path, body=None, timeout=60):
        i = min(state["i"], len(responses) - 1)
        state["i"] += 1
        return responses[i]

    monkeypatch.setattr(r21, "_http", _fake)


def test_wait_job_success(monkeypatch):
    _seq(monkeypatch, [
        {"status": "running", "progress": 10},
        {"status": "running", "progress": 65},
        {"status": "succeeded", "stage": "done", "progress": 100},
    ])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    fin = r21.wait_job("jid", timeout_s=60, poll=0)
    assert fin["status"] == "succeeded"


def test_wait_job_lost_when_conn_dies_while_running(monkeypatch):
    """观察过 running 后连接持续失败 → 判 lost（不空等到超时）。"""
    _seq(monkeypatch, [
        {"status": "running", "progress": 65},
        *[{"_http_error": "conn", "_body": "reset"} for _ in range(10)],
    ])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    fin = r21.wait_job("jid", timeout_s=999, poll=0)
    assert fin["status"] == "lost"
    assert "连接" in fin["reason"]


def test_wait_job_survives_transient_reset(monkeypatch):
    """短暂连接中断后 backend 拉起、job 记录仍在（jobstore 持久化）→ 仍能拿到终态。"""
    _seq(monkeypatch, [
        {"status": "running", "progress": 65},
        {"_http_error": "conn", "_body": "reset"},
        {"_http_error": "conn", "_body": "reset"},
        {"status": "running", "progress": 88},
        {"status": "succeeded", "progress": 100},
    ])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    fin = r21.wait_job("jid", timeout_s=999, poll=0)
    assert fin["status"] == "succeeded"


def test_wait_job_no_false_lost_on_healthy_stall(monkeypatch):
    """健康管道下 compute_enriched 进度可长期停在 65 —— 无连接错误时不许判僵死。"""
    _seq(monkeypatch, [
        {"status": "running", "progress": 65},
        *[{"status": "running", "progress": 65} for _ in range(30)],
        {"status": "succeeded", "progress": 100},
    ])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    fin = r21.wait_job("jid", timeout_s=999, poll=0)
    assert fin["status"] == "succeeded"


def test_wait_job_lost_on_stall_after_conn_error(monkeypatch):
    """出现过连接错误 + 进度停滞 → 判僵死（OOM 把 job 一起带走的形态）。"""
    _seq(monkeypatch, [
        {"status": "running", "progress": 65},
        {"_http_error": "conn", "_body": "reset"},
        *[{"status": "running", "progress": 65} for _ in range(12)],
    ])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    fin = r21.wait_job("jid", timeout_s=999, poll=0)
    assert fin["status"] == "lost"


def test_wait_pipeline_idle_returns_true_when_no_jobs(monkeypatch):
    monkeypatch.setattr(r21, "running_jobs", lambda: [])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    assert r21.wait_pipeline_idle(max_wait_s=5, poll=0) is True


def test_wait_pipeline_idle_times_out(monkeypatch):
    monkeypatch.setattr(r21, "running_jobs", lambda: [{"id": "abc", "status": "running"}])
    monkeypatch.setattr(r21.time, "sleep", lambda *_: None)
    assert r21.wait_pipeline_idle(max_wait_s=0, poll=0) is False


# ── _satisfied：OOM 后 job 报 failed 但落盘已完成时必须继续 ──────────────

def test_satisfied_true_when_layer_follows_kline():
    fresh = {"kline_latest": "2026-12-22", "enriched_latest": "2026-12-22"}
    assert r21._satisfied(fresh, "enriched_latest") is True


def test_satisfied_false_when_layer_behind():
    fresh = {"kline_latest": "2026-12-22", "enriched_latest": "2026-12-19"}
    assert r21._satisfied(fresh, "enriched_latest") is False


def test_satisfied_false_when_no_kline():
    assert r21._satisfied({"kline_latest": None, "enriched_latest": None},
                          "enriched_latest") is False


# ── 注册兼容补丁：漏装会让面板静默少 20 列 ──────────────────────────────

def test_compat_restores_ts_sma_and_window_methods():
    """v0.5.3 升级丢了本地扩展 → 20 个 custom 因子注册失败 → 面板 538→518 列。

    实测 2026-12-22：装 compat 前 factors_materialized=699/cols=518，
    装 compat 后 719/538。这里锁住「装了就恢复」这个契约。
    """
    from r16_v053_registry_compat import install

    info = install()
    from app.factors import dsl

    assert "ts_sma" in dsl.OPERATORS, "ts_sma 必须在因子层 OPERATORS 里"
    assert "ts_ema" in dsl.OPERATORS
    assert set(info["dsl_operators_added"]) == {"ts_ema", "ts_sma"}

    # E215 那 12 个因子依赖这些窗口方法能被时间方向校验放行
    for m in ("rolling_corr", "rolling_cov", "rolling_rank", "rolling_kurtosis"):
        assert m in info["window_methods_added"]


def test_dsl_accepts_ts_sma_after_compat():
    """GTJA 因子的公式全部以 ts_sma 开头，装 compat 后必须能通过校验。"""
    from r16_v053_registry_compat import install

    install()
    from app.factors import dsl

    cf = dsl.compile_formula("ts_sma(close - ts_delay(close, 5), 5, 1)")
    assert cf.ok, f"ts_sma 公式应通过校验: {cf.errors}"
