#!/usr/bin/env python
# ruff: noqa: N806
"""R51 — Hermes 数据源准入与 PIT 记录（验收包第 17 项）。

对应目标提示词「Hermes 数据源」段。**关键边界**：
  Hermes 只负责取数与工具调用；交易执行/持仓/成交/模拟账户仍归 TSP paper execution。
  本脚本**不下单、不写 TSP 任何状态**，只读 TSP 的数据源注册表与行情元数据，
  产出准入台账，供 source_authority 裁决与 failover 追溯。

记录内容（每数据源）：
  - 插件名 / origin / 版本（TSP 版本）/ 声明支持的数据集
  - available / status / 是否已配置 Key（脱敏，不落盘明文）
  - 数据集 → 最近可用日期（availability timestamp 的来源）
  - 许可与主页（来自宿主注册表，不臆造）
  - failover 链（按数据集列出候选源顺序）

source_authority 裁决规则（预注册，可审计）：
  1. 同数据集多源并存时，**优先级顺序即权威顺序**，写进产物；
  2. 若某源 status != ok 或 available=False → 该源被降级，记 failover 事件；
  3. 冲突未解释时标 `blocked`，不凭名字猜哪个对。

产物：`out/r51_datasource_ledger.json`

用法：
  ../backend/.venv/bin/python scripts/r51_datasource_ledger.py
  ../backend/.venv/bin/python scripts/r51_datasource_ledger.py --verbose
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
BASE = os.environ.get("HB_LEDGER_BASE", "http://127.0.0.1:3018").rstrip("/")
CST = timezone(timedelta(hours=8))
# 隔离实例演练时写独立产物，不覆盖生产台账
OUT_NAME = os.environ.get("HB_LEDGER_OUT", "r51_datasource_ledger.json")

# 预注册：同一数据集的权威优先级（前者优先）。改动须走变更单。
# 变更单 R60-1（2026-12-28）：daily 由 [fuyao, tushare, tickflow] 改为
#   [tushare, fuyao, tickflow]。依据 = 多源数值对拍（out/r60_source_parity.json）：
#   tushare 的 volume 是「股」精确值，fuyao/tickflow 是「手」且 floor/round
#   会丢 ≤1 手（实测 max_abs_diff 99 股）；价格四字段三源逐值相等。
#   且生产 /api/settings/preferences 的 daily_data_provider 本就是 tushare
#   （台账此前只按旧顺序写 chosen=fuyao，与生产不一致 = 记录漂移）。
AUTHORITY_ORDER: dict[str, list[str]] = {
    "daily": ["tushare", "fuyao", "tickflow"],
    "adj_factor": ["fuyao", "tushare", "tickflow"],
    "financial": ["tushare", "fuyao"],
    "realtime": ["fuyao", "tushare", "tickflow"],
    "minute": ["tickflow"],
}

# 已知许可（从各源公开条款抄录，仅记录不判断）——未知者标 unknown，不臆造
LICENSE: dict[str, str] = {
    "fuyao": "commercial-api (同花顺官方, 需 API Key, 按合同)",
    "tushare": "tushare-pro (需 token, 免费档限频 200 次/分钟)",
    "tickflow": "builtin (本机内置)",
}


def api(path: str, timeout: float = 20.0):
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=timeout) as r:
            return json.loads(r.read().decode() or "null")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def build() -> dict:
    now = datetime.now(CST)
    health = api("/health") or {}
    ds = api("/api/settings/data-sources") or {}
    status = api("/api/data/status") or {}

    plugins: list[dict] = []
    for p in ds.get("plugins") or []:
        plugins.append({
            "name": p.get("name"),
            "origin": p.get("origin"),
            "available": p.get("available"),
            "status": p.get("status"),
            "datasets": p.get("datasets") or [],
            "has_api_key": bool(p.get("api_key_masked")),   # 只记有无，不落明文
            "api_key_env": p.get("api_key_env"),
            "license": LICENSE.get(p.get("name"), "unknown"),
            "homepage": p.get("homepage"),
            "install_hint": (p.get("install_hint") or "")[:160],
        })
    for b in ds.get("builtin") or []:
        plugins.append({
            "name": b.get("name"), "origin": "builtin-core",
            "available": True, "status": "ok",
            "datasets": b.get("datasets") or [],
            "has_api_key": True, "api_key_env": None,
            "license": LICENSE.get(b.get("name"), "unknown"),
            "homepage": None, "install_hint": "",
        })

    # failover：某数据集有候选源但首选源不 ok → 记降级
    failover: list[dict] = []
    authority: dict[str, dict] = {}
    # 生产实际生效的 provider（来自 /api/settings/preferences）。台账此前只按预注册顺序算
    # 「chosen」，完全不看生产配置 → 记录漂移（R51 记 fuyao，生产 daily 实际是 tushare）。
    prefs = api("/api/settings/preferences") or {}
    PREF_KEY = {
        "daily": "daily_data_provider",
        "adj_factor": "adj_factor_provider",
        "minute": "minute_data_provider",
        "realtime": "realtime_data_provider",
        "financial": "financial_data_provider",
    }
    # 某些数据集在偏好里是「开关关闭」而不是「选了另一个源」——此时 effective 不可比。
    DISABLED_KEY = {"realtime": "realtime_quotes_enabled",
                    "minute": "minute_sync_enabled"}
    for dset, order in AUTHORITY_ORDER.items():
        cands = [p for p in plugins if dset in (p.get("datasets") or [])]
        ranked = sorted(cands, key=lambda p: (
            order.index(p["name"]) if p["name"] in order else 999))
        healthy = [p["name"] for p in ranked if p.get("available") and p.get("status") == "ok"]
        chosen = healthy[0] if healthy else None
        effective = prefs.get(PREF_KEY.get(dset, ""), None)
        enabled = prefs.get(DISABLED_KEY.get(dset, ""), None)
        comparable = enabled is not False
        authority[dset] = {
            "preregistered_order": order,
            "candidates_found": [p["name"] for p in ranked],
            "chosen": chosen,
            "effective_provider": effective,
            "effective_enabled": enabled,
            "preregistered_matches_effective": ((effective == chosen) if comparable else None),
            "note": ("" if comparable
                     else f"数据集未启用（{DISABLED_KEY[dset]}=false），effective 不可比"),
            "blocked": chosen is None,
        }
        if chosen and ranked and ranked[0]["name"] != chosen:
            failover.append({
                "dataset": dset,
                "preferred": ranked[0]["name"],
                "fell_back_to": chosen,
                "reason": f"首选 status={ranked[0].get('status')} available={ranked[0].get('available')}",
            })

    # availability timestamp：各数据集最近可用日期（TSP 提供，不臆造）
    freshness: dict[str, str | None] = {}
    for k in ("daily", "index_daily", "etf_daily", "adj_factor", "financials",
              "minute", "instruments"):
        v = status.get(k)
        if isinstance(v, dict):
            freshness[k] = v.get("last_date") or v.get("latest") or v.get("data_date")
        else:
            freshness[k] = None

    # 时间不可逆：行情最新日不得晚于真实今天
    td = api("/api/screener/trading-dates") or {}
    dates = td.get("available_dates") or []
    last_td = dates[-1] if dates else None
    pit_checks = []
    if last_td:
        try:
            d = datetime.fromisoformat(str(last_td)[:10]).date()
            pit_checks.append({
                "check": "trading_dates_not_in_future",
                "data_date": str(d),
                "today": str(now.date()),
                "pass": d <= now.date(),
            })
        except ValueError:
            pit_checks.append({"check": "trading_dates_not_in_future",
                               "data_date": last_td, "today": str(now.date()),
                               "pass": None, "note": "日期无法解析"})

    return {
        "schema": "tsp.r51_datasource_ledger.v1",
        "tsp_version": health.get("version"),
        "tsp_health": health.get("status"),
        "n_sources": len(plugins),
        "sources": plugins,
        "source_authority": authority,
        "failover_events": failover,
        "availability_timestamp": freshness,
        "last_trading_date": last_td,
        "pit_checks": pit_checks,
        "boundary": ("Hermes 只取数与工具调用；交易执行/持仓/成交/模拟账户由 TSP paper execution 负责。"
                     "本台账只读，不下单、不写 TSP 状态。"),
        "unknown_license_sources": [p["name"] for p in plugins if p["license"] == "unknown"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    rec = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / OUT_NAME).write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"TSP v{rec['tsp_version']} / {rec['tsp_health']} · 数据源 {rec['n_sources']} 个")
    for p in rec["sources"]:
        flag = "OK " if (p["available"] and p["status"] == "ok") else "!! "
        print(f"  {flag}{p['name']:10s} origin={p['origin']:12s} "
              f"key={'Y' if p['has_api_key'] else 'N'} ds={','.join(p['datasets'])}")
    print("source_authority（预注册优先级 → 实际选用）：")
    for dset, a in rec["source_authority"].items():
        mark = "BLOCKED" if a["blocked"] else a["chosen"]
        print(f"  {dset:12s} → {mark}  (候选 {a['candidates_found']})")
    if rec["failover_events"]:
        print(f"failover 事件 {len(rec['failover_events'])} 条：")
        for e in rec["failover_events"]:
            print(f"  {e['dataset']}: {e['preferred']} → {e['fell_back_to']} ({e['reason']})")
    else:
        print("failover 事件：0（所有首选源均可用）")
    if rec["unknown_license_sources"]:
        print(f"许可未知（不臆造，标待确认）：{rec['unknown_license_sources']}")
    for c in rec["pit_checks"]:
        print(f"PIT 校验 {c['check']}: {c['data_date']} vs today {c['today']} → "
              f"{'PASS' if c['pass'] else ('FAIL' if c['pass'] is False else '未验证')}")
    if args.verbose:
        print(json.dumps(rec["availability_timestamp"], ensure_ascii=False))
    print(f"WROTE out/{OUT_NAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
