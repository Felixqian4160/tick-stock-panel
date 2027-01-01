import sys, os, json, time, urllib.request
from collections import Counter

sys.path.insert(0, "src")
os.environ["TSP_SCOPES"] = "read:market,read:analysis,run:backtest"
from tsp_mcp_server import server

BASE = "http://127.0.0.1:3018"

print("=== 1. get_regime_history ===")
rows = json.loads(server.get_regime_history("2022-01-01", "2022-03-01"))
rows = rows if isinstance(rows, list) else rows.get("rows", [])
print("rows:", len(rows), "phase:", dict(Counter(x.get("phase") for x in rows)))

print("=== 2. run_strategy_backtest (stable15, 2022) ===")
symbols = json.load(open("/tmp/pool813.json"))
ov = json.load(open("/media/felix/f/quant/tsp/tick-stock-panel/data/research/multiperiod_funnel_20261121/P3_ov_stable15.json"))
out = server.run_strategy_backtest(
    strategy_id="custom_factor_score_pool19",
    start="2022-01-01", end="2022-12-31",
    symbols=symbols, max_positions=20, max_exposure_pct=0.95,
    holding_days=20, initial_capital=10000000, overrides=ov,
)
r = json.loads(out)
if "error" in r or "detail" in r:
    print("ERROR:", str(r)[:200]); raise SystemExit(1)
run_id = r.get("run_id")
print("run_id:", run_id)

with urllib.request.urlopen(f"{BASE}/api/backtest/strategy/runs/{run_id}/evidence", timeout=60) as resp:
    ev = json.loads(resp.read())
rs = ev.get("result_summary", {})
print("\n=== stable15 2022 结果 (result_summary) ===")
print(f"total_return {rs.get('total_return',0)*100:+.2f}%  annual {rs.get('annual_return',0)*100:+.2f}%  "
      f"MDD {rs.get('max_drawdown',0)*100:.2f}%  sharpe {rs.get('sharpe',0):.2f}  "
      f"trades {rs.get('n_trades',0)}  win {rs.get('win_rate',0)*100:.2f}%")
print("revision:", str(ev.get("data",{}).get("revisions",{}).get("stock", ev.get("data",{}).get("revision","?")))[:56])
print("⚠️ 显式传参对照: 之前 stable15 2022 = -5.4%/-32.0%/-0.08 (initial 1000万) → 若此不同则说明 initial_capital/费率影响")
