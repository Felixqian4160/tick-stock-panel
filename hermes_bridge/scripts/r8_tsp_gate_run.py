"""R8 Phase 2.2/2.3：把 hb_r7_gate 双闸门接进 TSP 原生回测，并与无闸门对照。

三种口径（同一区间、同一成本、同一宇宙清单，唯一差异是闸门怎么表达）：

  A  --variant nogate  ：策略 custom_hb_r7_nogate（无闸门，暴露≈1）
  B  --variant trunc   ：策略 custom_hb_r7_full（闸门用「候选数截断」表达，R7 既有实现）
  C  --variant extgate ：策略 custom_hb_r7_nogate + entry_filters(hb_r7_gate.allow == "y")

C 是本轮新增的 TSP 原生闸门通道：market_pass 按 calendar().previous_date 取 T-1 的 allow，
   gate>=0.999 才放行新买入（0.3 档不开新仓 —— 保守近似，报告如实标注）。

产物：out/r8_tsp_<variant>.json（n_trades 一律放在 stats 下）
用法：../backend/.venv/bin/python scripts/r8_tsp_gate_run.py --variant extgate
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
BASE = "http://127.0.0.1:3018"

STRATEGY = {"nogate": "custom_hb_r7_nogate",
            "trunc": "custom_hb_r7_full",
            "extgate": "custom_hb_r7_nogate"}

ENTRY_FILTERS = {
    "market": [{"table_id": "hb_r7_gate", "field": "allow", "op": "==", "value": "y"}],
    "stocks": [],
}

STAT_KEYS = ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades",
             "avg_exposure", "win_rate", "profit_factor", "avg_holding_days",
             "total_return", "final_equity")


def call(path: str, body: dict, timeout: int = 3000) -> dict:
    req = urllib.request.Request(
        BASE + path, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=sorted(STRATEGY), default="extgate")
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2026-12-11")
    a = ap.parse_args()

    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    body = {
        "strategy_id": STRATEGY[a.variant], "start": a.start, "end": a.end, "symbols": syms,
        "fees_pct": 0.0002, "slippage_bps": 5.0,
        "max_positions": 50, "initial_capital": 1_000_000.0,
        "asset_type": "stock", "mode": "position", "holding_days": 20,
        "matching": "open_t+1", "force": True,
    }
    if a.variant == "extgate":
        body["entry_filters"] = ENTRY_FILTERS

    try:
        res = call("/api/backtest/strategy/run", body)
    except urllib.error.HTTPError as e:
        print(f"[{a.variant}] http", e.code, e.read().decode()[:600])
        return 2

    stats = res.get("stats") or {}
    trades = res.get("trades") or []
    # 结构统一：n_trades 必须能在 stats 下读到
    stats["n_trades"] = int(stats.get("n_trades") or len(trades))

    out = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "variant": a.variant,
        "source": "TSP 原生引擎 /api/backtest/strategy/run",
        "strategy_id": STRATEGY[a.variant],
        "request": {k: v for k, v in body.items() if k != "symbols"},
        "n_symbols": len(syms),
        "error": res.get("error"),
        "run_id": res.get("run_id"),
        "stats": stats,
        "trades": trades,
    }
    p = OUT / f"r8_tsp_{a.variant}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"[{a.variant}] " + json.dumps({k: stats.get(k) for k in STAT_KEYS},
                                         ensure_ascii=False, default=float))
    print(f"[{a.variant}] trades {len(trades)} | distinct {len({t.get('symbol') for t in trades})}"
          f" | error={res.get('error')}")
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
