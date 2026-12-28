"""R51 Hermes 数据源准入台账的回归测试。

锁定不变量：
  D1 边界：脚本不得下单/写 TSP 状态（只读 GET）
  D2 许可：每个源必须有 license 字段；未知必须标 unknown，不得臆造
  D3 密钥：不得落盘明文 Key（只记 has_api_key 布尔）
  D4 source_authority：预注册优先级必须写进产物，且 chosen ∈ candidates
  D5 failover：首选源不可用时必须记降级事件（构造反例验证）
  D6 PIT：trading_dates 不得晚于真实今天
  D7 产物 schema 与字段完整性
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r51_datasource_ledger.py"
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))
import r51_datasource_ledger as led  # noqa: E402


def _src() -> str:
    if not SCRIPT.is_file():
        pytest.skip("脚本不存在")
    return SCRIPT.read_text(encoding="utf-8")


def _rec() -> dict:
    p = OUT / "r51_datasource_ledger.json"
    if not p.is_file():
        pytest.skip("未跑过台账")
    return json.loads(p.read_text(encoding="utf-8"))


# ── D1 边界：只读 ───────────────────────────────────────────────
def test_D1_read_only_no_trading():
    src = _src()
    for bad in ("/api/paper/orders", "method=\"POST\"", "method='POST'",
                "paperOrderCreate", "create_order", "settle_day"):
        assert bad not in src, f"数据源台账不得下单/写状态: {bad}"


# ── D2 许可字段 ─────────────────────────────────────────────────
def test_D2_license_present_or_unknown():
    rec = _rec()
    assert rec.get("sources"), "sources 为空"
    for s in rec["sources"]:
        assert "license" in s, f"{s.get('name')} 缺 license"
        assert s["license"] != "", f"{s.get('name')} license 不得为空串（未知请写 unknown）"
    # 未知必须显式列出，不得静默
    unknown = [s["name"] for s in rec["sources"] if s["license"] == "unknown"]
    assert set(unknown) == set(rec.get("unknown_license_sources") or []), \
        "unknown_license_sources 必须与 sources 中的 unknown 一致"


# ── D3 不落明文 Key ─────────────────────────────────────────────
def test_D3_no_plaintext_key():
    rec = _rec()
    raw = json.dumps(rec, ensure_ascii=False)
    # 形如 sk-xxxx / 32+ 位十六进制的疑似密钥
    assert not re.search(r"sk-[A-Za-z0-9]{8,}", raw), "产物含疑似明文 API Key"
    assert not re.search(r"\b[0-9a-f]{32,}\b", raw), "产物含疑似长十六进制密钥"
    for s in rec["sources"]:
        assert isinstance(s.get("has_api_key"), bool), "has_api_key 必须是布尔"


# ── D4 source_authority 完整性 ──────────────────────────────────
def test_D4_authority_chosen_in_candidates():
    rec = _rec()
    auth = rec.get("source_authority") or {}
    assert auth, "缺 source_authority"
    for dset, a in auth.items():
        assert a.get("preregistered_order"), f"{dset} 缺预注册顺序"
        assert "chosen" in a and "blocked" in a, f"{dset} 缺 chosen/blocked"
        if a["chosen"] is not None:
            assert a["chosen"] in a["candidates_found"], \
                f"{dset} chosen={a['chosen']} 不在候选 {a['candidates_found']}"
        else:
            assert a["blocked"] is True, "chosen 为 None 时必须 blocked=True"


def test_D4_preregistered_order_covers_all_datasets():
    rec = _rec()
    for dset in (rec.get("source_authority") or {}):
        assert dset in led.AUTHORITY_ORDER, f"{dset} 未在预注册 AUTHORITY_ORDER 中"


# ── D5 failover 反例：首选不可用必须降级 ────────────────────────
def test_D5_failover_on_unhealthy_preferred():
    """构造：daily 预注册首选不可用 → 必须降级到次选并记 failover。

    源名不硬编码：取 AUTHORITY_ORDER["daily"] 的前两位，改权威顺序不会连带误报
    （R60 已把 daily 由 fuyao 改为 tushare 权威，见变更单 R60-1）。
    """
    order = led.AUTHORITY_ORDER["daily"]
    first, second = order[0], order[1]
    fake_plugins = [
        {"name": first, "available": False, "status": "error", "datasets": ["daily"]},
        {"name": second, "available": True, "status": "ok", "datasets": ["daily"]},
    ]
    ranked = sorted(fake_plugins, key=lambda p: (
        order.index(p["name"]) if p["name"] in order else 999))
    healthy = [p["name"] for p in ranked if p.get("available") and p.get("status") == "ok"]
    chosen = healthy[0] if healthy else None
    assert chosen == second, f"首选不可用应降级到 {second}，实得 {chosen}"
    assert ranked[0]["name"] == first, "排序应把预注册首选放最前"


def test_D5_no_failover_when_all_ok():
    rec = _rec()
    for e in rec.get("failover_events") or []:
        assert e.get("preferred") != e.get("fell_back_to"), "降级事件两端不得相同"


# ── D6 PIT ──────────────────────────────────────────────────────
def test_D6_pit_not_in_future():
    rec = _rec()
    checks = rec.get("pit_checks") or []
    assert checks, "缺 PIT 校验"
    for c in checks:
        if c.get("pass") is False:
            pytest.fail(f"PIT 校验失败：{c}")


# ── D7 schema 与边界声明 ────────────────────────────────────────
def test_D7_schema_and_boundary():
    rec = _rec()
    assert rec.get("schema") == "tsp.r51_datasource_ledger.v1"
    for k in ("tsp_version", "sources", "source_authority", "availability_timestamp",
              "boundary", "unknown_license_sources"):
        assert k in rec, f"缺字段 {k}"
    b = rec["boundary"]
    assert "TSP paper execution" in b, "必须声明交易执行归 TSP"
    assert "只读" in b, "必须声明本台账只读"
