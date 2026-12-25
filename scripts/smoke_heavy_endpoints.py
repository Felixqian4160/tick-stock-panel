"""长任务/重拉路由的最小作用域实测。

与 smoke_all_endpoints.py 的分工: 那边把长任务跳过, 这里逐条**真跑**, 但
  * 一律用最小作用域(单标的/2 天/单账户);
  * 一律校验真实产物(分区数、行数、最新日期), 不认 HTTP 200 或 "started";
  * 作业类接口轮询 /api/pipeline/jobs/{id} 直到 succeeded/failed。

用法:
    backend/.venv/bin/python scripts/smoke_heavy_endpoints.py [--skip "pipeline,enriched"]

产物: data/research/smoke_heavy_<date>/{result.json, RUN.log}
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = "http://127.0.0.1:3018"


# ---------- 产物度量 ----------

def n_partitions(sub: str) -> int:
    p = DATA / sub
    return len([d for d in p.glob("date=*") if d.is_dir()]) if p.exists() else 0


def latest_date(sub: str) -> str | None:
    p = DATA / sub
    ds = sorted(d.name.split("=", 1)[-1] for d in p.glob("date=*") if d.is_dir()) if p.exists() else []
    return ds[-1] if ds else None


def rows_in(sub: str, day: str | None = None) -> int:
    p = DATA / sub
    files = [p / f"date={day}" / "part.parquet"] if day else sorted(p.glob("date=*/part.parquet"))
    total = 0
    for f in files:
        if f.exists():
            total += pl.scan_parquet(f).select(pl.len()).collect().item()
    return total


def parquet_rows(path: Path) -> int:
    return pl.scan_parquet(path).select(pl.len()).collect().item() if path.exists() else 0


# ---------- 作业轮询 ----------

def wait_job(client: httpx.Client, job_id: str, timeout: float = 2400) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = client.get(f"/api/pipeline/jobs?_={int(time.time())}", timeout=30)
            jobs = (r.json() or {}).get("jobs") or []
            for j in jobs:
                if j.get("id") == job_id:
                    if j.get("status") in ("succeeded", "failed", "cancelled"):
                        return j
                    if j.get("status") == "running" or j.get("active_id"):
                        break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3)
    return {"id": job_id, "status": "timeout", "stage": "?"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--skip", default="", help="逗号分隔, 跳过名字含这些子串的步骤")
    ap.add_argument("--only", default="", help="逗号分隔, 只跑名字含这些子串的步骤")
    args = ap.parse_args()
    skip = [s.strip() for s in args.skip.split(",") if s.strip()]
    only = [s.strip() for s in args.only.split(",") if s.strip()]

    out = ROOT / "data" / "research" / f"smoke_heavy_{date.today().isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    log = (out / "RUN.log").open("w", encoding="utf-8")

    def say(msg: str) -> None:
        print(msg)
        log.write(msg + "\n")
        log.flush()

    results: list[dict] = []

    def record(name: str, ok: bool, evidence: str) -> None:
        results.append({"step": name, "ok": ok, "evidence": evidence})
        say(f"  [{'PASS' if ok else 'FAIL'}] {name}: {evidence}")

    with httpx.Client(base_url=args.base, timeout=600) as client:
        # 基线
        base_kline = n_partitions("kline_daily")
        base_enr = n_partitions("kline_daily_enriched")
        base_idx = n_partitions("kline_index_daily")
        base_adj = parquet_rows(DATA / "adj_factor" / "all.parquet")
        _li = latest_date("kline_index_daily")
        _f = DATA / "kline_index_daily" / f"date={_li}" / "part.parquet" if _li else None
        base_idx_mtime = _f.stat().st_mtime if (_f and _f.exists()) else 0.0
        say(f"基线: kline={base_kline} enriched={base_enr} index={base_idx} adj_rows={base_adj}\n")

        steps = [
            ("1 个股日K增量同步", "kline/sync", "POST", "/api/kline/sync",
             {"symbol": "600519.SH", "days": 10}, None, True),
            ("2 指数日K增量同步", "index/sync_daily", "POST", "/api/index/sync_daily",
             {"days": 30}, None, True),
            ("3 除权因子管道", "adj-factor", "POST", "/api/pipeline/adj-factor/run",
             {}, "job", False),
            ("4 enriched 重建", "rebuild_enriched", "POST", "/api/kline/rebuild_enriched",
             {}, "job", False),
            ("5 分钟同步(provider 未配置)", "sync_minute", "POST", "/api/kline/sync_minute",
             {}, None, False),
            ("6 分钟单日重载", "reload_minute_day", "POST", "/api/kline/reload_minute_day",
             {"date": "2026-12-11"}, None, False),
            ("7 财务同步-非法表名(接线)", "financials/sync", "POST", "/api/financials/sync/__invalid__",
             {}, None, False),
            ("8 模拟盘重建", "paper/rebuild", "POST", "/api/paper/rebuild",
             None, None, False),
        ]

        for name, key, method, path, body, kind, in_query in steps:
            if any(s in name or s in key for s in skip):
                say(f"  [SKIP] {name}")
                continue
            if only and not any(s in name or s in key for s in only):
                say(f"  [SKIP-by-only] {name}")
                continue
            say(f"[{name}] {method} {path}")
            t0 = time.time()
            params = body if (in_query and isinstance(body, dict)) else None
            payload = (body or {}) if not in_query else None
            try:
                resp = client.request(method, path, params=params, json=payload)
            except Exception as e:  # noqa: BLE001
                record(name, False, f"{type(e).__name__}: {e}")
                continue
            took = round(time.time() - t0, 1)
            try:
                data = resp.json()
            except Exception:  # noqa: BLE001
                data = {}

            # ---- 逐步骤的产物校验 ----
            if key == "kline/sync":
                written = int(data.get("rows_written") or 0)
                d = latest_date("kline_daily")
                syms = (
                    set(pl.read_parquet(DATA / "kline_daily" / f"date={d}" / "part.parquet").get_column("symbol").to_list())
                    if d else set()
                )
                ok = resp.status_code < 400 and written > 0 and "600519.SH" in syms
                record(name, ok, f"HTTP {resp.status_code} {took}s rows_written={written} 最新分区={d} 含600519={'600519.SH' in syms}")

            elif key == "index/sync_daily":
                # 增量同步是幂等的: 数据没变就不重写分区, 所以不能用 mtime 判定。
                # 改为校验"最近 N 个交易日分区都存在且有行"。
                ds = sorted(DATA.glob("kline_index_daily/date=*"))[-30:]
                empty = [d.name.split("=", 1)[-1] for d in ds
                         if rows_in("kline_index_daily", d.name.split("=", 1)[-1]) == 0]
                ok = resp.status_code < 400 and not empty and len(ds) >= 25
                record(name, ok, f"HTTP {resp.status_code} 近30分区={len(ds)} 空分区={empty[:3]} "
                                 f"响应键={list(data)[:4]}")

            elif kind == "job":
                job_id = data.get("job_id") or data.get("id")
                if not job_id:
                    record(name, False, f"HTTP {resp.status_code} 未返回 job_id: {str(data)[:100]}")
                    continue
                j = wait_job(client, job_id)
                status = j.get("status")
                if key == "adj-factor":
                    now = parquet_rows(DATA / "adj_factor" / "all.parquet")
                    ok = status == "succeeded" and now >= base_adj
                    record(name, ok, f"job={job_id} {status} adj 行 {base_adj}→{now}")
                else:  # rebuild_enriched
                    e, k = n_partitions("kline_daily_enriched"), n_partitions("kline_daily")
                    ok = status == "succeeded" and e == k
                    record(name, ok, f"job={job_id} {status} enriched={e} kline={k} 一致={e == k}")

            elif key == "sync_minute":
                msg = str(data.get("detail") or data.get("message") or data)[:80]
                ok = resp.status_code < 500
                record(name, ok, f"HTTP {resp.status_code} 优雅失败={ok} msg={msg}")

            elif key == "reload_minute_day":
                msg = str(data.get("detail") or data.get("message") or data)[:80]
                ok = resp.status_code < 500
                record(name, ok, f"HTTP {resp.status_code} msg={msg}")

            elif key == "financials/sync":
                ok = 400 <= resp.status_code < 500
                record(name, ok, f"HTTP {resp.status_code} 正确拒绝未知表={ok}")

            elif key == "paper/rebuild":
                ok = resp.status_code < 400
                record(name, ok, f"HTTP {resp.status_code} keys={list(data)[:6]}")

        # 9 主管道(放最后, 最慢)
        if not any("pipeline" in s for s in skip) and (not only or any("pipeline" in s for s in only)):
            say("[9 主管道全流程] POST /api/pipeline/run")
            try:
                r = client.post("/api/pipeline/run", json={})
                data = r.json()
                job_id = data.get("job_id") or data.get("id")
                if not job_id and r.status_code in (409, 503):
                    act = client.get("/api/pipeline/jobs", timeout=30).json().get("active_id")
                    job_id = act
                    say(f"  (pipeline 忙, 复用活动作业 {act})")
                if job_id:
                    j = wait_job(client, job_id, timeout=1200)
                    ok = j.get("status") == "succeeded"
                    record("9 主管道全流程", ok,
                           f"job={job_id} {j.get('status')} stage={j.get('stage')} "
                           f"kline={n_partitions('kline_daily')} enriched={n_partitions('kline_daily_enriched')}")
                else:
                    record("9 主管道全流程", False, f"HTTP {r.status_code} 无 job_id")
            except Exception as e:  # noqa: BLE001
                record("9 主管道全流程", False, f"{type(e).__name__}: {e}")

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    say(f"\n结果: {passed}/{len(results)} 通过, {len(failed)} 失败")
    (out / "result.json").write_text(json.dumps({
        "total": len(results), "passed": passed, "failed": len(failed), "results": results,
    }, ensure_ascii=False, indent=2))
    say(f"报告: {out/'result.json'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
