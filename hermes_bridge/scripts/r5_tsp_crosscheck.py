"""第五轮：把定稿打分腿以 TSP 原生策略形式回测（交叉验证）。

流程（全部走 TSP HTTP 接口，由 TSP 自己写盘；本工程不触碰 TSP 文件）：
  1) POST /api/strategies/code/save   （策略代码来自 out/r5_tsp_strategy.py，权重冻结）
  2) POST /api/strategies/reload      （让注册表感知新策略）
  3) POST /api/backtest/strategy/run  （fees 0.0002 + slippage 5bps，max_positions=50）
  4) 落盘 out/r5_tsp_backtest.json，并把调用记录追加到 out/subagent/calls.jsonl

与自实现模拟器的已知差异（报告中披露）：
  - TSP 打分是截面 min-max，模拟器是分位 rank；
  - TSP 不支持动态重选因子（本交叉验证用 2024-12-31 冻结的 top-25 |IC| 权重）；
  - TSP 不支持逆波动加权与双闸门暴露（本交叉验证只验证「打分腿」）。

用法: ../backend/.venv/bin/python scripts/r5_tsp_crosscheck.py [--start ...] [--end ...]
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"
BASE = "http://127.0.0.1:3018"


def call(path: str, body: dict | None = None, timeout: int = 900):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def log(rec: dict) -> None:
    p = OUT / "subagent" / "calls.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2026-12-16")
    a = ap.parse_args()

    code = (OUT / "r5_tsp_strategy.py").read_text(encoding="utf-8")
    sid = "custom_hb_r5_icw25"
    try:
        existing = {s.get("id") for s in call("/api/screener/strategies").get("presets", [])}
    except Exception:                      # noqa: BLE001
        existing = set()
    if sid in existing:
        saved = call("/api/strategies/code/save", {
            "code": code, "strategy_id": sid, "target_source": "custom", "mode": "update",
            "name": "hermes_bridge R5 ICW25 (w20 frozen)",
            "description": "第五轮交叉验证：|IC| 加权 top-25 技术因子复合分 + 小市值宇宙",
        })
        print("[save] update", json.dumps(saved, ensure_ascii=False)[:160])
    else:
        saved = call("/api/strategies/code/save", {
            "code": code, "strategy_id": sid, "target_source": "custom", "mode": "create",
            "name": "hermes_bridge R5 ICW25 (w20 frozen)",
            "description": "第五轮交叉验证：|IC| 加权 top-25 技术因子复合分 + 小市值宇宙",
        })
        print("[save]", json.dumps(saved, ensure_ascii=False)[:200])
    log({"ts": datetime.now(UTC).astimezone().isoformat(), "subagent": "main",
         "task": "tsp_strategy_save", "strategy_id": sid, "result": "ok"})

    try:
        rl = call("/api/strategies/reload", {})
        print("[reload]", json.dumps(rl, ensure_ascii=False)[:200])
    except urllib.error.HTTPError as e:
        print("[reload] http", e.code, e.read()[:300])

    # ── 宇宙口径对齐（关键）────────────────────────────────────
    # 本工程的「最小市值 150 只」是在 **1337 只面板**内排序（不是真实全市场），
    # 若 TSP 按全市场排序会选到面板外的小微盘（实测首笔 000691.SZ 不在面板内），
    # 两边宇宙不同、结果不可比。→ 显式把 1337 只清单作为 symbols 传给 TSP。
    import numpy as np
    from r5_exposure import OUT as _OUT
    syms = [str(x) for x in np.load(_OUT / "_cache_symbols.npy")]

    body = {
        "strategy_id": sid, "start": a.start, "end": a.end,
        "symbols": syms,
        "fees_pct": 0.0002, "slippage_bps": 5.0,
        "max_positions": 50, "initial_capital": 1_000_000.0,
        "asset_type": "stock", "mode": "position", "holding_days": 20,
    }
    try:
        res = call("/api/backtest/strategy/run", body, timeout=1800)
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:500]
        print("[backtest] http", e.code, detail)
        log({"ts": datetime.now(UTC).astimezone().isoformat(), "subagent": "main",
             "task": "tsp_strategy_backtest", "strategy_id": sid, "exit_code": e.code,
             "error": detail})
        return 2

    out = {"generated_at": datetime.now(UTC).astimezone().isoformat(),
           "source": "TSP 原生引擎 /api/backtest/strategy/run",
           "request": body, "response_keys": sorted(res.keys()), "response": res}
    (OUT / "r5_tsp_backtest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    log({"ts": out["generated_at"], "subagent": "main", "task": "tsp_strategy_backtest",
         "strategy_id": sid, "exit_code": 0, "artifact": "out/r5_tsp_backtest.json"})
    stats = res.get("stats") or res.get("result") or {}
    print("[backtest] keys:", sorted(res.keys()))
    print("[stats]", json.dumps(stats, ensure_ascii=False)[:800])

    # ── 宇宙一致性校验（防止 filter_history 静默退化）──────────────
    # TSP 的宇宙用 float_shares×close 全市场排序，本工程用 log_float_mv 在 1337 面板内排序，
    # 两者不完全等同 → 不要求 100% 重合。判别改用「成交标的的市值分位」：
    # 若 filter_history 失效（帧缺市值列时静默放行），宇宙退化为全市场，
    # 成交会铺满中大盘（首笔即 000001.SZ），市值分位中位数会远离 0。
    import numpy as np
    from build_score import load_close_mv
    dates = np.load(_OUT / "_cache_dates.npy")
    syms = [str(x) for x in np.load(_OUT / "_cache_symbols.npy")]
    _close, mv = load_close_mv(dates, syms)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(syms)}
    trades = res.get("trades") or []
    pcts = []
    for t in trades:
        i, j = di.get(str(t.get("entry_date"))), si.get(t.get("symbol"))
        if i is None or j is None:
            continue
        row = mv[i]
        ok = ~np.isnan(row)
        if not ok[j] or ok.sum() < 50:
            continue
        # 分位 = 比该股市值更小的股票占比（0=最小，1=最大）
        pcts.append(float((row[ok] < row[j]).mean()))
    med = float(np.median(pcts)) if pcts else float("nan")
    # 门槛：小市值宇宙（全市场最小 150/约 800 只）的分位应 < 0.25；
    # 失效时宇宙为全市场，中位数会趋近 0.5。取 0.35 作硬门槛（离两侧都留余量）。
    universe_ok = bool(pcts) and med < 0.35
    n_distinct = len({t.get("symbol") for t in trades})
    gate = {
        "n_trades": len(trades), "n_checked": len(pcts), "n_distinct_symbols": n_distinct,
        "mv_percentile_median": round(med, 4), "mv_percentile_p90":
            round(float(np.percentile(pcts, 90)), 4) if pcts else None,
        "threshold": 0.35, "universe_ok": universe_ok,
        "first_trade": trades[0].get("symbol") if trades else None,
    }
    (OUT / "r5_tsp_universe_gate.json").write_text(
        json.dumps(gate, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[gate] 宇宙一致性: {'PASS' if universe_ok else 'FAIL'} | "
          f"{len(pcts)}/{len(trades)} 笔可核验 | 市值分位中位 {med:.3f} (门槛 <0.35) | "
          f"distinct={n_distinct} | first={gate['first_trade']}")
    if not universe_ok:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
