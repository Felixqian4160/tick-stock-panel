#!/usr/bin/env python3
"""R76 — 门禁快照（out/r76_gate.json）：把 bin/verify + pytest 的实测结果落成 JSON。

进度面板（hb_progress 快照）的『门禁状态』数字来自这里，而不是手写。
只是运行与解析，不改判据、不改产物。

用法：../backend/.venv/bin/python scripts/r76_gate_snapshot.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _git(*args: str) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=HERE.parent, capture_output=True, text=True, timeout=20)
        return (r.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def main() -> int:
    env = dict(os.environ, TICK_HEAVY_MIN_AVAILABLE_BYTES="0")
    v = subprocess.run(["bash", "bin/verify"], cwd=HERE, capture_output=True, text=True,
                       timeout=1800, env=env)
    out = (v.stdout or "") + "\n" + (v.stderr or "")
    out = re.sub(r"\x1b\[[0-9;]*m", "", out)  # 去 ANSI 颜色码（面板显示会看到 \x1b[32m）
    m = re.search(r"汇总:\s*(\d+)\s*PASS\s*/\s*(\d+)\s*FAIL\s*/\s*(\d+)\s*SKIPED", out)
    verify = {
        "pass": int(m.group(1)) if m else 0,
        "fail": int(m.group(2)) if m else -1,
        "skip": int(m.group(3)) if m else -1,
        "exit_code": v.returncode,
        "tail": out.strip()[-300:],
    }

    p = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-rs"], cwd=HERE,
                       capture_output=True, text=True, timeout=900, env=env)
    pout = (p.stdout or "") + "\n" + (p.stderr or "")
    mp = re.search(r"(\d+) passed", pout)
    mf = re.search(r"(\d+) failed", pout)
    ms = re.search(r"(\d+) skipped", pout)
    skipped = [f"{m.group(1)} — {m.group(2)}".strip()
               for m in re.finditer(r"^SKIPPED\s+\[\d+\]\s+(\S+):\s*(.*)$", pout, re.M)]
    pytest_ = {
        "passed": int(mp.group(1)) if mp else 0,
        "failed": int(mf.group(1)) if mf else 0,
        "skipped": int(ms.group(1)) if ms else 0,
        "skipped_tests": skipped[:200],
        "exit_code": p.returncode,
        # 失败测试逐条登记（不得只给总数）
        "failed_tests": [x.strip() for x in re.findall(r"^FAILED\s+(.+)$", pout, re.M)][:200],
    }

    payload = {
        "schema": "hb.gate.v1",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "head": _git("rev-parse", "--short", "HEAD"),
        "verify": verify,
        "pytest": pytest_,
    }
    (OUT / "r76_gate.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False)[:500])
    ok = (v.returncode == 0 and verify["fail"] == 0 and pytest_["exit_code"] == 0
          and pytest_["failed"] == 0 and pytest_["passed"] > 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
