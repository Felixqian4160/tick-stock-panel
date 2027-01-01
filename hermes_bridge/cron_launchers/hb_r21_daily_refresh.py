#!/usr/bin/env python3
"""TSP 因子面板日更启动器（Hermes cron 调用；不在项目目录内做逻辑）。

职责边界：
  - 本文件只做「路径 + 解释器 + 心跳 + 输出裁剪」，日更逻辑全部在
    hermes_bridge/scripts/r21_daily_refresh.py（--run）。
  - 为什么需要它：TSP 15:35 盘后管道 **不含** yearly / factor_values 重建
    （见 R55 四·补），因子面板会静默停在上次手工跑的日子。本 cron 每天 16:30
    接着盘后管道之后把因子面板推进到最新交易日。
  - 不调 LLM；不写模拟账户；只调 TSP 自己的 Open API / 构建器（r21 内部）。

心跳：每次运行（无论成功失败）向 hermes_bridge/out/cron_heartbeat.jsonl 追加一行，
用于验收「是否已定时触发」——没有心跳就等于没被调度。
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

REPO = "/media/felix/f/quant/tsp/tick-stock-panel"
BRIDGE = f"{REPO}/hermes_bridge"
PY = f"{REPO}/backend/.venv/bin/python"
SCRIPT = f"{BRIDGE}/scripts/r21_daily_refresh.py"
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
        [PY, SCRIPT, "--run"],
        cwd=BRIDGE,
        env=env,
        capture_output=True,
        text=True,
        timeout=1500,
    )
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    beat("r21_daily_refresh", proc.returncode, out)
    if out:
        print(out)
    if err and proc.returncode != 0:
        print(f"[launcher] stderr: {err[:800]}", file=sys.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
