#!/usr/bin/env python3
"""R12-C：判定「本轮有没有新增 backend 改动」——修复 R7/R8 合规检查的永久红。

背景：R11 的 verify 有 2 项 FAIL，因为 `backend/app` 下有 6 个文件在 **R11 起点之前**
（2026-12-19 06:09）就被改过（R10 恢复被 tsp-update 重置的本地补丁）。
旧检查断言「工作树干净」，因此永久红 —— 它把「历史上本来就脏」误判成「本轮违规」。

正确的不变量是：**本轮新增的 backend 改动为空**。
做法：R11 起点时的 git diff 快照写入 baseline（sha256 + 文件清单），
每次检查比对「当前 diff sha256 == baseline」且「改动文件集合 == baseline 集合」。

退出码：0 = 无新增改动；1 = 有新增改动（打印新增文件与 diff 摘要）。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
BASELINE = HERE / "out" / "snapshots" / "r11_backend_diff_baseline.json"
PATHS = ["backend/app", "backend/tests"]


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(PROJECT), *args],
                       capture_output=True, text=True, check=False)
    return r.stdout


def main() -> int:
    if not BASELINE.exists():
        print(f"[baseline] 缺 {BASELINE}", file=sys.stderr)
        return 2
    base = json.loads(BASELINE.read_text(encoding="utf-8"))

    diff = _git("diff", "--", *PATHS)
    cur_sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    # 只看已跟踪的修改（'??' 未跟踪在旧检查里也被 grep -v '^??' 排除）
    tracked = sorted({
        line.split()[-1] for line in
        _git("status", "--porcelain", "--", *PATHS).splitlines()
        if line and not line.startswith("??")
    })

    base_files = sorted(base["modified_files"])
    new_files = sorted(set(tracked) - set(base_files))
    if cur_sha == base["git_diff_sha256"] and not new_files:
        print(f"[backend] 本轮无新增改动（baseline sha256 {base['git_diff_sha256'][:12]} 一致，"
              f"{len(tracked)} 个文件均为 R11 起点前已存在）")
        return 0

    print("[backend] 本轮新增改动！", file=sys.stderr)
    if new_files:
        print(f"  新增文件: {new_files}", file=sys.stderr)
    if cur_sha != base["git_diff_sha256"]:
        print(f"  diff sha256 变了: {base['git_diff_sha256'][:12]} -> {cur_sha[:12]}",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
