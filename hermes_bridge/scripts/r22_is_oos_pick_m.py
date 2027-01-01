#!/usr/bin/env python
"""R22-28: 按正确协议选 max_positions —— IS 选参，OOS 只判一次。

背景（必须记住的纪律）：
  `r22_engine_pareto.py` 在 **OOS 区间**上扫 M，得到 M=200 的 +21.82%/−17.22%。
  那属于**样本外调参**，不能当业绩宣称。本脚本按合规协议重做：

    1. 只在 IS（2020-04-03 ~ 2024-12-31，受 ext 表覆盖起点限制）上扫 M；
    2. 按 **IS Calmar** 选 M（同 Calmar 时取 IS CAGR 更高者）；
    3. 用选中的 M 在 OOS（2025-01-02 ~ 2026-11-13）**跑一次**并判定。

  若 OOS 结果与 IS 选参方向冲突，如实记录，不回退去挑另一个 M。

固定项（同 `R22_OOS_PREREGISTRATION.md` §1）：
  策略 custom_dyn_ic_composite / 813 池 / 成本 0.0014 / 无杠杆 / 等权 / hold 20 / 本金 1 亿

用法:
    cd /media/felix/f/quant/tsp/tick-stock-panel
    backend/.venv/bin/python hermes_bridge/scripts/r22_is_oos_pick_m.py
输出: hermes_bridge/out/r22_is_oos_pick_m.json
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "hermes_bridge" / "out" / "r22_is_oos_pick_m.json"

IS = ("2020-04-03", "2024-12-31")   # ext 表 dyn_ic_score 覆盖起点 2020-04-03
OOS = ("2025-01-02", "2026-11-13")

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

SWEEP = [30, 50, 100, 200, 330]
URL = "http://127.0.0.1:3018/api/backtest/strategy/run?force=1"


def data_fingerprint() -> dict:
    """数据快照指纹（I14）：不同快照的数字不得同表比较。"""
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


def run(m: int, span: tuple[str, str], syms: list[str]) -> dict:
    req = {**FIXED, "symbols": syms, "max_positions": m, "start": span[0], "end": span[1]}
    body = json.dumps(req).encode()
    r = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=3600) as resp:
            d = json.loads(resp.read().decode())
    except Exception as e:  # noqa: BLE001
        return {"max_positions": m, "span": span, "error": f"{type(e).__name__}: {e}"}
    s = d.get("stats") or {}
    return {
        "max_positions": m,
        "span": span,
        "run_id": d.get("run_id"),
        "elapsed_s": round(time.time() - t0, 1),
        "annual_return": s.get("annual_return"),
        "max_drawdown": s.get("max_drawdown"),
        "sharpe": s.get("sharpe"),
        "calmar": s.get("calmar"),
        "win_rate": s.get("win_rate"),
        "profit_factor": s.get("profit_factor"),
        "n_trades": s.get("n_trades"),
        "avg_exposure": s.get("avg_exposure"),
        "total_return": s.get("total_return"),
    }


def main() -> int:
    syms = json.loads((REPO / "data" / "universe_813.json").read_text())

    print(f"== 阶段 1: IS 选参 {IS[0]} ~ {IS[1]} ==", flush=True)
    is_rows = []
    for m in SWEEP:
        row = run(m, IS, syms)
        is_rows.append(row)
        if "error" in row:
            print(f"  M={m:<4} ERROR {row['error']}", flush=True)
        else:
            print(f"  M={m:<4} IS 年化 {row['annual_return']:+.4f}  MDD {row['max_drawdown']:+.4f}  "
                  f"Calmar {row['calmar']:+.3f}  笔 {row['n_trades']}", flush=True)

    ok = [r for r in is_rows if "error" not in r and r.get("calmar") is not None]
    if not ok:
        print("[FAIL] IS 阶段无有效结果，不进入 OOS（禁止在没有 IS 依据时看 OOS）", flush=True)
        return 1

    # 选择规则（预注册）：IS Calmar 最大；同 Calmar 取 IS CAGR 更高
    chosen = max(ok, key=lambda r: (round(r["calmar"], 6), r["annual_return"]))
    m_best = chosen["max_positions"]
    print(f"\n[select] 按 IS Calmar 选中 max_positions = {m_best} "
          f"(IS Calmar {chosen['calmar']:+.3f}, IS 年化 {chosen['annual_return']:+.4f})", flush=True)

    print(f"\n== 阶段 2: OOS 判定（只跑一次）{OOS[0]} ~ {OOS[1]} ==", flush=True)
    oos_row = run(m_best, OOS, syms)
    if "error" in oos_row:
        print(f"[FAIL] OOS 运行失败: {oos_row['error']}", flush=True)
    else:
        print(f"  M={m_best} OOS 年化 {oos_row['annual_return']:+.4f}  MDD {oos_row['max_drawdown']:+.4f}  "
              f"Sharpe {oos_row['sharpe']:.3f}  Calmar {oos_row['calmar']:+.3f}  "
              f"笔 {oos_row['n_trades']}", flush=True)

    result = {
        "protocol": {
            "is": list(IS), "oos": list(OOS),
            "selection_rule": "IS Calmar argmax（同 Calmar 取 IS CAGR 更高）",
            "note": "OOS 只跑选中的那一个 M；不因 OOS 结果回退重选；force=1 绕开结果缓存",
            "cost_round_trip": 0.0014, "leverage": 1.0, "sizing": "equal", "hold_days": 20,
            "initial_capital": FIXED["initial_capital"], "sweep": SWEEP,
            "data_fingerprint": data_fingerprint(),
        },
        "is_rows": is_rows,
        "selected_max_positions": m_best,
        "oos_row": oos_row,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\n[out] {OUT}", flush=True)
    return 0 if "error" not in oos_row else 1


if __name__ == "__main__":
    sys.exit(main())
