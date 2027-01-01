#!/usr/bin/env python3
# ruff: noqa: F841
"""R64 — ㉙ 真实 failover 故障演练（隔离实例；不碰生产凭证/生产数据）。

为什么是隔离实例：TSP 的插件可用性判据是「凭据在不在」（`availability()` 只看
`get_api_key()`）。要让首选源**真的**不可用（不是 monkeypatch），就得让该实例拿不到
tushare 凭证 —— 生产实例动凭证要备份 secrets.json，而 CipherVault 守卫不允许读取/复制
密钥文件。因此改用**第二个后端实例**：独立 DATA_DIR（无 secrets.json）+ 环境变量
TUSHARE_API_KEY 置空（uvicorn 的 --env-file 用 load_dotenv(override=False)，
已导出的空值优先）→ tushare 插件真的判 unavailable，fuyao 仍可用。

流程：
  1. 建隔离 data_dir（data/* 软链，user_data 为空目录）
  2. 起 uvicorn app.main:app --port 3019（DATA_DIR=隔离目录，TUSHARE_API_KEY 空）
  3. 等 /health 200；读 /api/settings/data-sources → 记录 tushare/fuyao 状态
  4. HB_LEDGER_BASE=3019 跑 r51_datasource_ledger.py → 看 failover_events
  5. 停掉实例
  6. 写 out/r64_failover_drill.json

用法：../backend/.venv/bin/python scripts/r64_failover_drill.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
PROBE = HERE / "out" / "r64_probe_data"
PORT = 3019
BASE = f"http://127.0.0.1:{PORT}"
OUT = HERE / "out" / "r64_failover_drill.json"


def api(path: str, timeout: float = 10.0):
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=timeout) as r:
            return json.loads(r.read().decode() or "null")
    except Exception as e:  # noqa: BLE001
        return {"__error__": f"{type(e).__name__}: {e}"}


def prepare_probe_data() -> None:
    if PROBE.exists():
        shutil.rmtree(PROBE)
    PROBE.mkdir(parents=True)
    src = ROOT / "data"
    for p in src.iterdir():
        if p.name == "user_data":
            continue
        (PROBE / p.name).symlink_to(p)
    (PROBE / "user_data").mkdir()


def plugin(name: str) -> dict:
    d = api("/api/settings/data-sources") or {}
    for p in d.get("plugins") or []:
        if p.get("name") == name:
            return {k: p.get(k) for k in ("name", "available", "status", "datasets",
                                          "api_key_masked")}
    return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    # R71：两个场景
    #   default —— tushare 凭证置空，fuyao 也无凭据 → 台账 failover 落到 tickflow
    #   fuyao   —— tushare 凭证置空 + 隔离实例注入 dummy FUYAO_API_KEY（非生产密钥）
    #              → 演练「tushare → fuyao」这一跳（availability() 只看 key 非空）
    ap.add_argument("--scenario", choices=("default", "fuyao"), default="default")
    args = ap.parse_args()
    if not args.run:
        ap.error("必须显式 --run")

    prepare_probe_data()
    env = dict(os.environ)
    env["DATA_DIR"] = str(PROBE)
    env["TUSHARE_API_KEY"] = ""          # 空值：dotenv override=False 不会覆盖
    if args.scenario == "fuyao":
        # 只有在隔离实例里注入的 dummy key，不是生产凭据；用途：让 fuyao 插件可用
        env["FUYAO_API_KEY"] = "isolated-drill-dummy-key"
    else:
        env.pop("FUYAO_API_KEY", None)
    env["PYTHONPATH"] = str(ROOT / "backend")
    log = HERE / "out" / "r64_isolated_backend.log"
    py = ROOT / "backend" / ".venv" / "bin" / "python"
    cmd = [str(py), "-m", "uvicorn", "app.main:app", "--port", str(PORT),
           "--host", "127.0.0.1", "--log-level", "warning"]
    if (ROOT / ".env").is_file():
        cmd += ["--env-file", str(ROOT / ".env")]
    proc = subprocess.Popen(cmd, cwd=ROOT / "backend", env=env,
                            stdout=log.open("wb"), stderr=subprocess.STDOUT)
    try:
        healthy = False
        for _ in range(90):
            time.sleep(2)
            h = api("/health")
            if (isinstance(h, dict) and h.get("status") in ("ok", "healthy")) or (isinstance(h, dict) and "version" in h):
                healthy = True
                break
            if proc.poll() is not None:
                break
        ts = plugin("tushare")
        fy = plugin("fuyao")
        ledger = {}
        sfx = "_fuyao" if args.scenario == "fuyao" else ""
        if healthy:
            le = dict(env)
            le["HB_LEDGER_BASE"] = BASE
            le["HB_LEDGER_OUT"] = f"r64_ledger_isolated{sfx}.json"
            r = subprocess.run([sys.executable, str(HERE / "scripts" / "r51_datasource_ledger.py")],
                               cwd=HERE, env=le, capture_output=True, text=True, timeout=180)
            p = HERE / "out" / f"r64_ledger_isolated{sfx}.json"
            if p.is_file():
                ledger = json.loads(p.read_text(encoding="utf-8"))
        fo = ledger.get("failover_events") or []
        daily_fo = [e for e in fo if e.get("dataset") == "daily"]
        # 隔离实例没有生产凭据文件 → 第二候选源也不可用，failover 落到内置 tickflow。
        # 这条演练证明的是「首选源真的不可用 → 台账按权威顺序降到下一个可用源并记录」。
        fb = (daily_fo[0].get("fell_back_to") if daily_fo else None)
        # scenario=fuyao：注入 dummy FUYAO_API_KEY → 应落到 fuyao（tushare→fuyao 这一跳）
        expect_fb = (("fuyao",) if args.scenario == "fuyao" else ("fuyao", "tickflow"))
        ok = (healthy and ts.get("available") is False and bool(daily_fo)
              and daily_fo[0].get("preferred") == "tushare"
              and fb in expect_fb
              and (ledger.get("source_authority") or {}).get("daily", {}).get("chosen") == fb)
        if args.scenario == "fuyao":
            ok = ok and fy.get("available") is True
        out_p = HERE / "out" / ("r64_failover_drill_fuyao.json" if args.scenario == "fuyao"
                                else "r64_failover_drill.json")
        payload = {
            "drill": ("isolated instance: TUSHARE_API_KEY empty + FUYAO_API_KEY dummy → "
                      "tushare unavailable, fuyao available"
                      if args.scenario == "fuyao" else
                      "isolated instance: TUSHARE_API_KEY empty → tushare plugin unavailable"),
            "scenario": args.scenario,
            "port": PORT,
            "probe_data": str(PROBE),
            "healthy": healthy,
            "tushare": ts,
            "fuyao": fy,
            "failover_events": fo,
            "source_authority": ledger.get("source_authority"),
            "pass": ok,
            "note": ("隔离实例（独立 DATA_DIR，无生产凭据文件；tushare 凭证置空，"
                     "fuyao 用 dummy key 仅让插件 availability 为 True）"
                     if args.scenario == "fuyao" else
                     "隔离实例（独立 DATA_DIR，无生产凭据文件，tushare 凭证置空）；"
                     "fuyao 凭证只在生产凭据文件里（守卫不允许复制）→ 本实例 fuyao 也不可用，"
                     "daily failover 落到内置 tickflow。"),
            "limitation": ("dummy key 只验证「首选不可用 → 按权威顺序降级到 fuyao 并记录」的通路；"
                           "未验证 fuyao 真实取数（无生产凭据）。"
                           if args.scenario == "fuyao" else
                           "只演练了 daily 的首选不可用 → 降到下一个可用源（tickflow）；"
                           "tushare → fuyao 跳见 r64_failover_drill_fuyao.json"
                           "（dummy key 通路，真实取数未演练）。"),
        }
        out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: payload[k] for k in ("healthy", "tushare", "fuyao",
                                                  "failover_events", "pass")},
                         ensure_ascii=False, indent=1))
        return 0 if ok else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())