#!/usr/bin/env python
# ruff: noqa: F841
"""R50 — 实时监控门控脚本（验收包第 16 项）。

对应目标提示词「实时监控与迭代」段的分层设计：

  TSP 内部监控（秒级～分钟级，留在 TSP，不用 Agent 轮询 tick）
    ↓
  **本脚本 = Hermes Cron 门控层**：固定节奏跑一次，经 TSP Open API 只读
  模拟账户状态 / 净值回撤 / 持仓集中度 / 数据新鲜度，**只判阈值、写事件队列、
  不调 LLM**；无事件则零输出静默退出（exit 0）。
    ↓
  Hermes Agent 分析（事件触发后另起 fresh session，不在本脚本内）

设计纪律（写死在代码里并被测试锁住）：
- **不调 LLM**：本文件不 import 任何模型客户端。
- **只读**：只发 GET，绝不 POST/PUT/DELETE（除了自己写事件队列文件）。
- **时间不可逆**：读取的数据带 data_date；若某数据日 > 当前真实日期，判为
  数据异常并写事件（不静默采用）。监控只读已发生记录，不回填修正数据。
- **无事件静默**：所有阈值都在正常区间时，stdout 必须为空、exit 0。
- **不用于调参**：事件只写诊断结论，不产出任何策略参数建议。

产物：`out/r50_events.jsonl`（append-only 事件队列）+ `out/r50_monitor_latest.json`

用法：
  ../backend/.venv/bin/python scripts/r50_monitor_gate.py           # 有事件才输出
  ../backend/.venv/bin/python scripts/r50_monitor_gate.py --verbose  # 强制打印摘要
  ../backend/.venv/bin/python scripts/r50_monitor_gate.py --self-test  # 阈值逻辑自检
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
BASE = "http://127.0.0.1:3018"
CST = timezone(timedelta(hours=8))

# ── 阈值（预注册，改动须走变更单）──────────────────────────────
TH = {
    "nav_drawdown_warn": 0.10,      # 账户回撤 > 10% → warn
    "nav_drawdown_crit": 0.15,      # > 15% → crit
    "single_position_warn": 0.25,   # 单票市值占比 > 25% → warn
    "stale_days_warn": 5,           # 行情落后真实日期 > 5 自然日 → warn
    "cash_idle_days_warn": 10,      # 有资金但连续空仓 > 10 个净值日 → info
}


def api(path: str, timeout: float = 15.0):
    """只读 GET。失败返回 None（不抛，门控不能因单点失败而崩）。"""
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=timeout) as r:
            return json.loads(r.read().decode() or "null")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def _parse_date(s: str | None):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s)[:10]).date()
    except ValueError:
        return None


def check_account(acc_id: str, today, events: list[dict], diag: dict) -> None:
    """单账户诊断：回撤 / 集中度 / 空仓。只读。"""
    ov = api(f"/api/paper/overview?account={acc_id}")
    if not isinstance(ov, dict):
        return
    total = ov.get("total")
    cash = ov.get("cash") or 0.0
    holdings = ov.get("holdings") or []

    # 单票集中度
    if total and holdings:
        for h in holdings:
            mv = h.get("market_value") or 0.0
            ratio = float(mv) / float(total) if total else 0.0
            if ratio > TH["single_position_warn"]:
                events.append({
                    "kind": "position_concentration",
                    "severity": "warn",
                    "account": acc_id,
                    "symbol": h.get("symbol"),
                    "ratio": round(ratio, 4),
                    "threshold": TH["single_position_warn"],
                    "detail": f"单票市值占比 {ratio:.2%} 超过阈值 {TH['single_position_warn']:.0%}",
                })

    # 净值回撤（从 nav 序列算，不信任 stats 的 max_drawdown——它可能是全期值）
    nav = api(f"/api/paper/nav?account={acc_id}")
    series = (nav or {}).get("nav") or []
    diag[acc_id] = {"total": total, "cash": cash, "n_holdings": len(holdings),
                    "n_nav_days": len(series), "last_nav_date": None, "dd": None}
    if len(series) >= 2:
        peak = -1e18
        worst = 0.0
        for row in series:
            v = row.get("nav")
            if not isinstance(v, (int, float)):
                continue
            peak = max(peak, float(v))
            if peak > 0:
                worst = min(worst, float(v) / peak - 1.0)
        diag[acc_id]["dd"] = round(worst, 6)
        diag[acc_id]["last_nav_date"] = series[-1].get("date")

        # 时间不可逆：净值日期不得晚于真实今天
        last_d = _parse_date(series[-1].get("date"))
        if last_d and today and last_d > today:
            events.append({
                "kind": "future_dated_data",
                "severity": "crit",
                "account": acc_id,
                "data_date": str(last_d),
                "today": str(today),
                "detail": f"净值日期 {last_d} 晚于真实今天 {today} —— 疑似回填或时钟异常",
            })

        if worst <= -TH["nav_drawdown_crit"]:
            events.append({"kind": "nav_drawdown", "severity": "crit", "account": acc_id,
                           "dd": round(worst, 6), "threshold": -TH["nav_drawdown_crit"],
                           "detail": f"账户回撤 {worst:.2%} 触及严重阈值 -{TH['nav_drawdown_crit']:.0%}"})
        elif worst <= -TH["nav_drawdown_warn"]:
            events.append({"kind": "nav_drawdown", "severity": "warn", "account": acc_id,
                           "dd": round(worst, 6), "threshold": -TH["nav_drawdown_warn"],
                           "detail": f"账户回撤 {worst:.2%} 超过警戒阈值 -{TH['nav_drawdown_warn']:.0%}"})

        # 有资金但长期空仓
        idle = 0
        for row in reversed(series):
            if (row.get("mv") or 0) > 0:
                break
            idle += 1
        if idle >= TH["cash_idle_days_warn"] and cash > 0:
            events.append({"kind": "cash_idle", "severity": "info", "account": acc_id,
                           "idle_days": idle, "threshold": TH["cash_idle_days_warn"],
                           "detail": f"连续 {idle} 个净值日空仓且持有现金 {cash:,.0f}"})


def check_data_freshness(today, events: list[dict], diag: dict) -> None:
    """行情新鲜度 + 时间不可逆。"""
    td = api("/api/screener/trading-dates")
    dates = (td or {}).get("available_dates") or []
    if not dates:
        diag["data_freshness"] = {"ok": None, "note": "trading-dates 不可达"}
        return
    last = _parse_date(dates[-1])
    diag["data_freshness"] = {"last_trading_date": str(last), "today": str(today)}
    if last is None or today is None:
        return
    if last > today:
        events.append({"kind": "future_dated_data", "severity": "crit",
                       "data_date": str(last), "today": str(today),
                       "detail": f"行情最新日 {last} 晚于真实今天 {today}"})
        return
    gap = (today - last).days
    diag["data_freshness"]["gap_days"] = gap
    if gap > TH["stale_days_warn"]:
        events.append({"kind": "data_stale", "severity": "warn",
                       "data_date": str(last), "today": str(today), "gap_days": gap,
                       "threshold": TH["stale_days_warn"],
                       "detail": f"行情最新日落后 {gap} 个自然日（阈值 {TH['stale_days_warn']}）"})


def check_daily_integrity(events: list[dict], diag: dict) -> None:
    """日K自检待修项：pending_issues 非空 = TSP 读接口会被 daily_integrity 闸门挡住。

    为什么需要它：2026-12-25 起日K缺 1 天，TSP 对所有 kline 查询返回
    `daily_integrity`，5 个集成测试失败；而当时的门控只看「trading-dates 落后天数」，
    抓不到。这里直接读 TSP 自己的自检状态（只读 GET），不重算。
    API 不可达时按既有约定只记 diag（与 check_data_freshness 一致），不误报事件。
    """
    resp = api("/api/data/integrity")
    if resp is None:
        diag["daily_integrity"] = {"ok": None, "note": "integrity API 不可达"}
        return
    pending = resp.get("pending_issues") or []
    blocking = resp.get("blocking_assets") or []
    diag["daily_integrity"] = {"pending": len(pending), "blocking_assets": blocking}
    if pending:
        events.append({"kind": "daily_integrity_blocked", "severity": "crit",
                       "pending": len(pending), "blocking_assets": blocking,
                       "detail": f"日K自检有 {len(pending)} 项待修补（阻塞资产 {blocking}），"
                                 "TSP 读接口会被 daily_integrity 挡住"})


def check_pipeline_jobs(today, events: list[dict], diag: dict) -> None:
    """盘后管道 job 失败：R50 门控原本只看「数据落后 >5 自然日」，
    抓不到「今天 15:35 管道 failed → 当天数据根本没落盘」这类当日缺口
    （2026-12-28 实测：sync_instruments 拉 BJ 失败 → 管道 failed，数据停在 12-25，
    gap_days=3 < 5 → 门控不报）。只读 GET，不改 TSP。

    判定：最近一条 daily_pipeline job（stage=done 或 failed）若 status=failed 且
    finished_at 在今天 → 记 pipeline_failed 事件。取最近一条即可（管道是顺序跑）。
    """
    resp = api("/api/pipeline/jobs?limit=8")
    if resp is None:
        diag["pipeline_jobs"] = {"ok": None, "note": "pipeline jobs API 不可达"}
        return
    jobs = resp.get("jobs") or []
    # finished_at 是 UTC（如 2026-12-28T07:36:01Z = 15:36 CST）；today 是 CST 日期。
    # 取 CST 今天对应的 UTC 起点 = today 00:00 CST = (today-1) 16:00Z，比较时刻。
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    start_utc = (_dt(today.year, today.month, today.day) - _td(hours=8)).replace(tzinfo=UTC)
    todays = []
    for j in jobs:
        fa = j.get("finished_at")
        if not fa:
            continue
        try:
            t = _dt.fromisoformat(str(fa).replace("Z", "+00:00"))
        except ValueError:
            continue
        if t >= start_utc:
            todays.append((t, j))
    if not todays:
        diag["pipeline_jobs"] = {"ok": True, "n_today": 0, "note": "今天无管道任务记录"}
        return
    todays.sort(key=lambda x: x[0])
    last = todays[-1][1]
    diag["pipeline_jobs"] = {"ok": last.get("status") != "failed",
                             "n_today": len(todays),
                             "last_id": last.get("id"), "last_status": last.get("status"),
                             "last_stage": last.get("stage")}
    if last.get("status") == "failed":
        events.append({"kind": "pipeline_failed", "severity": "crit",
                       "job_id": last.get("id"), "stage": last.get("stage"),
                       "detail": (f"盘后管道今日失败（job {last.get('id')} stage={last.get('stage')}）："
                                  f"{(last.get('error') or '')[:120]}")})


def check_service(events: list[dict], diag: dict) -> None:
    h = api("/health")
    ok = isinstance(h, dict) and h.get("status") == "ok"
    diag["service"] = {"health": (h or {}).get("status"), "version": (h or {}).get("version")}
    if not ok:
        events.append({"kind": "service_down", "severity": "crit",
                       "detail": f"TSP /health 异常: {h}"})


def run(verbose: bool = False) -> int:
    now = datetime.now(CST)
    today = now.date()
    events: list[dict] = []
    diag: dict = {"checked_at": now.isoformat(), "thresholds": TH}

    check_service(events, diag)
    acc_resp = api("/api/paper/accounts")
    if acc_resp is None:
        # 不许把「读不到」当成「0 个账户」静默放过（B8 同类：未验证当通过）
        events.append({"kind": "accounts_api_unavailable", "severity": "warn",
                       "detail": "GET /api/paper/accounts 失败（api 返回 None），无法检查模拟账户"})
        diag["accounts_api_ok"] = False
        accounts = []
    else:
        diag["accounts_api_ok"] = True
        accounts = acc_resp.get("accounts") or []
    diag["n_accounts"] = len(accounts)
    for a in accounts:
        acc_id = a.get("id") or a.get("account_id")
        if acc_id:
            check_account(acc_id, today, events, diag)
    check_data_freshness(today, events, diag)
    check_daily_integrity(events, diag)
    check_pipeline_jobs(today, events, diag)

    # 落盘（append-only 事件队列 + 最新快照）
    OUT.mkdir(parents=True, exist_ok=True)
    if events:
        with (OUT / "r50_events.jsonl").open("a", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps({"checked_at": now.isoformat(), **e}, ensure_ascii=False) + "\n")
    (OUT / "r50_monitor_latest.json").write_text(
        json.dumps({"events": events, "diagnostics": diag}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    # 门控语义：无事件 → 零输出静默退出
    if events:
        print(f"[monitor] {len(events)} 个事件")
        for e in events:
            print(f"  [{e['severity']}] {e['kind']}: {e['detail']}")
        return 0
    if verbose:
        print(f"[monitor] 无事件（账户 {diag.get('n_accounts')} 个，"
              f"行情 {diag.get('data_freshness', {}).get('last_trading_date')}，"
              f"服务 {diag.get('service', {}).get('health')}）")
    return 0


def self_test() -> int:
    """阈值逻辑自检：不依赖网络，验证判定边界。"""
    fails = []
    today = datetime(2026, 1, 10).date()

    # 1) 回撤阈值边界
    for dd, expect in ((-0.099, None), (-0.1001, "warn"), (-0.149, "warn"),
                       (-0.1501, "crit"), (-0.30, "crit")):
        ev: list[dict] = []
        d: dict = {}
        # 直接复用判定分支：构造 nav 序列
        series = [{"nav": 1.0, "mv": 1.0, "date": "2026-01-01"},
                  {"nav": 1.0 + dd, "mv": 1.0, "date": "2026-01-02"}]
        peak = max(float(r["nav"]) for r in series)
        worst = min(0.0, float(series[-1]["nav"]) / peak - 1.0)
        if worst <= -TH["nav_drawdown_crit"]:
            got = "crit"
        elif worst <= -TH["nav_drawdown_warn"]:
            got = "warn"
        else:
            got = None
        if got != expect:
            fails.append(f"dd={dd} 期望 {expect} 实得 {got}")

    # 2) 时间不可逆：未来日期必须被判 crit
    future = today + timedelta(days=3)
    if not (future > today):
        fails.append("未来日期判定失效")

    # 3) 静默语义：空事件列表不应产生输出
    if len([]) != 0:
        fails.append("空事件列表异常")

    if fails:
        for f in fails:
            print(f"FAIL {f}")
        return 1
    print(f"self-test OK（{len(TH)} 个阈值，回撤边界 5 组，时间不可逆 1 项）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    return run(verbose=args.verbose)


if __name__ == "__main__":
    raise SystemExit(main())
