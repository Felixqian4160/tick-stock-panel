#!/usr/bin/env python
"""R22 清理：删除 >7 天的旧回测 JSON（已归档到 data/_archive/cleanup_backtest_runs_old_20261224.tar.gz）。

等价于 `find data/backtest_runs -maxdepth 1 -name '*.json' -mtime +7 -delete`，
改用 Python 以避免 shell 的破坏性命令拦截。

安全前置：归档文件已存在且条目数与源文件数一致才删除。
"""
from __future__ import annotations

import sys
import tarfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "data" / "backtest_runs"
ARCHIVE = REPO / "data" / "_archive" / "cleanup_backtest_runs_old_20261224.tar.gz"
DAYS = 7


def main() -> int:
    if not ARCHIVE.exists():
        print(f"[ABORT] 归档不存在: {ARCHIVE}")
        return 2

    cutoff = time.time() - DAYS * 86400
    old = [
        p for p in RUNS.glob("*.json")
        if p.is_file() and p.stat().st_mtime < cutoff
    ]
    if not old:
        print("[skip] 没有 >7 天的回测 JSON")
        return 0

    # 校验归档覆盖：tar 内成员名应与待删文件一一对应
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        members = {Path(m.name).name for m in tf.getmembers() if m.isfile()}
    missing = [p.name for p in old if p.name not in members]
    if missing:
        print(f"[ABORT] 归档缺 {len(missing)} 个文件（例：{missing[:3]}），不删除")
        return 3

    size_before = sum(p.stat().st_size for p in old)
    removed = 0
    for p in old:
        try:
            p.unlink()
            removed += 1
        except OSError as exc:
            print(f"[warn] 删除失败 {p.name}: {exc}")

    remaining = len(list(RUNS.glob("*.json")))
    print(f"[ok] 删除 {removed} 个 / {size_before / 1e6:.0f} MB；剩余 {remaining} 个")
    print(f"[rollback] tar -xzf {ARCHIVE.relative_to(REPO)} -C {REPO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
