#!/usr/bin/env python3
"""Stage 4 — 把信号 JSON 注册进 TSP（写文件不会刷新模块级缓存）。

用法: python -m dynic.stage4_register --cfg w60_K15L250_o0
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJ = Path(__file__).resolve().parents[2]
API = "http://localhost:3018/api/custom-signals"


def log(m: str) -> None:
    print(m, flush=True)


def run(cfg: str) -> int:
    sig_dir = PROJ / "data/user_data/custom_signals"
    files = sorted(sig_dir.glob(f"{cfg.lower()}_rank_*.json"))
    if not files:
        log(f"[stage4] 没有匹配 {cfg}_rank_*.json")
        return 2
    bad = 0
    for p in files:
        req = urllib.request.Request(API, data=p.read_bytes(),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                log(f"  {p.stem}: HTTP {r.status}")
        except urllib.error.HTTPError as e:
            bad += 1
            log(f"  {p.stem}: HTTP {e.code} {e.read()[:200]!r}")
        except Exception as e:  # noqa: BLE001
            bad += 1
            log(f"  {p.stem}: ERR {e}")
    log(f"[stage4] {len(files) - bad}/{len(files)} 信号注册成功")
    if bad:
        return 3

    # 策略文件必须触发后端 reload 才会进注册表（注册表在引擎启动时扫描一次）。
    # 不做这一步 → 回测报 "unknown strategy: custom_xxx"。
    try:
        req = urllib.request.Request("http://localhost:3018/api/strategies/reload",
                                     data=b"{}",
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=120) as r:
            payload = json.loads(r.read())
        log(f"[stage4] 策略 reload: ok={payload.get('ok')} 共 {payload.get('count')} 个")
    except Exception as e:  # noqa: BLE001
        log(f"[stage4] 策略 reload 失败: {e}")
        return 4
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage4: 注册自定义信号")
    ap.add_argument("--cfg", required=True)
    a = ap.parse_args()
    return run(a.cfg)


if __name__ == "__main__":
    sys.exit(main())
