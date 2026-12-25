#!/usr/bin/env python3
"""诊断：入场信号的 gate 条件是否是"仓位 policy 被跳过"的原因。

做法：临时删掉 entry 信号的 gate 条件（ext 数据、rank、score 全部不动），
重跑 s2324，看单票权重是否立刻从 1/M 等权恢复成排名加权。
跑完自动还原信号并 reload。

用法: python -m dynic.probe_policy --cfg w60_K30L250_o0_r60m5 --m 30
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests

PROJ = Path(__file__).resolve().parents[2]
API = "http://localhost:3018"


def reload_strategies() -> None:
    r = requests.post(f"{API}/api/strategies/reload", timeout=120)
    r.raise_for_status()
    print(f"[reload] ok={r.json().get('ok')}")


def weight_profile(path: Path) -> tuple[int, float, int]:
    d = json.load(open(path))
    tr = d.get("trades") or []
    pp = [round(t.get("position_pct") or 0, 4) for t in tr if t.get("position_pct")]
    over = sum(1 for v in pp if v > 0.04)
    return len(pp), (max(pp) if pp else 0.0), over


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--m", type=int, default=30)
    ap.add_argument("--segment", default="s2324")
    a = ap.parse_args()

    sig = PROJ / f"data/user_data/custom_signals/{a.cfg.lower()}_rank_entry_m{a.m}.json"
    if not sig.exists():
        print(f"信号不存在: {sig}")
        return 2
    original = sig.read_text(encoding="utf-8")
    obj = json.loads(original)
    before = len(obj.get("conditions") or [])
    obj["conditions"] = [c for c in obj["conditions"]
                         if not str(c.get("left", "")).endswith("_gate")]
    print(f"[signal] conditions {before} -> {len(obj['conditions'])}")

    out = PROJ / "data/research/dynic_runs/_probe_policy" / a.cfg
    out.mkdir(parents=True, exist_ok=True)
    try:
        sig.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        reload_strategies()

        from .stage5_backtest import SEGMENTS, run_backtest
        start, end = SEGMENTS[a.segment]
        res = run_backtest(a.cfg, a.m, 0.08, start, end, out / f"{a.segment}.json")
        if not res.get("ok"):
            print(f"回测失败: {res.get('reason')}")
            return 3
        n, mx, over = weight_profile(out / f"{a.segment}.json")
        print(f"\n[无 gate 条件] 成交 {n}  max单票 {mx:.4f}  >4% {over} 笔")
        print("判定: " + ("排名加权生效 → gate 条件破坏了 policy"
                         if over > 0 else "仍等权 → 与 gate 条件无关"))
    finally:
        sig.write_text(original, encoding="utf-8")
        reload_strategies()
        print("[restore] 信号已还原")
    return 0


if __name__ == "__main__":
    sys.exit(main())
