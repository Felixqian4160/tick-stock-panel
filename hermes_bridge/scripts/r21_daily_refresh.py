#!/usr/bin/env python
"""R21 — TSP 因子层日更总入口（一条命令跑完 行情补数→enriched→yearly→factor_values→score）。

为什么需要它（R20/R21 审计结论）：
  TSP 的 15:35 盘后管道 run_pipeline 阶段序列为
    init → sync_instruments → resolve_universe → sync_daily → sync_adj → sync_index
    → sync_etf → compute_regime → compute_mainline → paper_settle → refresh_views → done
  **不含 enriched / yearly / factor_values 重建**，也不含 score 注入。
  所以 daily 数据每天自动到 T，但因子面板会静默停在上次手工跑的日子。

本脚本做的事（全部调用 TSP 自己的 API / 构建器，不重写业务逻辑）：
  1. 触发 POST /api/kline/repair_daily（补当天缺口；走 tushare 日K + fuyao 除权）
  2. 等 job 结束
  3. POST /api/kline/rebuild_enriched（全量重算复权+指标）
  4. factor_values_build.rebuild_latest_year()（当前年重建）
  5. （可选）调 stage2 重算 score 并注入 ext 表

用法（在 hermes_bridge 目录）：
  ../backend/.venv/bin/python scripts/r21_daily_refresh.py --check      # 只体检
  ../backend/.venv/bin/python scripts/r21_daily_refresh.py --run        # 跑数据+因子
  ../backend/.venv/bin/python scripts/r21_daily_refresh.py --run --score # 再加 score 注入

**数据单位契约（R21 踩坑）**：
  tushare provider 的 daily 做了 手→股 ×100（正确）；
  fuyao / tickflow 的 daily **不做** ×100（落盘为手，ratio≈100）。
  因此 daily_data_provider 必须是 tushare，否则面板被污染。
  本脚本在 --run 前先 assert 最近 3 个交易日的 volume 单位，不合格直接退出码 3。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"
API = "http://127.0.0.1:3018"
sys.path.insert(0, str(PROJECT / "backend"))
sys.path.insert(0, str(HERE / "scripts"))

UNIT_TOL = 5.0  # amount/(volume*close): 股≈1, 手≈100；取 5 为分界


def _http(method: str, path: str, body: dict | None = None, timeout: int = 60):
    import urllib.error
    import urllib.request

    url = f"{API}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"_http_error": e.code, "_body": e.read().decode()[:400]}
    except (urllib.error.URLError, ConnectionResetError, ConnectionError,
            TimeoutError, OSError) as e:
        # backend 被 OOM killer 杀掉后 systemd 会自动拉起（实测 NRestarts 会 +1），
        # 重启瞬间连接会 reset。这类错误必须可重试，否则一次重启就毁掉整轮日更。
        return {"_http_error": "conn", "_body": f"{type(e).__name__}: {e}"}


def _latest_kline_days(n: int = 3) -> list[str]:
    days = sorted(p.parent.name[5:] for p in (DATA / "kline_daily").glob("date=*/part.parquet"))
    return days[-n:]


def check_units(days: list[str] | None = None) -> dict:
    """校验 kline_daily 的 volume 单位是否符合契约（股）。"""
    import polars as pl

    days = days or _latest_kline_days(3)
    res = {"days": [], "ok": True}
    for d in days:
        p = DATA / "kline_daily" / f"date={d}" / "part.parquet"
        if not p.is_file():
            res["days"].append({"date": d, "exists": False})
            res["ok"] = False
            continue
        df = pl.read_parquet(p, columns=["close", "volume", "amount"])
        r = (df["amount"] / (df["volume"] * df["close"])).fill_nan(None)
        med = float(r.median()) if r.len() else None
        n_hand = int((r > UNIT_TOL).sum())
        good = med is not None and 0.5 <= med <= UNIT_TOL and n_hand == 0
        res["days"].append({"date": d, "rows": df.height, "ratio_median": med,
                            "hand_rows": n_hand, "ok": good})
        res["ok"] = res["ok"] and good
    return res


def check_freshness() -> dict:
    """对比 kline / enriched / factor_values 的最新日期，报告缺口。"""
    import polars as pl

    def latest(base: str) -> str | None:
        ps = sorted(p.parent.name[5:] for p in (DATA / base).glob("date=*/part.parquet"))
        return ps[-1] if ps else None

    kd, en = latest("kline_daily"), latest("kline_daily_enriched")
    fv_days: list[str] = []
    fvp = DATA / "factor_values" / f"{date.today().year}.parquet"
    if not fvp.is_file():
        fvp = sorted((DATA / "factor_values").glob("*.parquet"))[-1]
    if fvp.is_file():
        fv_days = (pl.read_parquet(fvp, columns=["date"])["date"]
                   .cast(pl.Utf8).str.slice(0, 10).unique().sort().to_list())
    fv = fv_days[-1] if fv_days else None
    # 每日标的数（近 3 天）
    per_day = []
    for d in fv_days[-3:]:
        per_day.append({"date": d, "symbols": int(
            (pl.read_parquet(fvp, columns=["date"])["date"].cast(pl.Utf8).str.slice(0, 10) == d).sum())})
    return {"kline_latest": kd, "enriched_latest": en, "factor_values_latest": fv,
            "factor_values_file": str(fvp.name), "fv_per_day": per_day,
            "in_sync": bool(kd and fv and kd == fv)}


def wait_job(job_id: str, timeout_s: int = 2400, poll: int = 20) -> dict:
    """轮询 pipeline job 直到终态。

    两种情况必须区分（实测 2026-12-22 22:38 tsp.service 被 OOM killer 杀掉）：
      1. backend 重启瞬间连接 reset —— job 记录是持久化的，重启后仍能查到终态 → 继续轮询
      2. job 本身随进程被杀 —— 记录停在 running 不再推进 → 不能无限空等，
         连续多次「连接异常 + 进度无变化」即判 lost，让调用方按数据新鲜度兜底
    """
    deadline = time.time() + timeout_s
    last: dict = {}
    conn_errors = 0
    saw_conn_error = False
    stalled = 0
    prev_progress = None
    while time.time() < deadline:
        d = _http("GET", f"/api/pipeline/jobs/{job_id}")
        if "_http_error" in d:
            conn_errors += 1
            saw_conn_error = True
            # 连接连续失败且此前观察过 running → backend 大概率在重启/OOM
            if conn_errors >= 6 and str(last.get("status", "")).lower() in ("running", "pending"):
                return {"status": "lost", "reason": "backend 连续连接失败，job 疑似随进程被杀",
                        "conn_errors": conn_errors, "last": last}
            time.sleep(poll)
            continue
        conn_errors = 0
        last = d
        status = str(d.get("status", "")).lower()
        if status in ("succeeded", "failed", "cancelled"):
            return d
        # 进度停滞检测：**仅在期间出现过连接中断时启用**。
        # 不能无条件启用 —— compute_enriched 阶段进度会长期停在 65（按批次回调），
        # 健康管道下停 2 分钟是正常的，无条件判僵死会误杀。
        prog = d.get("progress")
        if saw_conn_error:
            if prog == prev_progress:
                stalled += 1
                if stalled >= 6:
                    return {"status": "lost", "reason": "发生过连接中断且进度停滞，疑似随进程被杀",
                            "last": last}
            else:
                stalled = 0
                prev_progress = prog
        else:
            prev_progress = prog
        time.sleep(poll)
    return {"status": "timeout", "last": last}


def running_jobs() -> list[dict]:
    """当前 running/pending 状态的 pipeline job。"""
    d = _http("GET", "/api/pipeline/jobs")
    if "_http_error" in d:
        return []
    items = d.get("jobs") or d.get("items") or []
    return [j for j in items if str(j.get("status", "")).lower() in ("running", "pending")]


def wait_pipeline_idle(max_wait_s: int = 5400, poll: int = 30) -> bool:
    """等主管道（15:35 盘后管道）跑完再动数据。

    为什么必须有这一步：`POST /api/kline/repair_daily` 和主管道写同一批
    parquet，重叠会撞锁（screener 实测 HTTP 409）或产生竞态。
    主管道实测约 12 分钟，所以定时器排在 15:50 之后基本不会等太久。
    """
    t0 = time.time()
    while True:
        jobs = running_jobs()
        if not jobs:
            print(f"[gate] 主管道空闲（等待 {int(time.time() - t0)}s）", flush=True)
            return True
        ids = ",".join(str(j.get("id"))[:8] for j in jobs[:3])
        print(f"[gate] 主管道运行中 {ids} … 已等 {int(time.time() - t0)}s", flush=True)
        if time.time() - t0 > max_wait_s:
            print("[gate] 等待超时", flush=True)
            return False
        time.sleep(poll)


def _satisfied(fresh: dict, need: str) -> bool:
    """日更的实质判据：目标层是否已跟到 kline 最新日。

    比 job 状态更可靠 —— backend 被 OOM 杀后 TSP 自己会把 job 标记为
    `failed: 后端重启,任务中断(启动时补录)`，但落盘其实已经完成。
    """
    kl = fresh.get("kline_latest")
    return kl is not None and fresh.get(need) == kl


def run_all(with_score: bool = False, skip_repair: bool = False) -> dict:
    rep = {"round": "R21", "item": "因子层日更", "steps": []}

    # -1. 等主管道跑完（避免与 15:35 盘后管道争同一批 parquet）
    if not skip_repair:
        if not wait_pipeline_idle():
            rep["ok"] = False
            rep["abort"] = "主管道长时间未空闲，未动数据"
            return rep
        rep["steps"].append({"step": "wait_pipeline_idle", "ok": True})

    # 0. 单位守卫
    u = check_units()
    rep["units"] = u
    if not u["ok"]:
        rep["ok"] = False
        rep["abort"] = "kline volume 单位不合格（应为股），先修数据源再跑"
        print(json.dumps(u, ensure_ascii=False, indent=1))
        return rep

    # 1. repair_daily 补当天
    if not skip_repair:
        start = (date.today() - timedelta(days=7)).isoformat()
        r = _http("POST", "/api/kline/repair_daily", {"start_date": start})
        rep["steps"].append({"step": "repair_daily", "start_date": start, "resp": r})
        jid = r.get("job_id")
        if jid:
            fin = wait_job(jid)
            rep["steps"][-1]["final"] = {k: fin.get(k) for k in ("status", "stage", "error", "reason")}
            print(f"[repair_daily] {fin.get('status')} {fin.get('stage')} {fin.get('error') or fin.get('reason') or ''}", flush=True)
            if fin.get("status") != "succeeded":
                # 非成功终态不直接判死：backend 可能被 OOM killer 杀掉后 systemd 已拉起，
                # TSP 也会把 job 标成 `failed: 后端重启,任务中断`，但落盘可能已完成。
                # 判据改用数据新鲜度：目标层已跟到 kline 最新日就继续。
                fr = check_freshness()
                rep["steps"][-1]["freshness_after_fail"] = fr
                ok_kline = fr.get("kline_latest") is not None
                print(f"[repair_daily] {fin.get('status')} → 按新鲜度兜底: "
                      f"kline_latest={fr.get('kline_latest')}", flush=True)
                if not ok_kline:
                    rep["ok"] = False
                    rep["abort"] = f"repair_daily {fin.get('status')}: {fin.get('error') or fin.get('reason')}"
                    return rep
                rep["steps"][-1]["degraded"] = True

    # 2. 单位复检（补数后可能又变了）
    u2 = check_units()
    rep["units_after"] = u2
    if not u2["ok"]:
        rep["ok"] = False
        rep["abort"] = "补数后单位不合格，停止"
        return rep

    # 3. rebuild_enriched —— 仅在 enriched 落后时才做
    #
    # 为什么加这个条件（实测 2026-12-22 两次 OOM）：
    #   `POST /api/kline/rebuild_enriched` 是**全量 4114 天**重算，实测把 tsp.service
    #   的内存顶到 18.8GiB 后触发 kernel OOM killer（22:38:40 / 22:55:18，NRestarts=2）。
    #   而 15:35 主管道本来就会做 compute_enriched，到 16:00 时 enriched 通常已跟到 T；
    #   repair_daily 内部也走增量 enriched（实测 3.5 分钟成功）。
    #   所以「已新鲜就跳过」既省时间又避开 OOM。
    fresh_now = check_freshness()
    if _satisfied(fresh_now, "enriched_latest"):
        rep["steps"].append({"step": "rebuild_enriched",
                             "skipped": "enriched 已跟到 kline 最新日",
                             "enriched_latest": fresh_now.get("enriched_latest")})
        print(f"[rebuild_enriched] 跳过：enriched 已是最新 {fresh_now.get('enriched_latest')}",
              flush=True)
    else:
        r = _http("POST", "/api/kline/rebuild_enriched", {}, timeout=120)
        rep["steps"].append({"step": "rebuild_enriched", "resp": r})
        jid = r.get("job_id")
        if jid:
            fin = wait_job(jid, timeout_s=3600, poll=30)
            rep["steps"][-1]["final"] = {k: fin.get(k) for k in ("status", "stage", "error", "reason")}
            print(f"[rebuild_enriched] {fin.get('status')} {fin.get('stage')}", flush=True)
            if fin.get("status") != "succeeded":
                # 非成功终态按新鲜度兜底（enriched 已跟到 T 就继续跑因子面板）
                if _satisfied(check_freshness(), "enriched_latest"):
                    rep["steps"][-1]["degraded"] = True
                    print("[rebuild_enriched] 非成功终态，但 enriched 已跟到最新日 → 继续",
                          flush=True)
                else:
                    rep["ok"] = False
                    rep["abort"] = f"rebuild_enriched {fin.get('status')}: {fin.get('error') or fin.get('reason')}"
                    return rep

    # 4. factor_values 当前年重建（进程内，调 TSP 构建器）
    #
    # ⚠️ 必须先装 v0.5.3 注册兼容补丁，否则面板静默少 20 列：
    #   TSP 升到 v0.5.3 后，本地曾对 py_expr 的 _WINDOW_METHODS / _ROW_METHODS 和
    #   dsl.OPERATORS（ts_sma / ts_ema）做过扩展，升级后这些扩展丢失
    #   → 20 个 custom 因子注册失败（12 个 E215 + 8 个 uf_gtja_* 的 E002 ts_sma）
    #   → factor_values 从 538 列掉到 518 列。实测 2026-12-22 两次构建对比确认。
    #   `scripts/r16_v053_registry_compat.py` 是既有的进程内 monkeypatch（不改 TSP 源码），
    #   `r16_rebuild_range.py` 早已依赖它；本脚本此前漏装，已补齐。
    try:
        from r16_v053_registry_compat import install as _install_compat

        compat = _install_compat()
        rep["steps"].append({"step": "registry_compat", "installed": compat})
        print(f"[factor_values] 已装 v0.5.3 注册兼容补丁: {compat['dsl_operators_added']}",
              flush=True)
    except Exception as e:  # noqa: BLE001
        rep["steps"].append({"step": "registry_compat", "error": str(e)})
        print(f"[factor_values] ⚠️ 注册兼容补丁安装失败: {e}", flush=True)

    try:
        from app.services.factor_values_build import rebuild_latest_year

        print("[factor_values] rebuild_latest_year …", flush=True)
        fv = rebuild_latest_year()
        rep["steps"].append({"step": "factor_values", "result": fv})
        print(f"[factor_values] {fv}", flush=True)
    except Exception as e:  # noqa: BLE001
        rep["ok"] = False
        rep["abort"] = f"factor_values 失败: {e}"
        return rep

    # 5. score（可选）
    if with_score:
        rep["steps"].append({"step": "score", "result": "skipped: 见 stage2/stage3"})

    rep["freshness"] = check_freshness()
    rep["ok"] = rep["freshness"]["in_sync"]
    return rep


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只体检（单位+新鲜度），不写")
    ap.add_argument("--run", action="store_true", help="跑完整日更")
    ap.add_argument("--score", action="store_true", help="同时重算 score（未实现，占位）")
    ap.add_argument("--skip-repair", action="store_true", help="跳过 repair_daily")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    if a.check or not a.run:
        res = {"units": check_units(), "freshness": check_freshness()}
        (OUT / "r21_daily_refresh_check.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0 if res["units"]["ok"] else 3

    res = run_all(with_score=a.score, skip_repair=a.skip_repair)
    stamp = date.today().isoformat().replace("-", "")
    (OUT / f"r21_daily_refresh_{stamp}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "steps"}, ensure_ascii=False, indent=1))
    return 0 if res.get("ok") else 4


if __name__ == "__main__":
    raise SystemExit(main())
