#!/usr/bin/env python3
"""通用 LxK12 年度池 → TSP 真实引擎回测 (2024-2026)。

用法: python scripts/run_lk12_tsp_backtest.py --pools-file <json> --tag L3
执行合同: 813 池 / max 20 仓 / 20 日调仓 / 0.95 仓位 / open_t+1 /
佣金 3bp / 印花税 0.1% / 初始 1000 万。
产物: data/research/multiperiod_funnel_20261121/{tag}_tsp_backtest/
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
API = "http://127.0.0.1:3018/api/backtest/strategy/run"

ap = argparse.ArgumentParser()
ap.add_argument("--pools-file", required=True)
ap.add_argument("--tag", required=True)
ap.add_argument("--max-positions", type=int, default=20, help="最大持仓数 (默认20)")
ap.add_argument("--holding-days", type=int, default=20, help="固定持有期顶层字段 (默认20)")
ap.add_argument("--max-hold-days", type=int, default=None, help="overrides.max_hold_days (默认=holding-days; legacy 是 40 且顶层 holding_days=20)")
ap.add_argument("--max-exposure", type=float, default=0.95, help="max_exposure_pct (仓位上限, 默认0.95; P2 风控扫描用)")
ap.add_argument("--save-nav", action="store_true", help="保存 equity/drawdown/benchmark 曲线到 {tag}_tsp_backtest/nav_YYYY.json")
ap.add_argument("--start-year", type=int, default=2015, help="起始年份 (默认2015; B2 起始日稳健性用)")
ap.add_argument("--start-m-d", type=str, default="01-01", help="起始月-日 (默认01-01; B2 2015-07-01 用)")
ap.add_argument("--end-year", type=int, default=2026, help="结束年份 (含, 默认2026; OOS 2027/2028 用)")
ap.add_argument("--regime-states", type=str, default=None,
                help="逗号分隔的允许状态 e.g. strong,lean_strong,range (T1 regime 过滤; 不传=不过滤)")
ap.add_argument("--regime-min-score", type=float, default=None,
                help="regime min_score 门槛 (可选, 与 --regime-states 并用)")
ap.add_argument("--position-policy", type=str, default=None,
                help="仓位策略 id (Z-B1 档1/2 用; 不传=equal)")
ap.add_argument("--position-policy-params", type=str, default=None,
                help="JSON 字符串, 覆盖策略参数 e.g. '{\"dd_trigger\": -0.15}'")
ap.add_argument("--score-min", type=float, default=None,
                help="选股掩码: 排除 score < 该值 (Z-B3 过滤bottom 用; score 刻度 0-100)")
ap.add_argument("--score-max", type=float, default=None,
                help="选股掩码上界: 排除 score > 该值 (AF1 候选带 用; score 刻度 0-100)")
args = ap.parse_args()

OUT = PROJ / "data/research/multiperiod_funnel_20261121" / f"{args.tag}_tsp_backtest"
OUT.mkdir(parents=True, exist_ok=True)

symbols = json.loads((PROJ / "data/universe_813.json").read_text())
pools = json.load(open(PROJ / args.pools_file))

base = {
    "strategy_id": "custom_factor_score_pool19",
    "symbols": symbols,
    "fees_pct": 0.0003,
    "stamp_tax_pct": 0.001,
    "slippage_bps": 0.0,
    "max_positions": args.max_positions,
    "max_exposure_pct": args.max_exposure,
    "matching": "open_t+1",
    "entry_fill": "open_t+1",
    "exit_fill": "open_t+1",
    "mode": "position",
    "holding_days": args.holding_days,
    "initial_capital": 10000000.0,
}
if args.position_policy:
    base["position_sizing"] = "policy"
    base["position_policy"] = args.position_policy
    if args.position_policy_params:
        base["position_policy_params"] = json.loads(args.position_policy_params)
    print(f"[Z-B1] position_policy = {args.position_policy} params={args.position_policy_params}", flush=True)
score_max_override = None
if args.score_max is not None:
    score_max_override = args.score_max
    print(f"[AF1] score_max = {args.score_max} (via overrides)", flush=True)
score_min_override = None
if args.score_min is not None:
    # 引擎从 overrides 读 score_min（strategy.py:1419 overrides.get("score_min")），
    # 写 base 是无效的 —— 会导致 bot10/bot30 结果完全相同（已实证）。
    score_min_override = args.score_min
    print(f"[Z-B3] score_min = {args.score_min} (via overrides)", flush=True)

# overrides.max_hold_days = 用户指定; 默认 = holding_days
# legacy 组合: --holding-days 20 --max-hold-days 40 (顶层20 + override40)
max_hold_days = args.max_hold_days if args.max_hold_days is not None else args.holding_days

# T1: regime 过滤（原生 regime_filter 掩码，T-1 对齐，不改引擎）
if args.regime_states:
    rf = {"states": [s.strip() for s in args.regime_states.split(",") if s.strip()]}
    if args.regime_min_score is not None:
        rf["min_score"] = args.regime_min_score
    base["regime_filter"] = rf
    print(f"[T1] regime_filter = {rf}", flush=True)

# 兼容嵌套格式 {L3: {year: pool}} or 平铺 {year: pool}
nested = any(k.startswith("L") for k in pools)
if nested:
    # tag 可为 L3 / OPT_L3 / CAUSAL_L3 / L6_MH21 等, 从中提取 L<回看月份>
    m = __import__("re").search(r"L([0-9]+)", args.tag)
    tag_key = args.tag if args.tag in pools else (f"L{m.group(1)}" if m else args.tag)
    use_year_pools = pools.get(tag_key, pools.get(args.tag, {}))
else:
    use_year_pools = pools

summary = []
for y in range(args.start_year, args.end_year + 1):
    pool = use_year_pools.get(str(y))
    if not pool or len(pool) < 5:
        print(f"{y}: 池不够 {len(pool) if pool else 0}", flush=True)
        continue
    body = dict(base)
    body["start"] = f"{y}-{args.start_m_d if y == args.start_year else '01-01'}"
    body["end"] = f"{y}-12-31"
    body["overrides"] = {
        "scoring": {f: 1.0 for f in pool},
        "scoring_replace": True,
        "max_hold_days": max_hold_days,
        "scoring_directions": dict(pool),
        "basic_filter": {"price_min": 3, "price_max": 300, "amount_min": 1.0e8,
                         "exclude_st": True, "exclude_new_days": 30,
                         "boards": ["沪主板", "深主板", "创业板", "科创板"]},
    }
    if score_min_override is not None:
        body["overrides"]["score_min"] = score_min_override
    if score_max_override is not None:
        body["overrides"]["score_max"] = score_max_override
    bp = OUT / f"body_{args.tag}_{y}.json"
    bp.write_text(json.dumps(body, ensure_ascii=False))

    t0 = time.time()
    r = subprocess.run(["curl", "-s", "-m", "850", "-X", "POST", API,
                        "-H", "Content-Type: application/json", "-d", f"@{bp}"],
                       capture_output=True, text=True, timeout=880)
    try:
        resp = json.loads(r.stdout)
    except Exception:
        print(f"{y}: 解析失败 {r.stdout[:200]}", flush=True)
        continue
    if args.save_nav:
        nav_out = OUT / f"nav_{y}.json"
        nav_out.write_text(json.dumps({
            "year": y, "tag": args.tag,
            "equity_curve": resp.get("equity_curve", []),
            "drawdown_curve": resp.get("drawdown_curve", []),
            "benchmark_curve": resp.get("benchmark_curve", []),
            "trades": resp.get("trades", []),
        }, ensure_ascii=False))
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

json.dump({"tag": args.tag, "summary": summary},
          open(OUT / "summary.json", "w"), ensure_ascii=False, indent=1)
print("DONE", flush=True)