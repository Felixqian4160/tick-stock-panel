#!/usr/bin/env python
"""R21 — 每日选股排名（带「等管道空闲 + 重试」守卫）。

为什么需要：
  systemd timer `tsp-daily-picks.timer` 在 15:45 触发，但 15:35 启动的盘后主管道
  实测要跑约 12 分钟（repair_daily 实测 707s）。两者重叠时
  `POST /api/screener/run_preset` 返回 **HTTP 409 Conflict**（管道锁），
  2026-12-22 15:45 实测就是这个原因失败，CSV 没生成。

本脚本做的是：轮询 `/api/pipeline/jobs` 等到没有 running 的 job，再调 TSP 原生的
`scripts/daily_picks.py`（不做任何业务重写，只加时序守卫）。仍然 409 则指数退避重试。

用法（在 hermes_bridge 目录）：
  ../backend/.venv/bin/python scripts/r21_daily_picks.py --top 60 \
      --csv /media/felix/f/quant/tsp/evidence/tsp_daily_ranking_auto/picks_$(date +%F).csv
  ../backend/.venv/bin/python scripts/r21_daily_picks.py --check     # 只看管道是否空闲

退出码：0 成功 / 5 管道长时间不空闲 / 6 重试耗尽仍 409 / 其他=TSP 脚本退出码
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out"
API = "http://127.0.0.1:3018"
PICKS = PROJECT / "scripts" / "daily_picks.py"


def _get(path: str, timeout: int = 15):
    req = urllib.request.Request(API + path, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def running_jobs() -> list[dict]:
    """返回当前 running 状态的 pipeline job 列表。"""
    try:
        d = _get("/api/pipeline/jobs")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []
    items = d.get("jobs") or d.get("items") or []
    return [j for j in items if str(j.get("status", "")).lower() in ("running", "pending")]


def wait_idle(max_wait_s: int = 3600, poll: int = 30, verbose: bool = True) -> bool:
    """等到没有 running 的 pipeline job。返回 True=空闲。"""
    t0 = time.time()
    while True:
        jobs = running_jobs()
        if not jobs:
            if verbose:
                print(f"[gate] 管道空闲（等待 {int(time.time() - t0)}s）", flush=True)
            return True
        if verbose:
            ids = ",".join(str(j.get("id"))[:8] for j in jobs[:3])
            print(f"[gate] 管道运行中 {ids} … 已等 {int(time.time() - t0)}s", flush=True)
        if time.time() - t0 > max_wait_s:
            return False
        time.sleep(poll)


def run_picks(top: int, csv: str | None, as_of: str | None) -> int:
    cmd = [sys.executable, str(PICKS), "--top", str(top)]
    if csv:
        cmd += ["--csv", csv]
    if as_of:
        cmd.append(as_of)
    r = subprocess.run(cmd, cwd=str(PROJECT), capture_output=True, text=True, check=False)
    if r.stdout.strip():
        print(r.stdout.strip()[-1500:])
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        print(f"[picks] 退出码 {r.returncode}: {err[-800:]}", file=sys.stderr)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--csv")
    ap.add_argument("--as-of", dest="as_of")
    ap.add_argument("--check", action="store_true", help="只看管道是否空闲")
    ap.add_argument("--max-wait", type=int, default=3600)
    ap.add_argument("--retries", type=int, default=4, help="409 重试次数")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    if a.check:
        jobs = running_jobs()
        print(json.dumps({"running": [j.get("id") for j in jobs], "idle": not jobs},
                         ensure_ascii=False))
        return 0 if not jobs else 1

    if not wait_idle(max_wait_s=a.max_wait):
        print("[abort] 管道长时间不空闲", file=sys.stderr)
        return 5

    delay = 60
    for attempt in range(1, a.retries + 1):
        rc = run_picks(a.top, a.csv, a.as_of)
        if rc == 0:
            print(f"[ok] 排名已生成（第 {attempt} 次尝试）")
            return 0
        # daily_picks.py 把 HTTP 错误抛成非 0；409 时再等一轮
        if not wait_idle(max_wait_s=1800, poll=30):
            return 5
        print(f"[retry] 第 {attempt} 次失败，等 {delay}s 后重试", file=sys.stderr)
        time.sleep(delay)
        delay = min(delay * 2, 600)
    print("[abort] 重试耗尽", file=sys.stderr)
    return 6


if __name__ == "__main__":
    raise SystemExit(main())
