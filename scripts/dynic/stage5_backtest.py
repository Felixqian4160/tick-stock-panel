#!/usr/bin/env python3
"""Stage 5 — 调 TSP 回测引擎（业绩唯一来源），并把指标算出来。

所有选股/成交/净值/成本都由 TSP 产生；本模块只发请求 + 解析结果。

用法:
    python -m dynic.stage5_backtest --cfg w60_K15L250_o0 --m 30 --cap 0.08 [--segments s2324]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np

PROJ = Path(__file__).resolve().parents[2]
API = "http://localhost:3018/api/backtest/strategy/run"
TD = 242

SEGMENTS = {
    "s1920": ("2019-01-01", "2020-12-31"),
    "s2122": ("2021-01-01", "2022-12-31"),
    "s2324": ("2023-01-01", "2024-12-31"),
    "s2526": ("2025-01-01", "2026-12-31"),
    "s25": ("2025-01-01", "2025-12-31"),
    "s26": ("2026-01-01", "2026-12-31"),
}

# 训练/验证集：参数选择（W/K/L/M/方向估计）只允许看这些段。
TRAIN_SEGMENTS = ("s1920", "s2122", "s2324", "s25")
# 测试集：2026 是唯一真样本外。只在参数完全冻结后跑一次，且必须显式 --allow-test-set。
TEST_SEGMENTS = ("s26",)


def log(m: str) -> None:
    print(m, flush=True)


def metrics(d: dict) -> dict:
    """从 TSP 回测结果算指标。净值/成交为空时返回 ok=False。"""
    eq = d.get("equity_curve") or []
    tr = d.get("trades") or []
    if not eq:
        return {"ok": False, "reason": "无净值曲线"}
    v = np.array([float(x["value"]) for x in eq])
    n = len(v) - 1
    cagr = (v[-1] / v[0]) ** (TD / n) - 1 if n > 0 and v[0] > 0 else 0.0
    peak, mdd = v[0], 0.0
    for x in v:
        peak = max(peak, x)
        mdd = min(mdd, x / peak - 1)
    r = np.diff(v) / v[:-1]
    sharpe = (r.mean() / r.std() * TD ** 0.5) if len(r) > 1 and r.std() > 0 else float("nan")
    wins = sum(1 for t in tr if float(t.get("pnl_pct") or 0) > 0)
    gp = sum(float(t.get("pnl_amount") or 0) for t in tr if float(t.get("pnl_amount") or 0) > 0)
    gl = abs(sum(float(t.get("pnl_amount") or 0) for t in tr if float(t.get("pnl_amount") or 0) < 0))
    durs = [t.get("duration") or 0 for t in tr]
    pp = [float(t.get("position_pct") or 0) for t in tr if t.get("position_pct")]
    gross = sum((float(t["exit_price"]) - float(t["entry_price"])) * float(t["shares"])
                for t in tr if t.get("shares") and t.get("entry_price") and t.get("exit_price"))
    net = sum(float(t.get("pnl_amount") or 0) for t in tr)
    return {
        "ok": True,
        "ret_pct": (v[-1] / v[0] - 1) * 100,
        "cagr_pct": cagr * 100,
        "mdd_pct": mdd * 100,
        "sharpe": sharpe,
        "trades": len(tr),
        "win_pct": wins / len(tr) * 100 if tr else 0.0,
        "pf": gp / gl if gl > 0 else float("nan"),
        "med_hold": st.median(durs) if durs else 0,
        "max_hold": max(durs) if durs else 0,
        "w_gt_4pct": sum(1 for x in pp if x > 0.04),
        "w_max": max(pp) if pp else 0.0,
        "cost": gross - net,
        "gross": gross,
        "reconcile": (v[-1] - v[0]) - net,
        "same_day_entry": sum(1 for t in tr if t.get("entry_signal_date") == t.get("entry_date")),
        "same_day_exit": sum(1 for t in tr if t.get("exit_signal_date") == t.get("exit_date")
                             and t.get("exit_reason") == "signal"),
        "reasons": dict(Counter(t.get("exit_reason") for t in tr)),
        "first_entry": min((t["entry_date"] for t in tr), default=None),
        "nav_start": eq[0]["date"], "nav_end": eq[-1]["date"],
        "run_id": d.get("run_id"),
    }


def run_backtest(cfg: str, m: int, cap: float, start: str, end: str,
                 out: Path, force: bool = True, timeout: int = 550,
                 policy: str = "up_rank_weight",
                 policy_params: dict | None = None) -> dict:
    body = {
        "strategy_id": f"custom_{cfg}_rank_m{m}",
        "start": start, "end": end,
        "max_positions": m, "holding_days": 20,
        "fees_pct": 0.0003, "slippage_bps": 5.0,
        "initial_capital": 1_000_000,
        "entry_fill": "open_t+1", "exit_fill": "open_t+1", "matching": "open_t+1",
        "price_basis": "qfq",
        "position_sizing": "policy",
        "position_policy": policy,
        "position_policy_params": policy_params
        or {"power": 1.0, "max_position_pct": cap},
        "mode": "position", "asset_type": "stock", "force": force,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        return {"ok": False, "reason": f"HTTP {e.code} {e.read()[:200]!r}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": f"请求失败 {e}"}
    out.write_bytes(raw)
    # 引擎指纹 sidecar：让"由旧引擎产生的产物"在审计里不能被当成当前结论。
    from .audit import engine_fingerprint
    out.with_suffix(".engine").write_text(
        json.dumps(engine_fingerprint(), ensure_ascii=False), encoding="utf-8")
    if code != 200:
        return {"ok": False, "reason": f"HTTP {code}"}
    d = json.loads(raw)
    if d.get("error"):
        return {"ok": False, "reason": str(d["error"])[:200]}
    res = metrics(d)
    res["file"] = str(out)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage5: TSP 回测")
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--m", type=int, default=30)
    ap.add_argument("--cap", type=float, default=0.08)
    ap.add_argument("--segments", default=",".join(TRAIN_SEGMENTS),
                    help="回测区间；默认只含训练/验证段（不含 2026 测试集）")
    ap.add_argument("--outdir", default="data/research/dynic_runs")
    a = ap.parse_args()
    segs = [s.strip() for s in a.segments.split(",") if s.strip()]
    outdir = PROJ / a.outdir / a.cfg
    rc = 0
    for s in segs:
        if s not in SEGMENTS:
            log(f"[stage5] 未知区间 {s}")
            rc = 2
            continue
        start, end = SEGMENTS[s]
        res = run_backtest(a.cfg, a.m, a.cap, start, end, outdir / f"{s}.json")
        if not res.get("ok"):
            log(f"  {s}: 失败 {res.get('reason')}")
            rc = 3
            continue
        log(f"  {s}: 收益 {res['ret_pct']:+.2f}%  MDD {res['mdd_pct']:.2f}%  "
            f"Sharpe {res['sharpe']:.3f}  成交 {res['trades']}  PF {res['pf']:.3f}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
