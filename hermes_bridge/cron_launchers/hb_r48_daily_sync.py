#!/usr/bin/env python3
"""TSP R48 每日同步启动器（Hermes cron 调用；不在项目目录内做逻辑）。

职责边界：
  - 本文件只做「路径 + 解释器 + 心跳 + 输出裁剪」，检测/影响评估/契约测试/合入判定
    全部在 /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/scripts/r48_daily_sync.py。
  - 不自动合并：脚本只输出 decision（merged / not_merged / rollback），合入由人裁决。

输出策略（避免每日刷屏）：
  - 上游有变更 → 打印变更文件数 + 影响 + 契约测试 rc + decision（需要人看）
  - 契约测试失败 → 打印（必须人看）
  - 上游无变更且契约测试通过 → 静默（记录仍落 out/r48_sync_log.jsonl）

心跳：每次运行向 hermes_bridge/out/cron_heartbeat.jsonl 追加一行，用于验收
「是否已定时触发」。
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta

REPO = "/media/felix/f/quant/tsp/tick-stock-panel"
BRIDGE = f"{REPO}/hermes_bridge"
PY = f"{REPO}/backend/.venv/bin/python"
SCRIPT = f"{BRIDGE}/scripts/r48_daily_sync.py"
LATEST = f"{BRIDGE}/out/r48_sync_latest.json"
HEARTBEAT = f"{BRIDGE}/out/cron_heartbeat.jsonl"
CST = timezone(timedelta(hours=8))


def beat(job: str, rc: int, note: str) -> None:
    try:
        os.makedirs(os.path.dirname(HEARTBEAT), exist_ok=True)
        rec = {
            "job": job,
            "at": datetime.now(CST).isoformat(timespec="seconds"),
            "rc": rc,
            "note": note,
        }
        with open(HEARTBEAT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 - 心跳失败必须可见
        print(f"[launcher] 心跳写入失败: {exc}", file=sys.stderr)


def main() -> int:
    env = dict(os.environ)
    env["TICK_HEAVY_MIN_AVAILABLE_BYTES"] = "0"
    proc = subprocess.run(
        [PY, SCRIPT, "--quiet"],
        cwd=BRIDGE,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    err = (proc.stderr or "").strip()

    changed, contract_rc, decision, upstream = None, None, None, None
    try:
        with open(LATEST, encoding="utf-8") as f:
            d = json.load(f)
        changed = d.get("changed_files")
        contract_rc = (d.get("contract_test") or {}).get("rc")
        decision = d.get("decision")
        upstream = d.get("upstream_head")
    except FileNotFoundError:
        beat("r48_daily_sync", proc.returncode, "no_latest_json")
        print(f"[r48] 未生成 out/r48_sync_latest.json（rc={proc.returncode}）", file=sys.stderr)
        if err:
            print(f"[launcher] stderr: {err[:800]}", file=sys.stderr)
        return proc.returncode or 1
    except Exception as exc:  # noqa: BLE001
        beat("r48_daily_sync", proc.returncode, f"latest_parse_error: {exc}")
        print(f"[r48] 读取 latest 失败: {exc}", file=sys.stderr)
        return proc.returncode or 1

    n_changed = len(changed or [])
    beat("r48_daily_sync", proc.returncode, f"changed={n_changed} contract_rc={contract_rc} decision={decision}")

    if n_changed or (contract_rc not in (0, None)):
        print(f"[r48] upstream={upstream} 变更文件={n_changed} 契约测试rc={contract_rc} decision={decision}")
        for p in (changed or [])[:20]:
            print(f"  - {p}")
        if n_changed > 20:
            print(f"  … 共 {n_changed} 个，完整见 out/r48_sync_latest.json")
        if err:
            print(f"[launcher] stderr: {err[:800]}", file=sys.stderr)
    # 上游无变更且契约测试通过 → 静默
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
