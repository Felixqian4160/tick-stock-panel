#!/usr/bin/env python
"""R22-29: 回测确定性检验（最小复现）。

背景（必须记住）：
  同一配置 `custom_dyn_ic_composite` / M=100 / OOS 2025-01-02~2026-11-13 / 本金 1 亿，
  两个脚本各跑一次，得到 **+18.58%/−19.95%** 与 **+3.99%/−31.02%**，
  笔数几乎相同（2299 vs 2300）但收益差 14.59pp。
  这违反 goal 最高原则 1（可复现性优先于一切），必须先定位，再谈收益目标。

本脚本做的事（单变量：只改「跑第几次」）：
  1. 用**完全相同的请求体**连跑 N 次（默认 3），每次带 `?force=1` 绕开结果缓存；
  2. 比较 annual_return / max_drawdown / n_trades / avg_exposure / total_return；
  3. 把每次的 run_id、elapsed、以及 evidence/daily_data_revisions 一并记录，
     便于判断差异是否来自数据版本漂移。

判定：
  - 全部字段逐位相同 → 引擎确定，之前的差异来自数据/缓存版本（可解释）
  - 有字段不同     → **引擎非确定**，必须转为回归测试（I14）

用法:
    cd /media/felix/f/quant/tsp/tick-stock-panel
    backend/.venv/bin/python hermes_bridge/scripts/r22_determinism.py
    backend/.venv/bin/python hermes_bridge/scripts/r22_determinism.py --runs 5 --start 2025-01-02 --end 2026-11-13
输出: hermes_bridge/out/r22_determinism.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "hermes_bridge" / "out" / "r22_determinism.json"

BASE = {
    "strategy_id": "custom_dyn_ic_composite",
    "mode": "position",
    "max_positions": 100,
    "max_exposure_pct": 1.0,
    "holding_days": 20,
    "fees_pct": 0.0002,
    "slippage_bps": 5.0,
    "position_sizing": "equal",
    "asset_type": "stock",
    "price_basis": "qfq",
    "initial_capital": 100_000_000.0,
    "start": "2025-01-02",
    "end": "2026-11-13",
}

KEYS = ("annual_return", "max_drawdown", "sharpe", "calmar", "win_rate", "profit_factor",
        "n_trades", "avg_holding_days", "avg_exposure", "max_exposure", "total_return",
        "final_equity", "panel_rows")


def data_fingerprint() -> dict:
    """数据快照指纹（I14）：确定性只在同一快照下才被要求。"""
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
        fp[d] = {"bytes": total,
                 "newest_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(newest))}
    return fp


def one(syms: list[str], start: str, end: str) -> dict:
    req = {**BASE, "symbols": syms, "start": start, "end": end}
    body = json.dumps(req).encode()
    # force=1：绕开结果缓存，确保每次都是真实重算
    url = "http://127.0.0.1:3018/api/backtest/strategy/run?force=1"
    r = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=3600) as resp:
            d = json.loads(resp.read().decode())
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}
    s = d.get("stats") or {}
    row = {"run_id": d.get("run_id"), "elapsed_s": round(time.time() - t0, 1)}
    for k in KEYS:
        row[k] = s.get(k)
    # 数据版本指纹：用于判断差异是否来自数据漂移
    rev = d.get("daily_data_revisions")
    row["data_revisions"] = json.dumps(rev, ensure_ascii=False, sort_keys=True)[:500] if rev else None
    ev = d.get("evidence")
    row["evidence_digest"] = json.dumps(ev, ensure_ascii=False, sort_keys=True)[:300] if ev else None
    row["matrix_shape"] = s.get("market_matrix_shape")
    row["panel_rows_stat"] = s.get("panel_rows")
    row["full_feature_fallback"] = s.get("full_feature_fallback")
    row["execution_backend"] = s.get("execution_backend")
    row["cache"] = s.get("matrix_data_cache_status")
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--start", default="2025-01-02")
    ap.add_argument("--end", default="2026-11-13")
    a = ap.parse_args()

    syms = json.loads((REPO / "data" / "universe_813.json").read_text())
    rows = []
    for i in range(a.runs):
        row = one(syms, a.start, a.end)
        rows.append(row)
        if "error" in row:
            print(f"  run{i + 1}: ERROR {row['error']}", flush=True)
        else:
            print(f"  run{i + 1}: run_id={row['run_id']} 年化 {row['annual_return']:+.4f}  "
                  f"MDD {row['max_drawdown']:+.4f}  笔 {row['n_trades']}  "
                  f"暴露 {row['avg_exposure']:.4f}  净值 {row['final_equity']}", flush=True)

    ok = [r for r in rows if "error" not in r]
    # 逐字段比较
    diff_fields = []
    if len(ok) >= 2:
        for k in KEYS:
            vals = [r.get(k) for r in ok]
            if len(set(map(str, vals))) > 1:
                diff_fields.append({"field": k, "values": vals})
    same = len(diff_fields) == 0 and len(ok) == a.runs

    result = {
        "protocol": {
            "note": "同一请求体连跑 N 次，force=1 绕开结果缓存；只改「跑第几次」",
            "request": {k: v for k, v in BASE.items() if k != "symbols"},
            "span": [a.start, a.end], "runs": a.runs,
            "data_fingerprint": data_fingerprint(),
        },
        "rows": rows,
        "deterministic": same,
        "diff_fields": diff_fields,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2))

    print()
    if same:
        print(f"[结论] {a.runs} 次运行**逐字段相同** → 引擎确定；先前差异来自数据/缓存版本")
    else:
        print(f"[结论] **非确定**：{len(diff_fields)} 个字段在 {len(ok)} 次运行间不一致")
        for d in diff_fields:
            print(f"    {d['field']}: {d['values']}")
    print(f"[out] {OUT}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
