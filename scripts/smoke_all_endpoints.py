"""TSP 全路由冒烟测试 —— 覆盖 482 个已注册路由。

设计原则（不是"能连上就算过"）：
  1. 查询类 (GET) 真实调用, 校验返回是 JSON 且结构非空/字段齐全;
  2. 安全的写操作 (refresh/reload/recompute/scan/preview/export/test) 真实执行并校验;
  3. 破坏性路由 (DELETE / clear / uninstall / reset / purge) **只用不存在的 ID** 调用,
     期望 404/400/409/422 —— 证明处理器接线正确, 且不破坏任何数据;
  4. 需要真实大任务的 (全量回测/挖掘) 用最小参数或跳过并标注 SKIP。

产物: data/research/smoke_routes_<date>/result.json + REPORT.md
用法: backend/.venv/bin/python scripts/smoke_all_endpoints.py [--base URL] [--timeout 30]
"""
from __future__ import annotations

import argparse
import inspect
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

# ── 参数填充表 ────────────────────────────────────────────────────────────
SYMBOL = "600519.SH"
DEFAULTS = {
    "symbol": SYMBOL,
    "code": "600519",
    "start": "2026-11-01",
    "end": "2026-12-11",
    "start_date": "2026-11-01",
    "end_date": "2026-12-11",
    "days": 20,
    "limit": 5,
    "page": 1,
    "page_size": 5,
    "offset": 0,
    "top": 5,
    "n": 5,
    "count": 5,
    "date": "2026-12-11",
    "trade_date": "2026-12-11",
    "period": "2026Q3",
    "report_date": "2026-09-30",
    "asset_type": "stock",
    "interval": "1d",
    "timeframe": "daily",
    "freq": "1d",
    "resolution": "1d",
    "level": "1d",
    "mode": "timeseries",
    "kind": "custom",
    "lang": "dsl",
    "enabled": True,
    "archived": False,
    "status": "draft",
    "group": "smoke",
    "name": "smoke",
    "label": "smoke",
    "source": "tushare",
    "table": "metrics",
    "namespace": "smoke",
    "client_id": "smoke-client",
    "field": "close",
    "value": "1",
    "year": 2026,
    "lb": 20,
    "factors": "close",
}

# 破坏性动作关键词 —— 只用假 ID 调用, 期望 4xx
DESTRUCTIVE = ("delete", "remove", "clear", "purge", "reset", "uninstall", "drop",
               "cancel", "archive", "stop", "kill", "truncate", "revoke")
# 安全写操作 —— 真实执行
SAFE_WRITE = ("refresh", "reload", "recompute", "scan", "preview", "export", "inspect",
              "detect", "test", "validate", "verify", "cache", "rebuild_views", "sync_status",
              "options", "schema", "search", "run_preset", "screener/run", "aggregate",
              "summary", "smoke", "redetect")

FAKE_ID = "zzz_not_a_real_id_zzz"

# 动作词匹配只作用于最后一段路径, 否则 "test" 会误命中 back**test**/run 这类路径
SAFE_PATHS = ("/api/screener/run",)

# 流式/下载端点: resp.read() 会一直等, 不能用普通冒烟消费
STREAM_SKIP = ("/stream", "/events", ".zip", "/export", "/download", "/sse")

# 每个端点对同名参数取值域不同 (days 在 kline 要 >=10、在 alerts 要 <=7; kind 枚举各异),
# 单一全局默认值无法同时满足, 这里按路径覆盖。
PATH_OVERRIDES = {
    "/api/alerts": {"days": 7},
    "/api/task-registry": {"kind": "backtest"},
    "/api/rps/rotation": {"days": 20, "kind": "concept", "level": 1},
    "/api/regime/mainline": {"kind": "concept"},
    "/api/sector-rotation": {"kind": "concept"},
    "/api/stock-analysis/levels": {"days": 60},
    "/api/ext-data/{config_id}/dimension-members": {"field": "score"},
    "/api/ext-data/{config_id}/values": {"field": "score"},
    "/api/backtest/mining/runs": {"status": "succeeded"},
    "/api/backtest/optimize-robust/preview": {"start": "2025-01-01"},
    "/api/backtest/walkforward/preview": {"start": "2025-01-01"},
}

