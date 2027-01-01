#!/usr/bin/env python3
"""TSP R50 监控门控启动器（Hermes cron 调用；不在项目目录内做逻辑）。

职责边界：
  - 本文件只做「路径 + 解释器 + 心跳 + 输出裁剪」，判定逻辑全部在
    /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/scripts/r50_monitor_gate.py。
  - 门控语义：无事件 → 零输出（cron 不投递）；有事件 → 逐条打印 severity/kind/detail。
  - 不调 LLM、只读 TSP Open API、不写 TSP 模拟账户。

心跳：每次运行（无论有无事件）向 hermes_bridge/out/cron_heartbeat.jsonl 追加一行，
用于验收「是否已定时触发」——没有心跳就等于没被调度。
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta

REPO = "/media/felix/f/quant/tsp/tick-stock-panel"
BRIDGE = f"{REPO}/hermes_bridge"
PY = f"{REPO}/backend/.venv/bin/python"
SCRIPT = f"{BRIDGE}/scripts/r50_monitor_gate.py"
HEARTBEAT = f"{BRIDGE}/out/cron_heartbeat.jsonl"
CST = timezone(timedelta(hours=8))


def beat(job: str, rc: int, out: str) -> None:
    """追加一行心跳。写失败不影响主流程（但要打印出来，不能静默）。"""
    try:
        os.makedirs(os.path.dirname(HEARTBEAT), exist_ok=True)
        rec = {
            "job": job,
            "at": datetime.now(CST).isoformat(timespec="seconds"),
            "rc": rc,
            "stdout_bytes": len(out),
        }
        with open(HEARTBEAT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 - 心跳失败必须可见
        print(f"[launcher] 心跳写入失败: {exc}", file=sys.stderr)


def main() -> int:
    env = dict(os.environ)
    env["TICK_HEAVY_MIN_AVAILABLE_BYTES"] = "0"
    proc = subprocess.run(
        [PY, SCRIPT],
        cwd=BRIDGE,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    beat("r50_monitor_gate", proc.returncode, out)
    if out:
        print(out)
    if err and proc.returncode != 0:
        print(f"[launcher] stderr: {err[:800]}", file=sys.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
