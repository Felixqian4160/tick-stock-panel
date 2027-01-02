#!/usr/bin/env python3
"""R159 —— 策略工厂批次汇总（读 best_pool + FAILED_PATHS + kanban 状态）。

用法：../backend/.venv/bin/python scripts/r159_factory_summary.py
产物：out/r159_factory_summary.json
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def main() -> int:
    bp = json.loads((OUT / "best_pool.json").read_text(encoding="utf-8")) \
        if (OUT / "best_pool.json").is_file() else {"pool": [], "targets": {}}
    pool = bp.get("pool", [])
    best = max(pool, key=lambda x: x.get("daily_compound", 0)) if pool else None

    # kanban 状态
    try:
        r = subprocess.run(["hermes", "kanban", "list"], capture_output=True, text=True, timeout=60)
        kanban_txt = r.stdout[:2000]
    except Exception as e:  # noqa: BLE001
        kanban_txt = f"err: {e}"

    # FAILED_PATHS 行数（粗略）
    fp = HERE / "FAILED_PATHS.md"
    n_failed = sum(1 for ln in fp.read_text(encoding="utf-8").splitlines()
                   if ln.startswith("| R1") or ln.startswith("| R9")) if fp.is_file() else 0

    tgt = bp.get("targets", {})
    out = {
        "round": "R159",
        "best": best,
        "n_pool": len(pool),
        "n_failed_entries": n_failed,
        "targets": tgt,
        "gap": {
            "calmar": (tgt.get("calmar_10x", 13.297) / best["oos_calmar"]) if best and best.get("oos_calmar") else None,
            "daily": (tgt.get("daily_1pct", 0.01) / best["daily_compound"]) if best and best.get("daily_compound") else None,
        },
        "kanban": kanban_txt,
    }
    (OUT / "r159_factory_summary.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "kanban"}, ensure_ascii=False, default=float)[:600])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