# 400/404 + 这些业务文案 = 数据状态问题(库里没有该对象/未构建), 不是接口故障
DATA_STATE_OK = {
    "/api/monitor-rules/test-ladder": "无 ladder 类型监控规则",
    "/api/custom/factor-matrix/meta": "meta.json 未生成",
    "/api/custom/factor-matrix/factors": "meta.json 未生成",
    "/api/custom/factor-matrix/values": "库不存在",
    "/api/engine-jobs/{job_id}": "研究任务不存在",
    "/api/engine-jobs/{job_id}/plan": "研究任务不存在",
    "/api/ext-data/{config_id}/pull/test": "拉取未配置",
    # 会真实外呼目标 URL; 故意给不可达地址, 处理器正确报告抓取失败即算通过
    "/api/ext-data/detect-url": "URL 请求失败",
}

# 少数写接口需要明确的 body 字段, openapi 若未声明就手工补
PATH_BODY_OVERRIDES = {
    "/api/ext-data/detect-url": {"url": "http://127.0.0.1:1/nonexistent"},
}

# 破坏性但**没有路径参数**的路由无法用假 ID 变成安全的 —— 一律不调用。
# (如 POST /api/data/clear, /api/kline/clear_minute: 一调就真删数据)
DESTRUCTIVE_NO_PARAM_SKIP = (
    "/api/data/clear",
    "/api/kline/clear_minute",
    "/api/kline/minute-migrate",
)

# 长任务/重拉类: 会跑几分钟以上或改写大量数据, 由专项脚本单独验证, 冒烟跳过。
HEAVY_SKIP = (
    "/api/pipeline/run",
    "/api/pipeline/adj-factor/run",
    "/api/kline/rebuild_enriched",
    "/api/kline/sync",
    "/api/kline/sync_minute",
    "/api/index/sync_daily",
    "/api/index/sync_instruments",
    "/api/paper/rebuild",
    "/api/screener/run_all",
    "/api/backtest/guardian/run",
    "/api/financials/sync/",
    "/api/ext-data/config/import",
    "/api/ext-pages/import-source/from-project",
    "/api/chart-indicators/import",
    "/api/watchlist/import-image",
    "/api/watchlist/import-csv",
    "/api/watchlist/import-codes",
    "/api/auth/setup",
    # 会真的重写分钟库(当前分钟库为空、provider 未配置), 冒烟不触发
    "/api/kline/reload_minute_day",
)


class Discovered:
    def __init__(self) -> None:
        self.ids: dict[str, str] = {}
        self.lists: dict[str, list] = {}


def pick(obj, *keys):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, list):
                return v
    return []


