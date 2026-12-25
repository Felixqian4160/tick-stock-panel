#!/usr/bin/env python3
"""R20：在 TSP 上跑 PIT trunc 定稿（与 R12 trunc 同口径，只换打分矩阵）。

用法: ../backend/.venv/bin/python scripts/r20_tsp_run.py
产物: out/r20_tsp_pit_trunc.json（完整响应）+ out/r20_tsp_pit_trunc_metrics.json（摘要）
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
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
    "strategy_id": "custom_hb_r20_pit_trunc",
}


def main() -> int:
    dst = OUT / "r20_tsp_pit_trunc.json"
    if dst.exists() and dst.stat().st_size > 1000:
        print("skip (exists)", dst)
        return 0
    req = urllib.request.Request(f"{BASE}/api/backtest/strategy/run",
                                 data=json.dumps(COMMON).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            code, payload = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, payload = e.code, e.read()
    print("HTTP", code, len(payload))
    if code != 200:
        print(payload[:2000])
        return 1
    d = json.loads(payload)
    dst.write_text(payload.decode(), encoding="utf-8")
    st = d.get("stats") or {}
    keys = ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades",
            "avg_exposure", "win_rate", "profit_factor")
    m = {k: st.get(k) for k in keys}
    print(json.dumps(m, ensure_ascii=False))
    (OUT / "r20_tsp_pit_trunc_metrics.json").write_text(
        json.dumps({"strategy_id": COMMON["strategy_id"], "interval": [START, END],
                    "stats": st}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
