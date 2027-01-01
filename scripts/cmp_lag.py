#!/usr/bin/env python3
"""对比 IC 前视版 vs LAG=21 修正版的回测结果。"""
import json
import statistics as st
from collections import Counter
from pathlib import Path

TD = 242


def stats(p: str, label: str) -> dict | str:
    d = json.loads(Path(p).read_text())
    if d.get("error"):
        return f"{label}: ERR {d['error'][:70]}"
    tr = d.get("trades") or []
    eq = d.get("equity_curve") or []
    if not eq:
        return f"{label}: 无净值 (trades={len(tr)})"
    v = [float(x["value"]) for x in eq]
    n = len(v) - 1
    cagr = (v[-1] / v[0]) ** (TD / n) - 1
    peak = v[0]
    mdd = 0.0
    for x in v:
        peak = max(peak, x)
        mdd = min(mdd, x / peak - 1)
    r = [v[i] / v[i - 1] - 1 for i in range(1, len(v))]
    sh = st.mean(r) / st.stdev(r) * (TD ** 0.5)
    wins = [t for t in tr if float(t.get("pnl_pct") or 0) > 0]
    pf_n = sum(float(t.get("pnl_amount") or 0) for t in tr if float(t.get("pnl_amount") or 0) > 0)
    pf_d = abs(sum(float(t.get("pnl_amount") or 0) for t in tr if float(t.get("pnl_amount") or 0) < 0))
    durs = [t.get("duration") for t in tr if t.get("duration")]
    lx = Counter("同日" if t.get("exit_signal_date") == t.get("exit_date") else "次日+" for t in tr)
    return dict(label=label, ret=(v[-1] / v[0] - 1) * 100, cagr=cagr * 100, mdd=mdd * 100,
                sharpe=sh, trades=len(tr), win=len(wins) / len(tr) * 100 if tr else 0,
                pf=pf_n / pf_d if pf_d > 0 else float("nan"),
                med=st.median(durs) if durs else 0, lag=dict(lx),
                reasons=dict(Counter(t.get("exit_reason") for t in tr)))


for p, lab in (("/tmp/rank_m30_2122_causal.json", "IC前视版 (LAG=0)"),
               ("/tmp/rank_m30_lag21.json", "IC修正版 (LAG=21)")):
    s = stats(p, lab)
    if isinstance(s, str):
        print(s)
        continue
    print(f"\n=== {s['label']} ===")
    print(f"  收益 {s['ret']:+8.2f}%  CAGR {s['cagr']:+7.2f}%  MDD {s['mdd']:7.2f}%  Sharpe {s['sharpe']:5.3f}")
    print(f"  成交 {s['trades']:5d}  胜率 {s['win']:5.1f}%  PF {s['pf']:5.3f}  持仓中位 {s['med']:.0f} 天")
    print(f"  退出时点 {s['lag']}  原因 {s['reasons']}")
