#!/usr/bin/env python3
"""R12-A：用 I19-fix 的打分矩阵（hb_r7_score_i19fix）重跑 TSP 三口径。

口径与 R11 完全一致（冻结，不得改）：
  区间 2025-01-01 ~ 2026-12-11；fees 0.0002 + slippage 5bps（往返 0.0014）；
  max_positions=50；等权；symbols=1337 面板清单；mode=position。

三口径：
  nogate   custom_hb_r7_nogate_i19fix       无闸门
  trunc    custom_hb_r7_full_i19fix         round(gate*50) 截断
  extgate  custom_hb_r7_nogate_i19fix + entry_filters hb_r7_gate.allow == "y"

产物：out/r12_tsp/；汇总写 out/r12_tsp_final.json（含与 R11 修复前的对比）。

用法: ../backend/.venv/bin/python scripts/r12_tsp_three.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out" / "r12_tsp"
BASE = "http://127.0.0.1:3018"
SYMS = json.loads(Path("/tmp/r8_symbols.json").read_text())
START, END = "2025-01-01", "2026-12-11"

COMMON = {
    "start": START, "end": END,
    "fees_pct": 0.0002, "slippage_bps": 5.0,
    "max_positions": 50, "initial_capital": 1000000.0,
    "asset_type": "stock", "mode": "position",
    "holding_days": 20, "matching": "open_t+1",
    "symbols": SYMS, "force": True,
}

CASES = {
    "nogate": {"strategy_id": "custom_hb_r7_nogate_i19fix"},
    "trunc": {"strategy_id": "custom_hb_r7_full_i19fix"},
    "extgate": {"strategy_id": "custom_hb_r7_nogate_i19fix",
                "entry_filters": {"market": [{"table_id": "hb_r7_gate", "field": "allow",
                                              "op": "==", "value": "y"}],
                                  "stocks": []}},
}


def wait_ready(timeout: float = 300.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=3) as r:
                if r.status == 200:
                    time.sleep(2)
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(3)
    raise RuntimeError("backend 未就绪")


def run(tag: str, extra: dict) -> dict | None:
    f = OUT / f"{tag}.json"
    if f.exists() and f.stat().st_size > 0:
        print(f"skip {tag}")
        return json.loads(f.read_text(encoding="utf-8"))
    wait_ready()
    body = {**COMMON, **extra}
    req = urllib.request.Request(f"{BASE}/api/backtest/strategy/run",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=1800) as r:
            code, payload = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, payload = e.code, e.read()
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"{tag} EXC {e}")
        return None
    if code != 200:
        print(f"{tag} http={code} {payload[:300]!r}")
        return None
    f.write_bytes(payload)
    d = json.loads(payload)
    s = d.get("stats") or {}
    print(tag, {k: round(s[k], 4) for k in
                ("annual_return", "max_drawdown", "sharpe", "calmar",
                 "n_trades", "avg_exposure", "win_rate", "profit_factor")
                if s.get(k) is not None})
    return d


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    got = {}
    for tag, extra in CASES.items():
        d = run(tag, extra)
        if d:
            got[tag] = d.get("stats") or {}

    # 与 R11（修复前）对比表
    r11 = {}
    for tag in ("nogate", "trunc", "extgate"):
        p = BRIDGE / "out" / "r11_r8three" / f"{tag}.json"
        if p.exists():
            r11[tag] = (json.loads(p.read_text(encoding="utf-8")).get("stats") or {})

    keys = ("annual_return", "max_drawdown", "sharpe", "calmar",
            "n_trades", "avg_exposure", "win_rate", "profit_factor")
    cmp_rows = {}
    for tag in CASES:
        if tag not in got:
            continue
        a = r11.get(tag) or {}
        b = got[tag]
        cmp_rows[tag] = {
            "before_r11": {k: a.get(k) for k in keys},
            "after_r12_i19fix": {k: b.get(k) for k in keys},
            "delta": {k: (None if a.get(k) is None or b.get(k) is None
                          else b[k] - a[k]) for k in keys},
        }

    final = {
        "purpose": "R12-A 最终定稿数字（I19 前视修复后的 TSP 全口径，symbols=1337）",
        "discipline": {
            "interval": f"{START}~{END}",
            "symbols_count": len(SYMS),
            "cost": "fees_pct=0.0002 + slippage_bps=5.0 (往返 0.0014)",
            "max_positions": 50, "weight": "equal", "mode": "position",
            "calibers": list(CASES),
            "note": "TSP 等权近似口径：不含逆波动加权；与模拟器口径（15.5%/−6.8%/2.285）不可直接比",
        },
        "comparison": cmp_rows,
    }
    if "trunc" in cmp_rows:
        final["headline"] = {
            "trunc_after": cmp_rows["trunc"]["after_r12_i19fix"],
            "trunc_before": cmp_rows["trunc"]["before_r11"],
            "trunc_delta": cmp_rows["trunc"]["delta"],
        }
    (BRIDGE / "out" / "r12_tsp_final.json").write_text(
        json.dumps(final, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("WROTE out/r12_tsp_final.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
