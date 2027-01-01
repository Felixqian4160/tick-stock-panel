#!/usr/bin/env python
"""R22-27: TSP 引擎口径的「收益 × 回撤」帕累托前沿。

目的：goal 第 4 项要求「证明目标冲突/不可达并给出证据与帕累托前沿」。
只有两个点（M=30 vs M=330）不足以称为前沿，本脚本用**同一份分数、同一宇宙、
同一成本、同一 OOS 窗口**扫 max_positions，给出引擎口径的真实前沿。

固定项（全部来自 `R22_OOS_PREREGISTRATION.md` §1，不得改）：
  - 策略 `custom_dyn_ic_composite`（唯一打分列 ext_dyn_ic_score_score）
  - 宇宙 data/universe_813.json（813 只）
  - OOS 2025-01-02 ~ 2026-11-13（ext 表实际覆盖上界）
  - 成本 fees 0.0002 + slippage 5bps（往返 0.0014）
  - 纯多头、max_exposure_pct=1.0（无杠杆）、等权、hold 20 日
  - 本金 1 亿（1M 会因整手被拒 10 万次，暴露只剩 0.09，作废）

单变量：只改 max_positions ∈ {30, 50, 100, 200, 330, 813}

用法:
    cd /media/felix/f/quant/tsp/tick-stock-panel
    backend/.venv/bin/python hermes_bridge/scripts/r22_engine_pareto.py
输出: hermes_bridge/out/r22_engine_pareto.json
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "hermes_bridge" / "out" / "r22_engine_pareto.json"

FIXED = {
    "strategy_id": "custom_dyn_ic_composite",
    "start": "2025-01-02",
    "end": "2026-11-13",
    "mode": "position",
    "max_exposure_pct": 1.0,
    "holding_days": 20,
    "fees_pct": 0.0002,
    "slippage_bps": 5.0,
    "position_sizing": "equal",
    "asset_type": "stock",
    "price_basis": "qfq",
    "initial_capital": 100_000_000.0,
}

SWEEP = [30, 50, 100, 200, 330, 813]
URL = "http://127.0.0.1:3018/api/backtest/strategy/run?force=1"


def data_fingerprint() -> dict:
    """数据快照指纹：关键目录的 mtime + 大小摘要。

    I14 要求所有结果必须能指认快照 —— 实测 `data/instruments` 一次盘前同步
    就能让同一配置的 CAGR 变动 14.59pp，所以指纹是必需品而不是装饰。
    """
    dirs = ["data/kline_daily", "data/kline_daily_enriched", "data/adj_factor",
            "data/instruments", "data/factor_values",
            "data/ext_data/dyn_ic_score/timeseries"]
    fp = {}
    for d in dirs:
        p = REPO / d
        if not p.exists():
            fp[d] = None
            continue
        total = 0
        newest = 0.0
        for f in p.rglob("*"):
            if f.is_file():
                st = f.stat()
                total += st.st_size
                newest = max(newest, st.st_mtime)
        fp[d] = {"bytes": total, "newest_mtime": time.strftime("%Y-%m-%d %H:%M:%S",
                                                               time.localtime(newest))}
    return fp


def run_one(m: int, syms: list[str]) -> dict:
    req = {**FIXED, "symbols": syms, "max_positions": m}
    body = json.dumps(req).encode()
    r = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(r, timeout=3600) as resp:
        d = json.loads(resp.read().decode())
    s = d.get("stats") or {}
    ex = s.get("execution") or {}
    return {
        "max_positions": m,
        "run_id": d.get("run_id"),
        "elapsed_s": round(time.time() - t0, 1),
        "annual_return": s.get("annual_return"),
        "max_drawdown": s.get("max_drawdown"),
        "sharpe": s.get("sharpe"),
        "calmar": s.get("calmar"),
        "win_rate": s.get("win_rate"),
        "profit_factor": s.get("profit_factor"),
        "n_trades": s.get("n_trades"),
        "avg_holding_days": s.get("avg_holding_days"),
        "avg_exposure": s.get("avg_exposure"),
        "max_exposure": s.get("max_exposure"),
        "total_return": s.get("total_return"),
        "buy_no_slot": ex.get("buy_no_slot"),
        "buy_lot_size": ex.get("buy_lot_size"),
        "panel_rows": s.get("panel_rows"),
        "peak_rss_gib": round((s.get("worker") or {}).get("peak_rss_bytes", 0) / 1024**3, 2),
    }


def main() -> int:
    syms = json.loads((REPO / "data" / "universe_813.json").read_text())
    rows = []
    for m in SWEEP:
        try:
            row = run_one(m, syms)
        except Exception as e:  # noqa: BLE001
            row = {"max_positions": m, "error": f"{type(e).__name__}: {e}"}
        rows.append(row)
        if "error" not in row:
            print(f"  M={m:<4} 年化 {row['annual_return']:+.4f}  MDD {row['max_drawdown']:+.4f}  "
                  f"Sharpe {row['sharpe']:.3f}  Calmar {row['calmar']:.3f}  "
                  f"暴露 {row['avg_exposure']:.3f}  笔 {row['n_trades']}", flush=True)
        else:
            print(f"  M={m:<4} ERROR {row['error']}", flush=True)

    ok = [r for r in rows if "error" not in r and r.get("annual_return") is not None]
    # 帕累托：年化更高且回撤更深(更小)被支配 → 保留 (年化大, MDD 大即更浅) 的非支配点
    pareto = []
    for r in ok:
        dominated = any(
            o is not r
            and o["annual_return"] >= r["annual_return"]
            and o["max_drawdown"] >= r["max_drawdown"]
            and (o["annual_return"] > r["annual_return"] or o["max_drawdown"] > r["max_drawdown"])
            for o in ok
        )
        if not dominated:
            pareto.append(r["max_positions"])

    result = {
        "protocol": {
            "oos": [FIXED["start"], FIXED["end"]],
            "cost_round_trip": 0.0014,
            "leverage": 1.0,
            "sizing": "equal",
            "hold_days": 20,
            "initial_capital": FIXED["initial_capital"],
            "sweep": SWEEP,
            "note": "单变量扫描 max_positions；其余全部冻结；force=1 绕开结果缓存",
            "data_fingerprint": data_fingerprint(),
        },
        "rows": rows,
        "pareto_frontier_max_positions": sorted(pareto),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\n[pareto] 非支配点 max_positions = {sorted(pareto)}")
    print(f"[out] {OUT}")
    return 0 if len(ok) == len(SWEEP) else 1


if __name__ == "__main__":
    sys.exit(main())
