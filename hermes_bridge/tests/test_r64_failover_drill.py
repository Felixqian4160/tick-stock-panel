"""R64 真实 failover 故障演练（隔离实例）：锁「首选源真的不可用 → 台账记 failover」。

口径（必须如实写进报告）：
  - 隔离实例 = 第二个后端进程（端口 3019、独立 DATA_DIR、无生产凭据文件、
    tushare 凭证置空）。**没有动生产凭据、没有读密钥**。
  - 该实例里 fuyao 也没有凭据（只在生产凭据文件里）→ daily failover 落到内置
    tickflow。所以 default 场景演练的是「首选不可用 → 降到下一个可用源」这一跳。
  - R71 加了第二场景 `--scenario fuyao`：隔离实例注入 dummy FUYAO_API_KEY（非生产凭据）
    → 演练「tushare → fuyao」这一跳的通路；**fuyao 真实取数仍未验证**（无生产凭据）。
  - TSP 运行时对 stock daily 不做自动换源（源不可用 → DailySourceUnavailableError
    fail-loud）；台账的 failover_events 是「按权威顺序在健康源里挑」的记录。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out" / "r64_failover_drill.json"


def _rec():
    assert OUT.is_file(), "缺 out/r64_failover_drill.json（跑 scripts/r64_failover_drill.py --run）"
    return json.loads(OUT.read_text(encoding="utf-8"))


def test_drill_passed():
    d = _rec()
    assert d["pass"] is True


def test_preferred_source_really_unavailable():
    """tushare 插件必须真的 available=False（不是注入的假状态）。"""
    d = _rec()
    assert d["tushare"]["available"] is False
    assert "缺少凭据" in (d["tushare"]["status"] or "")


def test_failover_event_recorded_with_reason():
    d = _rec()
    fo = [e for e in d["failover_events"] if e.get("dataset") == "daily"]
    assert fo and fo[0]["preferred"] == "tushare"
    assert fo[0]["fell_back_to"] in ("fuyao", "tickflow")
    assert "available=False" in (fo[0].get("reason") or "")
    auth = (d.get("source_authority") or {}).get("daily") or {}
    assert auth.get("chosen") == fo[0]["fell_back_to"]


def test_limitation_disclosed():
    """未演练的那一跳必须显式披露，不得写成已演练。"""
    d = _rec()
    lim = d.get("limitation") or ""
    assert "未演练" in lim


# ---- R71：第二场景 `--scenario fuyao`（隔离实例注入 dummy FUYAO_API_KEY）----
# 目的：演练「tushare 不可用 → 降到 fuyao」这一跳（availability() 只看 key 非空）。
# 边界：dummy key 只在隔离实例环境变量里，不是生产凭据；未验证 fuyao 真实取数。
FUYAO_OUT = HERE / "out" / "r64_failover_drill_fuyao.json"


def _rec_fuyao():
    assert FUYAO_OUT.is_file(), (
        "缺 out/r64_failover_drill_fuyao.json（跑 scripts/r64_failover_drill.py --run --scenario fuyao）"
    )
    return json.loads(FUYAO_OUT.read_text(encoding="utf-8"))


def test_fuyao_scenario_passed():
    d = _rec_fuyao()
    assert d["pass"] is True
    assert d["scenario"] == "fuyao"
    assert d["tushare"]["available"] is False
    assert d["fuyao"]["available"] is True


def test_fuyao_scenario_records_tushare_to_fuyao_hop():
    d = _rec_fuyao()
    fo = [e for e in d["failover_events"] if e.get("dataset") == "daily"]
    assert fo and fo[0]["preferred"] == "tushare"
    assert fo[0]["fell_back_to"] == "fuyao"
    auth = (d.get("source_authority") or {}).get("daily") or {}
    assert auth.get("chosen") == "fuyao"


def test_fuyao_scenario_limitation_disclosed():
    d = _rec_fuyao()
    lim = d.get("limitation") or ""
    assert "未验证" in lim  # dummy key 只验证通路，未验证真实取数
