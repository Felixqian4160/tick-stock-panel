#!/usr/bin/env python3
"""把某个 cfg 的全部信号 JSON 注册进 TSP（写文件不会刷新模块级缓存）。"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
SIG = PROJ / "data/user_data/custom_signals"


def main() -> int:
    cfg = sys.argv[1] if len(sys.argv) > 1 else "w60_k15l250_o0"
    files = sorted(SIG.glob(f"{cfg}_rank_*.json"))
    if not files:
        print(f"没有匹配 {cfg}_rank_*.json")
        return 1
    for p in files:
        body = p.read_bytes()
        req = urllib.request.Request(
            "http://localhost:3018/api/custom-signals",
            data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"  {p.stem}: HTTP {r.status}")
        except urllib.error.HTTPError as e:
            print(f"  {p.stem}: HTTP {e.code} {e.read()[:200]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
