#!/usr/bin/env python3
"""L12K12 年度池 → TSP 真实引擎回测 (2024-2026), 与现网 L24K12 dynamic_k12 对比。

执行合同同现网: 813 池 / max 20 仓 / 20 日调仓 / 0.95 仓位 / open_t+1 /
佣金 3bp / 印花税 0.1% / 初始 1000 万。
产物: data/research/multiperiod_funnel_20261121/l12k12_tsp_backtest/
"""
import json
import subprocess
import time
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
OUT = PROJ / "data/research/multiperiod_funnel_20261121/l24k12_tsp_backtest"
API = "http://127.0.0.1:3018/api/backtest/strategy/run"

# 813 池
symbols = json.loads((PROJ / "data/universe_813.json").read_text())
pools = json.load(open(PROJ / "data/research/multiperiod_funnel_20261121/l24k12_year_pools.json"))

base = {
    "strategy_id": "custom_factor_score_pool19",
    "symbols": symbols,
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
}

summary = []
nav_frames = []
for y in [2024, 2025, 2026]:
    pool = pools.get(str(y))
    if not pool or len(pool) < 5:
        print(f"{y}: 池不够 {len(pool) if pool else 0}", flush=True)
        continue
    body = dict(base)
    body["strategy_id"] = "custom_factor_score_pool19"
    body["start"] = f"{y}-01-01"
    body["end"] = f"{y}-12-31"
    body["overrides"] = {
        "scoring": {f: 1.0 for f in pool},
        "scoring_replace": True,
        "max_hold_days": 40,
        "scoring_directions": dict(pool),
    }
    ov = dict(body["overrides"])
    ov["basic_filter"] = {"price_min": 3, "price_max": 300, "amount_min": 1.0e8,
                          "exclude_st": True, "exclude_new_days": 30,
                          "boards": ["沪主板", "深主板", "创业板", "科创板"]}
    body["overrides"] = ov

    bp = OUT / f"body_l12k12_{y}.json"
    OUT.mkdir(parents=True, exist_ok=True)
    bp.write_text(json.dumps(body, ensure_ascii=False))

    t0 = time.time()
    cmd = ["curl", "-s", "-m", "900", "-X", "POST", API,
           "-H", "Content-Type: application/json", "-d", f"@{bp}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=920)
    try:
        resp = json.loads(r.stdout)
    except Exception:
        print(f"{y}: 解析失败 {r.stdout[:200]}", flush=True)
        continue
    s = resp.get("stats")
    if s is None:
        print(f"{y}: 无 stats {str(resp)[:160]}", flush=True)
        summary.append({"year": y, "error": str(resp)[:160]})
        continue
    rec = {
        "year": y,
        "n_factors": len(pool),
        "total_pct": round(s["total_return"] * 100, 2),
        "ann_pct": round(s["annual_return"] * 100, 2),
        "mdd_pct": round(s["max_drawdown"] * 100, 2),
        "sharpe": round(s["sharpe"], 3),
        "calmar": round(s["calmar"], 3),
        "win_pct": round(s["win_rate"] * 100, 1) if "win_rate" in s else None,
        "pf": round(s["profit_factor"], 2) if "profit_factor" in s else None,
        "n_trades": s.get("n_trades"),
        "elapsed_s": round(time.time() - t0, 1),
    }
    summary.append(rec)
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    ec = resp.get("equity_curve")
    if isinstance(ec, list) and ec:
        nav_frames.append({"year": y, "curve": ec})

json.dump({"summary": summary},
          open(OUT / "summary.json", "w"), ensure_ascii=False, indent=1)
json.dump(nav_frames, open(OUT / "nav_curves.json", "w"), ensure_ascii=False)
print("DONE", flush=True)