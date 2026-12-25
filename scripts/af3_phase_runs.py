#!/usr/bin/env python3
"""AF3: 4 相位错开 (外部脚本近似, 非引擎原生)。

每个相位错开 N 个交易日起始, 各跑一份独立 run, 最后按日收益等权组合。
合同与主基准一致: 813 池 / K13 池 / 20 仓 / 20 日调仓 / 0.95 仓位。
"""
import json
import subprocess
import sys
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
BASE = PROJ / "data/research/multiperiod_funnel_20261121"
API = "http://127.0.0.1:3018/api/backtest/strategy/run"
import os
POOL_FILE = os.environ.get("AF3_POOL", "l3_opt_thr07_k13_idio_pools_2014_2026.json")
POOLS = json.loads((BASE / POOL_FILE).read_text())
SYMBOLS = json.loads((PROJ / "data/universe_813.json").read_text())

YEAR_START, YEAR_END = 2018, 2025
# 相位错开用 holding_days 起点偏移实现: 引擎无原生相位, 用 start 日期 + 网格偏移近似
PHASE_OFFSET_DAYS = {"o0": 0, "o1": 5, "o2": 10, "o3": 15}


def run_phase(name: str, offset: int) -> dict:
    PREFIX = os.environ.get("AF3_PREFIX", "AF3")
    out = BASE / f"{PREFIX}_phase_{name}_tsp_backtest"
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for y in range(YEAR_START, YEAR_END + 1):
        pool = POOLS[str(y)]
        body = {
            "strategy_id": "custom_factor_score_pool19",
            "symbols": SYMBOLS,
            "fees_pct": 0.0003,
            "stamp_tax_pct": 0.001,
            "slippage_bps": 0.0,
            "max_positions": 20,
            "max_exposure_pct": 0.95,
            "matching": "open_t+1",
            "entry_fill": "open_t+1",
            "exit_fill": "open_t+1",
            "mode": "position",
            "holding_days": 20,
            "initial_capital": 10000000.0,
            "start": (f"{y}-01-01" if offset == 0 else f"{y}-01-{1+offset:02d}"),
            "end": f"{y}-12-31",
            "overrides": {
                "scoring": {f: 1.0 for f in pool},
                "scoring_replace": True,
                "max_hold_days": 20,
                "scoring_directions": dict(pool),
                "basic_filter": {
                    "price_min": 3, "price_max": 300, "amount_min": 1.0e8,
                    "exclude_st": True, "exclude_new_days": 30,
                    "boards": ["沪主板", "深主板", "创业板", "科创板"],
                },
            },
        }
        bp = out / f"body_{name}_{y}.json"
        bp.write_text(json.dumps(body, ensure_ascii=False))
        r = subprocess.run(
            ["curl", "-s", "-m", "850", "-X", "POST", API,
             "-H", "Content-Type: application/json", "-d", f"@{bp}"],
            capture_output=True, text=True, timeout=880,
        )
        try:
            d = json.loads(r.stdout)
        except Exception:
            print(f"{name} {y}: parse fail {r.stdout[:150]}", flush=True)
            continue
        (out / f"nav_{y}.json").write_text(json.dumps({
            "year": y, "phase": name, "offset": offset,
            "equity_curve": d.get("equity_curve", []),
            "drawdown_curve": d.get("drawdown_curve", []),
            "trades": d.get("trades", []),
        }, ensure_ascii=False))
        s = d.get("stats") or {}
        rec = {
            "year": y,
            "total_pct": round(s.get("total_return", 0) * 100, 2),
            "mdd_pct": round(s.get("max_drawdown", 0) * 100, 2),
            "sharpe": round(s.get("sharpe", 0), 3),
            "n_trades": s.get("n_trades"),
        }
        summary.append(rec)
        print(f"{name} {json.dumps(rec, ensure_ascii=False)}", flush=True)
    (out / "summary.json").write_text(
        json.dumps({"tag": f"AF3_phase_{name}", "phase": name, "offset": offset,
                    "summary": summary}, ensure_ascii=False, indent=1)
    )
    return {"phase": name, "summary": summary}


if __name__ == "__main__":
    phases = sys.argv[1:] or list(PHASE_OFFSET_DAYS)
    for name in phases:
        print(f"=== phase {name} ===", flush=True)
        run_phase(name, PHASE_OFFSET_DAYS[name])
    print("ALLDONE", flush=True)
