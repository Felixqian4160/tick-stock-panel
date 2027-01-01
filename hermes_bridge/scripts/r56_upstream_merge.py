#!/usr/bin/env python
"""R56 — 上游 v0.5.4 合入状态核对（只读检查 + 写证据 json）。

历史：先在 worktree 里做过隔离适配（trial 分支试合 → 冲突解决 → 测试通过），
经用户批准后于 2026-12-28 合入 feature/r28-build-optimize（merge commit f0593802）。

本脚本只读核对合入是否成立、冲突解决是否保留正确语义，并落盘
`out/r56_v054_merge.json`（判据 ㉖ 读它）：
  1. origin/main 是当前 HEAD 的祖先（= 已合入）；
  2. 冲突文件无冲突标记；
  3. 换手率公式保留本地 volume*100（volume 契约=股）且带上游 is_finite 守卫，
     不再出现上游的 *10000；
  4. VERSION 已是 v0.5.4。

用法：cd hermes_bridge && ../backend/.venv/bin/python scripts/r56_upstream_merge.py
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
OUT = HERE / "out"
CONFLICT_FILE = "backend/app/indicators/pipeline.py"
ROLLBACK_POINT = "eb4007a0"


def git(*args: str) -> tuple[int, str]:
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    return r.returncode, (r.stdout or "").strip()


def main() -> int:
    rc, head = git("rev-parse", "HEAD")
    rc2, upstream = git("rev-parse", "origin/main")
    anc = subprocess.run(["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                         cwd=REPO).returncode == 0
    src = (REPO / CONFLICT_FILE).read_text(encoding="utf-8")
    version = (REPO / "VERSION").read_text(encoding="utf-8").strip()

    no_markers = ("<<<<<<<" not in src and ">>>>>>>" not in src)
    has_guard = "is_finite() & (pl.col(\"float_shares\") > 0)" in src
    has_local_100 = "volume\") * 100.0 / pl.col(\"float_shares\")" in src
    has_upstream_10000 = "volume\") * 10000.0 / pl.col(\"float_shares\")" in src

    evidence = {
        "merged": anc,
        "head": head,
        "upstream_head": upstream,
        "version": version,
        "conflict_file": CONFLICT_FILE,
        "no_conflict_markers": no_markers,
        "keeps_upstream_guard": has_guard,
        "keeps_local_volume_x100": has_local_100,
        "drops_upstream_x10000": not has_upstream_10000,
        "rollback_point": ROLLBACK_POINT,
        "scope": "已隔离适配并合入；上游 origin/main 是 HEAD 祖先",
    }
    ok = bool(anc and rc == 0 and rc2 == 0 and no_markers
              and has_guard and has_local_100 and not has_upstream_10000
              and version == "v0.5.4")
    evidence["ok"] = ok
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "r56_v054_merge.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
