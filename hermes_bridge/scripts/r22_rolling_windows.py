#!/usr/bin/env python
"""R22-30: 滚动样本外窗口 —— 覆盖更多市场状态（goal 明确要求）。

背景：
  此前所有引擎口径结论只基于**单一** OOS 窗口 2025-01-02~2026-11-13。
  这无法回答「策略在 2022 熊市 / 2023-24 震荡里表现如何」，也无法支撑
  「扩大回测范围：更多市场状态、滚动样本外窗口」这条 goal 要求。

本脚本做的事（单变量：只改窗口；分数源/宇宙/成本/杠杆/持有期/本金全部冻结）：
  1. 把 ext 表可覆盖的 2020-04-03 ~ 2026-11-13 切成 4 个**互不重叠**的约 1.5 年窗口，
     尽量让每个窗口落在不同市场状态（普涨 / 熊市 / 震荡 / 近年）；
  2. 每个窗口用同一个配置跑一次（M=330 = 帕累托前沿点，M=813 = 另一前沿点）；
  3. 输出逐窗口指标 + 跨窗口汇总，并标注每个窗口的市场状态描述。

口径固定（同 R22_OOS_PREREGISTRATION.md §1）：
  custom_dyn_ic_composite / 813 池 / 成本 0.0014 往返 / 无杠杆 / 等权 / hold 20 /
  本金 1 亿 / price_basis qfq / force=1 / 数据快照指纹随结果记录（I14）

用法:
    cd /media/felix/f/quant/tsp/tick-stock-panel
    backend/.venv/bin/python hermes_bridge/scripts/r22_rolling_windows.py
输出: hermes_bridge/out/r22_rolling_windows.json
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "hermes_bridge" / "out" / "r22_rolling_windows.json"

FIXED = {
    "strategy_id": "custom_dyn_ic_composite",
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

# 互不重叠的窗口；regime 只作事后描述，不参与任何选择（避免变成样本外调参）
WINDOWS = [
    ("W1", "2020-04-03", "2021-09-30", "普涨段（疫后流动性宽松 + 核心资产）"),
    ("W2", "2021-10-08", "2023-03-31", "2022 熊市段（全年下跌 + 4 月/10 月急跌）"),
    ("W3", "2023-04-03", "2024-09-30", "震荡段（存量博弈 + 风格快速切换）"),
    ("W4", "2024-10-08", "2026-11-13", "近年段（含 2024-09 政策底后的两轮上涨）"),
]

M_LIST = [330, 813]          # 帕累托前沿的两个非支配点
URL = "http://127.0.0.1:3018/api/backtest/strategy/run?force=1"


def data_fingerprint() -> dict:
    """数据快照指纹（I14）：跨快照的数字不得同表比较。"""
    dirs = ["data/kline_daily", "data/kline_daily_enriched", "data/adj_factor",
            "data/instruments", "data/factor_values",
            "data/ext_data/dyn_ic_score/timeseries"]
    fp = {}
    for d in dirs:
        p = REPO / d
        if not p.exists():
            fp[d] = None
            continue
        total, newest = 0, 0.0
        for f in p.rglob("*"):
            if f.is_file():
                st = f.stat()
                total += st.st_size
                newest = max(newest, st.st_mtime)
        fp[d] = {"bytes": total,
                 "newest_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(newest))}
    return fp


def run_one(m: int, start: str, end: str, syms: list[str]) -> dict:
    req = {**FIXED, "symbols": syms, "max_positions": m, "start": start, "end": end}
    body = json.dumps(req).encode()
    r = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=3600) as resp:
            d = json.loads(resp.read().decode())
    except Exception as e:  # noqa: BLE001
        return {"max_positions": m, "start": start, "end": end,
                "error": f"{type(e).__name__}: {e}"}
    s = d.get("stats") or {}
    return {
        "max_positions": m, "start": start, "end": end,
        "run_id": d.get("run_id"), "elapsed_s": round(time.time() - t0, 1),
        "annual_return": s.get("annual_return"),
        "max_drawdown": s.get("max_drawdown"),
        "sharpe": s.get("sharpe"),
        "calmar": s.get("calmar"),
        "win_rate": s.get("win_rate"),
        "profit_factor": s.get("profit_factor"),
        "n_trades": s.get("n_trades"),
        "avg_exposure": s.get("avg_exposure"),
        "total_return": s.get("total_return"),
        "data_revisions": json.dumps(d.get("daily_data_revisions"), sort_keys=True)[:300]
        if d.get("daily_data_revisions") else None,
    }


def main() -> int:
    syms = json.loads((REPO / "data" / "universe_813.json").read_text())
    fp = data_fingerprint()
    print(f"[snapshot] instruments newest = {fp['data/instruments']['newest_mtime']}", flush=True)

    rows = []
    for m in M_LIST:
        print(f"\n=== max_positions = {m} ===", flush=True)
        for tag, start, end, regime in WINDOWS:
            r = run_one(m, start, end, syms)
            r.update({"window": tag, "regime": regime})
            rows.append(r)
            if "error" in r:
                print(f"  {tag} {start}~{end}: ERROR {r['error']}", flush=True)
            else:
                print(f"  {tag} {start}~{end}: 年化 {r['annual_return']:+.4f}  "
                      f"MDD {r['max_drawdown']:+.4f}  Sharpe {r['sharpe']:+.3f}  "
                      f"Calmar {r['calmar']:+.3f}  笔 {r['n_trades']}  "
                      f"暴露 {r['avg_exposure']:.4f}", flush=True)

    # 跨窗口汇总：只看已完成的
    summary = {}
    for m in M_LIST:
        ok = [r for r in rows if r["max_positions"] == m and "error" not in r]
        if not ok:
            continue
        n_pos = sum(1 for r in ok if (r["annual_return"] or 0) > 0)
        summary[m] = {
            "windows": len(ok),
            "positive_windows": n_pos,
            "mean_annual_return": round(sum(r["annual_return"] for r in ok) / len(ok), 6),
            "worst_max_drawdown": round(min(r["max_drawdown"] for r in ok), 6),
            "mean_calmar": round(sum(r["calmar"] for r in ok) / len(ok), 6),
        }

    result = {
        "protocol": {
            "note": "单变量：只改窗口。分数源/宇宙/成本/杠杆/持有期/本金全部冻结；force=1；"
                    "regime 列只做事后描述，不参与任何选择",
            "cost_round_trip": 0.0014, "leverage": 1.0, "sizing": "equal", "hold_days": 20,
            "initial_capital": FIXED["initial_capital"],
            "windows": [{"tag": t, "start": s, "end": e, "regime": g} for t, s, e, g in WINDOWS],
            "max_positions": M_LIST,
            "data_fingerprint": fp,
        },
        "rows": rows,
        "summary": summary,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n=== 跨窗口汇总 ===", flush=True)
    for m, s in summary.items():
        print(f"  M={m}: {s['positive_windows']}/{s['windows']} 窗口正收益, "
              f"窗口均值年化 {s['mean_annual_return']*100:+.2f}%, "
              f"最差 MDD {s['worst_max_drawdown']*100:.2f}%, "
              f"均值 Calmar {s['mean_calmar']:.3f}", flush=True)
    print(f"\n[out] {OUT}", flush=True)
    return 0 if all("error" not in r for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
