"""R50 门控：pipeline_failed 检查（2026-12-28 新增，补齐当日缺口盲区）。"""
from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def _load_gate():
    spec = importlib.util.spec_from_file_location("r50_gate", HERE / "scripts" / "r50_monitor_gate.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["r50_gate"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_failed_job_today_emits_crit_event(monkeypatch):
    m = _load_gate()
    jobs = [{"id": "x1", "status": "failed", "stage": "sync_instruments",
             "finished_at": "2026-12-28T07:36:01Z", "error": "北交所拉取失败"}]
    monkeypatch.setattr(m, "api", lambda p, timeout=15.0: {"jobs": jobs})
    ev, diag = [], {}
    m.check_pipeline_jobs(date(2026, 12, 28), ev, diag)
    assert ev and ev[0]["kind"] == "pipeline_failed" and ev[0]["severity"] == "crit"
    assert diag["pipeline_jobs"]["ok"] is False


def test_succeeded_job_no_event(monkeypatch):
    m = _load_gate()
    jobs = [{"id": "x2", "status": "succeeded", "stage": "done",
             "finished_at": "2026-12-28T08:31:26Z"}]
    monkeypatch.setattr(m, "api", lambda p, timeout=15.0: {"jobs": jobs})
    ev, diag = [], {}
    m.check_pipeline_jobs(date(2026, 12, 28), ev, diag)
    assert ev == []
    assert diag["pipeline_jobs"]["ok"] is True


def test_yesterday_failed_not_counted_today(monkeypatch):
    """昨天 failed 不得算今天（UTC finished_at vs CST today 的时区比较）。"""
    m = _load_gate()
    jobs = [{"id": "x3", "status": "failed", "stage": "sync_instruments",
             "finished_at": "2026-12-27T07:36:01Z", "error": "e"}]
    monkeypatch.setattr(m, "api", lambda p, timeout=15.0: {"jobs": jobs})
    ev, diag = [], {}
    m.check_pipeline_jobs(date(2026, 12, 28), ev, diag)
    assert ev == []
    assert diag["pipeline_jobs"]["n_today"] == 0


def test_cst_day_boundary_utc_16_prev_day(monkeypatch):
    """CST 今天 00:00 = 前一日 16:00Z；16:00Z 之前的 finished_at 属于前一天。"""
    m = _load_gate()
    jobs = [{"id": "x4", "status": "failed", "stage": "sync_instruments",
             "finished_at": "2026-12-27T16:00:00Z", "error": "e"},
            {"id": "x5", "status": "succeeded", "stage": "done",
             "finished_at": "2026-12-28T01:00:00Z"}]
    monkeypatch.setattr(m, "api", lambda p, timeout=15.0: {"jobs": jobs})
    ev, diag = [], {}
    m.check_pipeline_jobs(date(2026, 12, 28), ev, diag)
    # 两条都 >= 12-27T16:00Z → 都算今天；最近一条是 x5 succeeded
    assert diag["pipeline_jobs"]["n_today"] == 2
    assert diag["pipeline_jobs"]["last_id"] == "x5"
    assert ev == []
