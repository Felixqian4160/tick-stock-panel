#!/usr/bin/env python3
"""TSP 回测结果 → 标准指标（年化/Sharpe/MDD/胜率/PF/年度分解）。"""
import json
import statistics
import sys

import numpy as np


def report(path: str, label: str = "") -> None:
    d = json.load(open(path))
    if d.get("error"):
        print(f"{label}: ERROR {d['error'][:160]}")
        return
    eq = d.get("equity_curve") or []
    tr = d.get("trades") or []
    if not eq:
        print(f"{label}: 无 equity_curve")
        return
    v = np.array([p["value"] for p in eq], dtype=float)
    dates = [p["date"] for p in eq]
    ret = np.diff(v) / v[:-1]
    yrs = (len(v) - 1) / 242
    cagr = (v[-1] / v[0]) ** (1 / yrs) - 1
    sharpe = ret.mean() / ret.std() * np.sqrt(242) if ret.std() > 0 else 0.0
    peak = np.maximum.accumulate(v)
    mdd = (v / peak - 1).min()
    pn = [t["pnl_pct"] for t in tr]
    wins = [x for x in pn if x > 0]
    losses = [x for x in pn if x <= 0]
    pf = sum(wins) / abs(sum(losses)) if losses and sum(losses) != 0 else float("inf")

    print(f"=== {label} ===")
    print(f"区间 {dates[0]} ~ {dates[-1]}  ({yrs:.2f} 年)")
    print(f"CAGR {cagr*100:.2f}% | Sharpe {sharpe:.3f} | MDD {mdd*100:.2f}% | 总收益 {(v[-1]/v[0]-1)*100:.2f}%")
    print(f"交易 {len(pn)} 笔 | 胜率 {len(wins)/len(pn)*100:.1f}% | PF {pf:.3f} | 均笔 {statistics.mean(pn)*100:+.2f}%")

    byy = {}
    for p in eq:
        byy.setdefault(p["date"][:4], []).append(p["value"])
    prev = None
    out = []
    for y in sorted(byy):
        vals = byy[y]
        r = (vals[-1] / vals[0] - 1) * 100 if prev is None else (vals[-1] / prev - 1) * 100
        out.append(f"{y}:{r:+.1f}%")
        prev = vals[-1]
    print("年度:", " ".join(out))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        report(p, p.split("/")[-1].replace(".json", ""))
