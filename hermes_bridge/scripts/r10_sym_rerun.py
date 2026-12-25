#!/usr/bin/env python3
"""R10 重做：全部请求显式传 symbols（1337 只面板清单）。

根因（2026-12-19 实测）：策略 filter_history 用「整个帧」算 breadth/momentum 闸门。
  传 symbols=1337 → 652 笔 / +19.00% / −11.36%（与 R7 归档一致）
  不传 symbols   → 677 笔 / +12.35% / −16.95%
即「1150 vs 687」类漂移的根源之一是宇宙口径，不是代码补丁。
因此不传 symbols 的结论一律作废，必须在面板口径下重测。

用法: backend/.venv/bin/python hermes_bridge/scripts/r10_sym_rerun.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out" / "r10_sym"
BASE = "http://127.0.0.1:3018"
SYMS = json.loads(Path("/tmp/r8_symbols.json").read_text())

POLICIES = {
    "eq": {},
    "iv": {"position_sizing": "policy", "position_policy": "up_invvol60",
           "position_policy_params": {"vol_window": 60, "min_obs": 20}},
    "dd": {"position_sizing": "policy", "position_policy": "up_invvol_dd",
           "position_policy_params": {"vol_window": 60, "min_obs": 20,
                                      "dd_span": 0.10, "floor": 0.30}},
}
WINDOWS = [
    ("oos", "2025-01-01", "2026-12-11"),
    ("2020_2021", "2020-01-13", "2021-12-31"),
    ("2022_2023", "2022-01-01", "2023-12-31"),
    ("2024", "2024-01-01", "2024-12-31"),
]


def wait_ready(timeout: float = 180.0) -> None:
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


def run(tag: str, policy: dict, start: str, end: str) -> None:
    f = OUT / f"{tag}.json"
    if f.exists() and f.stat().st_size > 0:
        print(f"skip {tag}")
        return
    wait_ready()
    body = {
        "strategy_id": "custom_hb_r7_full",
        "start": start, "end": end,
        "fees_pct": 0.0002, "slippage_bps": 5.0,
        "max_positions": 50, "initial_capital": 1000000.0,
        "asset_type": "stock", "mode": "position",
        "holding_days": 20, "matching": "open_t+1",
        "symbols": SYMS,
        "force": True,
        **policy,
    }
    req = urllib.request.Request(
        f"{BASE}/api/backtest/strategy/run",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            payload = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        code, payload = e.code, e.read()
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"{tag} EXC {e}")
        return
    if code != 200:
        print(f"{tag} http={code} {payload[:200]!r}")
        return
    f.write_bytes(payload)
    s = json.loads(payload)["stats"]
    print(tag, {k: round(s[k], 4) for k in
                ("annual_return", "max_drawdown", "sharpe", "calmar",
                 "n_trades", "avg_exposure") if s.get(k) is not None})


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for wn, start, end in WINDOWS:
        for pname, policy in POLICIES.items():
            run(f"{pname}_{wn}", policy, start, end)
    print("SYM_DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