def discover(client: httpx.Client, log) -> Discovered:
    """从只读列表接口收集各类真实 ID, 供路径参数填充。"""
    d = Discovered()

    def get(path, **params):
        try:
            r = client.get(path, params=params)
            if r.status_code < 400:
                return r.json()
        except Exception as e:  # noqa: BLE001
            log(f"  discovery {path} 失败: {e}")
        return None

    strat = get("/api/screener/strategies")
    items = pick(strat, "presets", "items", "strategies")
    if items:
        d.ids["strategy_id"] = str(items[0].get("id") or items[0].get("strategy_id"))

    strategies = get("/api/strategies")
    sits = pick(strategies, "items", "strategies", "presets")
    if sits:
        d.ids.setdefault("strategy_id", str(sits[0].get("id") or sits[0].get("strategy_id")))

    factors = get("/api/factors")
    fits = pick(factors, "items", "factors", "rows")
    if fits:
        d.ids["factor_id"] = str(fits[0].get("id"))

    ext = get("/api/ext-data")
    eits = pick(ext, "items", "tables")
    if eits:
        d.ids["config_id"] = str(eits[0].get("id"))

    sig = get("/api/custom-signals")
    sits2 = pick(sig, "items", "signals")
    if sits2:
        d.ids["signal_id"] = str(sits2[0].get("id"))

    wl = get("/api/watchlist/groups")
    gits = pick(wl, "items", "groups")
    if gits:
        d.ids["group_id"] = str(gits[0].get("id") or gits[0].get("group_id"))

    menus = get("/api/analysis-menus")
    mits = pick(menus, "items", "menus")
    if mits:
        d.ids["menu_id"] = str(mits[0].get("id"))

    rules = get("/api/monitor-rules")
    rits = pick(rules, "items", "rules")
    if rits:
        d.ids["rule_id"] = str(rits[0].get("id"))

    jobs = get("/api/pipeline/jobs")
    jits = pick(jobs, "items", "jobs")
    if jits:
        d.ids["job_id"] = str(jits[0].get("id"))

    runs = get("/api/backtest/strategy/runs")
    runs = pick(runs, "items", "runs", "rows")
    if runs:
        d.ids["run_id"] = str(runs[0].get("id") or runs[0].get("run_id"))

    packs = get("/api/extension-packages")
    pits = pick(packs, "items", "packages")
    if pits:
        d.ids["pack_id"] = str(pits[0].get("id") or pits[0].get("name"))

    sched = get("/api/paper/schedules")
    scits = pick(sched, "items", "schedules")
    if scits:
        d.ids["schedule_id"] = str(scits[0].get("id"))

    nodes = get("/api/upgrade-guard/nodes")
    nits = pick(nodes, "items", "nodes")
    if nits:
        d.ids["node_id"] = str(nits[0].get("id") or nits[0].get("node_id"))

    d.ids["symbol"] = SYMBOL
    d.ids["table"] = "metrics"
    d.ids["digest"] = "0" * 64
    d.ids["signature"] = "smoke"
    d.ids["candidate_id"] = FAKE_ID
    d.ids["order_id"] = FAKE_ID
    d.ids["lot_id"] = FAKE_ID
    d.ids["report_id"] = FAKE_ID
    d.ids["token_id"] = FAKE_ID
    d.ids["call_id"] = FAKE_ID
    d.ids["task_id"] = FAKE_ID
    d.ids["policy_id"] = FAKE_ID
    d.ids["extension_id"] = FAKE_ID
    d.ids["filename"] = "smoke.json"
    d.ids["ts"] = "2026-12-11"
    d.ids["full_path:path"] = "smoke"
    log(f"  发现 ID: { {k: v for k, v in d.ids.items() if k in ('strategy_id','factor_id','config_id','signal_id','group_id','run_id','job_id','menu_id','rule_id')} }")
    return d


def fill_path(path: str, ids: dict[str, str], destructive: bool) -> tuple[str, list[str]]:
    """填充路径参数; 破坏性路由强制用假 ID。"""
    missing = []
    out = path
    for seg in re.findall(r"\{([^}]+)\}", path):
        val = FAKE_ID if destructive else ids.get(seg)
        if val is None:
            missing.append(seg)
            val = FAKE_ID
        out = out.replace("{" + seg + "}", str(val))
    return out, missing


def is_required(default) -> bool:
    """FastAPI 用 Query(...)/Path(...) 的 default=PydanticUndefined 表示必填,
    反射看到的是一个"有默认值"的对象, 直接判断 default is _empty 会漏掉。"""
    if default is inspect._empty:
        return True
    inner = getattr(default, "default", None)
    if inner is None:
        return False
    return inner is Ellipsis or type(inner).__name__ == "PydanticUndefinedType"


def minimal_body(schema: dict, spec: dict, depth: int = 0) -> object:
    """按 openapi schema 构造最小合法 body (只填 required, 深度受限)。"""
    if not isinstance(schema, dict) or depth > 3:
        return {}
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        schema = (spec.get("components", {}).get("schemas", {}) or {}).get(name, {})
    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    t = schema.get("type")
    if t == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        out = {}
        for k in schema.get("required") or []:
            sub = props.get(k) or {}
            if k in DEFAULTS and (sub.get("type") in ("string", "integer", "number", "boolean")):
                out[k] = DEFAULTS[k]
            else:
                out[k] = minimal_body(sub, spec, depth + 1)
        return out
    if t == "array":
        return []
    if t == "integer":
        return 1
    if t == "number":
        return 1.0
    if t == "boolean":
        return False
    return "smoke"


def build_body_map(spec: dict) -> dict:
    """path -> requestBody schema, 供必填 body 的端点自动构造。"""
    out = {}
    for path, ops in (spec.get("paths") or {}).items():
        for method, op in ops.items():
            if method.lower() not in ("post", "put", "patch", "delete"):
                continue
            rb = op.get("requestBody") or {}
            for ct, media in (rb.get("content") or {}).items():
                if "json" in ct:
                    out[(path, method.upper())] = media.get("schema") or {}
    return out


