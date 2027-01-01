"""R8 Phase 2.0：最小探针 —— entry_filters.market 到底会不会被 TSP 求值。

设计（零新写 TSP 数据）：
  用**已有的** ext_regime_score 表（market_level=true，4114 分区，字段 regime_score），
  跑两次同一策略同一区间，只改 entry_filters 的条件：
    A 恒假：regime_score < -1e9  → 若被求值，买入信号必须被全部挡掉
    B 恒真：regime_score > -1e9  → 基准
  判定：
    A 无成交（或报「未产生买入信号」）且 B 有成交  → 通路打通，可进 2.1
    A 与 B 成交数相同                              → 未求值，退路见报告
    A、B 都报错                                    → 参数/表名错，先修请求

产物：out/r8_probe_entry_filter.json
用法：../backend/.venv/bin/python scripts/r8_probe_entry_filter.py
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
BASE = "http://127.0.0.1:3018"
SID = "custom_hb_r7_full"
START, END = "2026-01-01", "2026-12-11"

COND_FALSE = {"table_id": "ext_regime_score", "field": "regime_score",
              "op": "<", "value": "-1e9"}
COND_TRUE = {"table_id": "ext_regime_score", "field": "regime_score",
             "op": ">", "value": "-1e9"}


def call(path: str, body: dict, timeout: int = 2400) -> dict:
    req = urllib.request.Request(
        BASE + path, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def run_one(cond: dict) -> dict:
    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    body = {
        "strategy_id": SID, "start": START, "end": END, "symbols": syms,
        "fees_pct": 0.0002, "slippage_bps": 5.0,
        "max_positions": 50, "initial_capital": 1_000_000.0,
        "asset_type": "stock", "mode": "position", "holding_days": 20,
        "matching": "open_t+1",
        "entry_filters": {"market": [cond], "stocks": []},
        "force": True,
    }
    try:
        res = call("/api/backtest/strategy/run", body)
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "detail": e.read().decode()[:800]}
    except Exception as exc:                                  # noqa: BLE001
        return {"exception": repr(exc)[:400]}
    stats = res.get("stats") or {}
    return {"error": res.get("error"), "n_trades": stats.get("n_trades"),
            "annual_return": stats.get("annual_return"),
            "max_drawdown": stats.get("max_drawdown"),
            "avg_exposure": stats.get("avg_exposure"),
            "stats_keys": sorted(stats.keys())}


def main() -> int:
    a = run_one(COND_FALSE)
    print("[A 恒假]", json.dumps(a, ensure_ascii=False, default=float)[:300], flush=True)
    b = run_one(COND_TRUE)
    print("[B 恒真]", json.dumps(b, ensure_ascii=False, default=float)[:300], flush=True)

    na = a.get("n_trades")
    nb = b.get("n_trades")
    err_a = a.get("error") or a.get("http_error")
    if nb and (na == 0 or na is None) and err_a:
        verdict = "通路打通：恒假条件挡掉全部买入"
    elif na == nb and nb:
        verdict = "未求值：恒假与恒真成交数相同，entry_filters 未生效"
    elif not nb:
        verdict = "基准无成交，探针无效（先检查策略/区间）"
    else:
        verdict = "无法判定"

    out = {"generated_at": datetime.now(UTC).astimezone().isoformat(),
           "range": [START, END], "strategy_id": SID,
           "cond_false": COND_FALSE, "cond_true": COND_TRUE,
           "probe_false": a, "probe_true": b, "verdict": verdict}
    (OUT / "r8_probe_entry_filter.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"[判定] {verdict}")
    print(f"[out] {OUT / 'r8_probe_entry_filter.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
