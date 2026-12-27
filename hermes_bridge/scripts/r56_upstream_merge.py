#!/usr/bin/env python
"""R56 — 上游 v0.5.4 变更的隔离适配核对（只读检查 + 写证据 json）。

背景：㉖「每日 TSP 同步」的变更适配路径一直缺「隔离适配」这一环。
本次上游 origin/main 领先 5 个 commit（v0.5.4），我们在 worktree 里试合：
  `.worktrees/merge_v054` / 分支 `trial/v054-merge` / merge commit 531f8678
并解决唯一冲突（indicators/pipeline.py 的 turnover_rate 公式）。

本脚本不执行任何合并，只核对以下事实并落盘 `out/r56_v054_merge.json`：
  1. trial 分支存在，且它的 merge commit 有两个父（本分支 + 上游）；
  2. 冲突文件已无冲突标记；
  3. 冲突解决保留了本地契约：volume*100（不是 10000）+ 上游的 is_finite 守卫；
  4. 记录主分支回退点（当前 HEAD）。

用法：cd hermes_bridge && ../backend/.venv/bin/python scripts/r56_upstream_merge.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
OUT = HERE / "out"
BRANCH = "trial/v054-merge"
CONFLICT_FILE = "backend/app/indicators/pipeline.py"


def git(*args: str) -> tuple[int, str]:
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    return r.returncode, (r.stdout or "").strip()


def main() -> int:
    rc, branch_ref = git("rev-parse", "--verify", BRANCH)
    if rc != 0:
        print(f"trial 分支 {BRANCH} 不存在（隔离适配未做？）", file=sys.stderr)
        return 1
    rc, parents = git("rev-list", "--parents", "-n", "1", BRANCH)
    parent_list = parents.split()[1:] if rc == 0 else []
    rc, upstream = git("rev-parse", "origin/main")
    local_head = parent_list[0] if parent_list else ""
    rc, blob = git("show", f"{BRANCH}:{CONFLICT_FILE}")
    if rc != 0:
        print(f"取不到 {BRANCH}:{CONFLICT_FILE}", file=sys.stderr)
        return 1

    no_markers = ("<<<<<<<" not in blob and ">>>>>>>" not in blob)
    # 冲突解决必须同时含：上游的 is_finite 守卫 + 本地的 *100（不是 10000）
    has_guard = "is_finite() & (pl.col(\"float_shares\") > 0)" in blob
    has_local_100 = "volume\") * 100.0 / pl.col(\"float_shares\")" in blob
    has_upstream_10000 = "volume\") * 10000.0 / pl.col(\"float_shares\")" in blob

    evidence = {
        "branch": BRANCH,
        "merge_commit": branch_ref,
        "n_parents": len(parent_list),
        "parent_heads": parent_list,
        "upstream_head": upstream,
        "upstream_is_parent": upstream in parent_list,
        "local_head_at_merge": local_head,
        "rollback_point": local_head,
        "conflict_file": CONFLICT_FILE,
        "no_conflict_markers": no_markers,
        "keeps_upstream_guard": has_guard,
        "keeps_local_volume_x100": has_local_100,
        "drops_upstream_x10000": not has_upstream_10000,
    }
    ok = (len(parent_list) == 2 and upstream in parent_list and no_markers
          and has_guard and has_local_100 and not has_upstream_10000)
    evidence["ok"] = ok
    evidence["scope"] = "隔离适配已演练；合入/回退仍由人决定（本脚本不合并）"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "r56_v054_merge.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