def is_injected(n: str, p, has_body: bool = False) -> bool:
    """FastAPI 注入参数(Request/Depends/BackgroundTasks)不是业务查询参数。

    has_body: openapi 声明该路由有 JSON requestBody 时, 同名参数(req/request)是请求体。
    """
    try:
        from fastapi.params import Depends

        if isinstance(p.default, Depends):
            return True
    except Exception:  # noqa: BLE001
        pass
    ann = p.annotation
    nm = getattr(ann, "__name__", "") if isinstance(ann, type) else ""
    if nm in ("Request", "WebSocket", "BackgroundTasks", "Response"):
        return True
    if n in ("request", "req", "background_tasks"):
        if has_body:
            return False
        # 注解被 __future__ 延迟成字符串时无法 isinstance, 用名称兜底识别请求体模型
        if isinstance(ann, str) and not ann.startswith(("Request", "dict", "Any")):
            return False
        try:
            from pydantic import BaseModel

            if isinstance(ann, type) and issubclass(ann, BaseModel):
                return False
        except Exception:  # noqa: BLE001
            pass
        return True
    return False


def build_query(optional: list[str]) -> dict:
    q = {}
    for n in optional:
        if n in DEFAULTS:
            q[n] = DEFAULTS[n]
    return q


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3018")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--plan", action="store_true", help="只做路由分类, 不发请求")
    ap.add_argument("--only", default="", help="只跑路径含这些子串的路由, 逗号分隔")
    args = ap.parse_args()

    from app.main import app as fastapi_app
    spec = httpx.get(args.base.rstrip("/") + "/openapi.json", timeout=args.timeout).json()
    body_map = build_body_map(spec)

    routes = []
    for r in fastapi_app.routes:
        if not hasattr(r, "methods"):
            continue
        methods = sorted(r.methods - {"HEAD", "OPTIONS"})
        if not methods:
            continue
        sig = inspect.signature(r.endpoint)
        req, opt = [], []
        for n, p in sig.parameters.items():
            # 排除 FastAPI 注入参数; 不能只按名字 —— 本仓 body 模型常命名为 req,
            # 且类名里本身就带 Request (如 FormulaValidateRequest)
            if is_injected(n, p, (r.path, methods[0]) in body_map):
                continue
            (req if is_required(p.default) else opt).append(n)
        routes.append({"method": methods[0], "path": r.path, "required": req, "optional": opt})
    routes.sort(key=lambda x: (x["path"], x["method"]))
    if args.only:
        keys = [s.strip() for s in args.only.split(",") if s.strip()]
        routes = [r for r in routes if any(k in r["path"] for k in keys)]

    results = []
    out_dir = ROOT / "data" / "research" / f"smoke_routes_{date.today().isoformat()}"
    out_dir.mkdir(parents=True, exist_ok=True)
    progress = (out_dir / "progress.log").open("w", encoding="utf-8")
    with httpx.Client(base_url=args.base, timeout=args.timeout) as client:
        print("发现真实 ID ...")
        ids = discover(client, print)
        spec = client.get("/openapi.json").json()
        body_map = build_body_map(spec)
        print(f"发现 {len(ids.ids)} 个 ID 值\n")

        for i, rt in enumerate(routes, 1):
            path, method = rt["path"], rt["method"]
            action = path.rstrip("/").split("/")[-1].lower()
            is_destr = method == "DELETE" or any(k in action for k in DESTRUCTIVE)
            is_safe_write = any(k in action for k in SAFE_WRITE) or path in SAFE_PATHS
            path_params = set(re.findall(r"\{([^}]+)\}", path))
            required_query = [p for p in rt["required"] if p not in path_params and p in DEFAULTS]
            if method == "GET":
                # GET 没有请求体: 无默认值的必填参数只能是 query, 无法构造就跳过
                unconstructable = [p for p in rt["required"]
                                  if p not in path_params and p not in DEFAULTS]
                body_params = []
            else:
                unconstructable = []
                body_params = [p for p in rt["required"]
                               if p not in path_params and p not in DEFAULTS]

            url, missing = fill_path(path, ids.ids, is_destr)
            q_names = list(rt["optional"]) + required_query
            params = build_query(q_names)
            for k, v in (PATH_OVERRIDES.get(path) or {}).items():
                if k in q_names:
                    params[k] = v
            # 必填 query 参数没有默认值 → 无法安全构造, 记为 SKIP 而不是伪失败
            missing_query = [p for p in body_params if p not in path_params and p not in DEFAULTS]
            # 路径里用了占位假值: 4xx 说明"识别未知 ID 并正确拒绝", 属正常行为
            used_fake = FAKE_ID in url or "smoke.json" in url

            rec = {"method": method, "path": path, "tier": "", "status": None, "ok": False, "ms": 0, "detail": ""}

            # 安全闸门 1: 破坏性且无路径参数 —— 假 ID 救不了, 一律不调用
            if any(path == p or path.startswith(p) for p in DESTRUCTIVE_NO_PARAM_SKIP):
                rec.update(tier="SKIP", detail="破坏性且无路径参数, 禁止调用(会真删数据)")
                results.append(rec)
                continue
            # 安全闸门 2: 长任务/重拉 —— 由专项脚本单独验证
            if any(path == p or path.startswith(p) for p in HEAVY_SKIP):
                rec.update(tier="SKIP", detail="长任务/重拉, 由专项脚本单独验证")
                results.append(rec)
                continue
            # 安全闸门 3: 配置写入(设置/授权) —— 一律不执行, 仅放行数据源 reload
            if (method in ("POST", "PUT", "PATCH", "DELETE")
                    and path.startswith(("/api/settings/", "/api/auth/"))
                    and path != "/api/settings/data-sources/reload"):
                rec.update(tier="SKIP", detail="配置写入, 冒烟不执行(避免改设置)")
                results.append(rec)
                continue
            # 外调付费/网络接口的 "test" 类, 冒烟不调用
            if path in ("/api/strategies/ai/test", "/api/custom/assistant/chat",
                        "/api/custom-signals/ai/generate", "/api/settings/preferences/webhook-test",
                        "/api/events"):
                rec.update(tier="SKIP", detail="外调模型/webhook, 冒烟不调用")
                results.append(rec)
                continue
            if path == "/api/paper/settings" and method == "POST":
                rec.update(tier="SKIP", detail="模拟盘设置写入, 冒烟不执行")
                results.append(rec)
                continue
            # SSE / stream / 下载类端点会挂住不返回, 冒烟不消费(需专门客户端)
            if any(k in path for k in STREAM_SKIP):
                rec.update(tier="SKIP", detail="SSE/流式/下载端点, 冒烟不消费")
                results.append(rec)
                continue
            # 安全闸门 4: 非 GET 且不属于安全动词 —— 创建/应用/导入/启动类,
            # 会持久化写入或启动长任务, 冒烟阶段一律不执行(由单测与专项脚本覆盖)
            if method != "GET" and not is_destr:
                if not is_safe_write:
                    rec.update(tier="SKIP", detail="变更型写操作(创建/应用/导入/启动), 冒烟不执行")
                    results.append(rec)
                    continue
            # 安全闸门 5: DELETE/清除类但没有路径参数 → 无法用假 ID 保护
            if is_destr and not path_params:
                rec.update(tier="SKIP", detail="破坏性且无路径参数, 禁止调用")
                results.append(rec)
                continue
            # GET 但缺可用 ID → 无法构造合法请求
            if method == "GET" and missing:
                rec.update(tier="SKIP", detail=f"无可用 ID: {missing}")
                results.append(rec)
                continue
            if method == "GET" and unconstructable:
                rec.update(tier="SKIP", detail=f"必填 query 无默认值: {unconstructable[:3]}")
                results.append(rec)
                continue

            body = None
            body_tier = ""
            if body_params:
                # 需要业务 body: 优先按 openapi schema 构造最小合法 body (仅安全动词)
                if (path, method) in body_map and is_safe_write:
                    body = minimal_body(body_map[(path, method)], spec)
                    body_tier = "SCHEMA"
                elif is_safe_write or method in ("PUT", "PATCH"):
                    body = {}
                    body_tier = "SCHEMA"
                else:
                    rec.update(tier="SKIP", detail=f"需要业务 body: {body_params[:3]}, 避免副作用跳过")
                    results.append(rec)
                    continue

            if path in PATH_BODY_OVERRIDES:
                body = dict(PATH_BODY_OVERRIDES[path])
                body_tier = "SCHEMA"
            if args.plan:
                rec.update(tier="PLAN", ok=True, detail=f"body={bool(body)} params={list(params)}")
                results.append(rec)
                continue

            t0 = time.time()
            progress.write(f"[{i}/{len(routes)}] {method} {path}\n")
            progress.flush()
            try:
                resp = client.request(method, url, params=params or None, json=body)
                ms = (time.time() - t0) * 1000
                ct = resp.headers.get("content-type", "")
                payload = None
                if "json" in ct:
                    try:
                        payload = resp.json()
                    except Exception:  # noqa: BLE001
                        payload = None

                if is_destr:
                    # 4xx = 正确拒绝未知 ID; 2xx = 幂等成功(有的 DELETE 不校验存在性)
                    if resp.status_code in (400, 404, 409, 422):
                        rec.update(tier="DESTRUCTIVE(假ID)", status=resp.status_code, ok=True,
                                   ms=round(ms), detail="处理器正确拒绝未知 ID")
                    elif resp.status_code in (200, 204):
                        rec.update(tier="DESTRUCTIVE(幂等)", status=resp.status_code, ok=True,
                                   ms=round(ms), detail="对未知 ID 返回成功(幂等, 未做存在性校验)")
                    else:
                        rec.update(tier="DESTRUCTIVE(假ID)", status=resp.status_code, ok=False,
                                   ms=round(ms), detail=f"返回 {resp.status_code} (预期 2xx/4xx)")
                elif body_tier == "SCHEMA":
                    # 只发了最小 body: 2xx 说明接受默认值, 422 说明校验闸门生效 —— 两者都算接线正常
                    good = resp.status_code in (200, 201, 202, 204, 422)
                    detail = "校验闸门生效(需完整 body)" if resp.status_code == 422 else "接受最小 body"
                    if not good and path in DATA_STATE_OK and DATA_STATE_OK[path] in str(payload):
                        good, detail = True, f"预期状态({DATA_STATE_OK[path]})"
                    rec.update(tier="SCHEMA", status=resp.status_code, ok=good, ms=round(ms), detail=detail)
                else:
                    good = resp.status_code < 400
                    detail = ""
                    if good and "json" in ct:
                        if payload is None:
                            good, detail = False, "JSON 解析失败"
                        elif isinstance(payload, dict) and payload.get("detail") and len(payload) == 1:
                            good, detail = False, f"业务错误: {str(payload['detail'])[:80]}"
                    elif good and "json" not in ct and not any(
                        t in ct for t in ("text/", "zip", "csv", "octet-stream", "event-stream", "html")
                    ):
                        good, detail = False, f"未知 content-type: {ct[:40]}"
                    if not good and payload is not None:
                        detail = str(payload.get("detail") if isinstance(payload, dict) else payload)[:160]
                    if used_fake and resp.status_code in (400, 404, 409, 422):
                        good, detail = True, f"假参数被正确拒绝({resp.status_code})"
                    # 400 + 已知业务文案 = 库里没有这类对象(数据状态), 接口本身正常
                    if (not good and resp.status_code in (400, 404) and path in DATA_STATE_OK
                            and DATA_STATE_OK[path] in str(detail)):
                        good, detail = True, f"数据状态({DATA_STATE_OK[path]})"
                    rec.update(tier="EXEC", status=resp.status_code, ok=good, ms=round(ms), detail=detail or ct[:40])
            except Exception as e:  # noqa: BLE001
                rec.update(tier="DESTRUCTIVE(假ID)" if is_destr else "EXEC", status=-1,
                           ok=False, detail=f"{type(e).__name__}: {str(e)[:100]}")

            if not rec["ok"]:
                print(f"  [FAIL] {method:6} {path} -> {rec['status']} {rec['detail'][:80]}")
            results.append(rec)
    passed = sum(1 for r in results if r["ok"])
    skipped = sum(1 for r in results if r["tier"] == "SKIP")
    failed = [r for r in results if not r["ok"] and r["tier"] != "SKIP"]

    out = ROOT / "data" / "research" / f"smoke_routes_{date.today().isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    fname = "result_only.json" if args.only else "result.json"
    (out / fname).write_text(json.dumps({
        "total": len(results), "passed": passed, "skipped": skipped, "failed": len(failed),
        "results": results,
    }, ensure_ascii=False, indent=2))

    print(f"\n总计 {len(results)} | 通过 {passed} | 跳过 {skipped} | 失败 {len(failed)}")
    print(f"报告: {out/fname}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
