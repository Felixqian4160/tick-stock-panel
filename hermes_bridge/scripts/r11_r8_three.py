#!/usr/bin/env python3
"""R11 P2：按 symbols=1337 面板口径重跑 R8 三口径（冻结口径，不得省略）。

背景（R10 发现）：不传 symbols 时引擎装全市场，策略 filter_history 用全市场算
breadth/momentum 闸门 → 结论整体偏移（full 652 笔/19.00% → 677 笔/12.35%）。
R8 的三口径表（687 / 331 / 107 笔）是**不传 symbols** 的产物，必须重跑。

三口径（同一区间 2025-01-01~2026-12-11，成本 0.0014 往返，max_positions=50，等权）：
  nogate   custom_hb_r7_nogate，无闸门
  trunc    custom_hb_r7_full，filter_history 内 round(gate*50) 截断
  extgate  custom_hb_r7_nogate + entry_filters: hb_r7_gate.allow == "y"

用法: ../backend/.venv/bin/python scripts/r11_r8_three.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out" / "r11_r8three"
BASE = "http://127.0.0.1:3018"
SYMS = json.loads(Path("/tmp/r8_symbols.json").read_text())
START, END = "2025-01-01", "2026-12-11"

COMMON = {
    "start": START, "end": END,
    "fees_pct": 0.0002, "slippage_bps": 5.0,
    "max_positions": 50, "initial_capital": 1000000.0,
    "asset_type": "stock", "mode": "position",
    "holding_days": 20, "matching": "open_t+1",
    "symbols": SYMS, "force": True,
}

CASES = {
    "nogate": {"strategy_id": "custom_hb_r7_nogate"},
    "trunc": {"strategy_id": "custom_hb_r7_full"},
    "extgate": {"strategy_id": "custom_hb_r7_nogate",
                "entry_filters": {"market": [{"table_id": "hb_r7_gate", "field": "allow",
                                              "op": "==", "value": "y"}],
                                  "stocks": []}},
}


def wait_ready(timeout: float = 300.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=3) as r:
                if r.status == 200:
                    time.sleep(2)
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(3)
    raise RuntimeError("backend 未就绪")


def run(tag: str, extra: dict) -> dict | None:
    f = OUT / f"{tag}.json"
    if f.exists() and f.stat().st_size > 0:
        print(f"skip {tag}")
        return json.loads(f.read_text(encoding="utf-8"))
    wait_ready()
    body = {**COMMON, **extra}
    req = urllib.request.Request(f"{BASE}/api/backtest/strategy/run",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=1800) as r:
            code, payload = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, payload = e.code, e.read()
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"{tag} EXC {e}")
        return None
    if code != 200:
        print(f"{tag} http={code} {payload[:300]!r}")
        return None
    f.write_bytes(payload)
    d = json.loads(payload)
    s = d.get("stats") or {}
    print(tag, {k: round(s[k], 4) for k in
                ("annual_return", "max_drawdown", "sharpe", "calmar",
                 "n_trades", "avg_exposure", "win_rate", "profit_factor")
                if s.get(k) is not None})
    return d


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    got = {}
    for tag, extra in CASES.items():
        d = run(tag, extra)
        if d:
            got[tag] = d.get("stats") or {}
    if len(got) == 3:
        ng = got["nogate"].get("n_trades") or 0
        ex = got["extgate"].get("n_trades") or 0
        verdict = {
            "gate_takes_effect": bool(ng and ex < 0.9 * ng),
            "nogate_trades": ng, "extgate_trades": ex,
            "trunc_trades": got["trunc"].get("n_trades"),
            "trunc_exposure": got["trunc"].get("avg_exposure"),
            "extgate_exposure": got["extgate"].get("avg_exposure"),
            "symbols_count": len(SYMS),
        }
        (OUT / "verdict.json").write_text(
            json.dumps(verdict, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
        print("VERDICT", verdict)
    print("R8THREE_DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
