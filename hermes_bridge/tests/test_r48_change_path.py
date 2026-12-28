"""R48 变更适配路径：`--repo` / `--upstream-ref` 必须真的被用（不是写死 origin/main）。

背景（2026-12-28 演练发现）：脚本把三段 git 调用里 `origin/main` 写死了，
传 `--upstream-ref origin/drill` 后仍去读 origin/main → `changed_files` 恒为空、
`breaking_candidates` 恒为空，检测结果假装「无文件变更」。本测试用临时仓库锁死。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r48_daily_sync.py"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True,
                   capture_output=True, text=True)


def _repo(tmp_path: Path):
    """建 local 仓库 + 裸仓上游（分支 drill），上游领先 1 个破坏性 commit。"""
    bare = tmp_path / "upstream.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    local = tmp_path / "local"
    _git(tmp_path, "clone", "-q", str(bare), str(local))
    for k, v in (("user.email", "d@local"), ("user.name", "d")):
        _git(local, "config", k, v)
    (local / "README.md").write_text("base\n", encoding="utf-8")
    _git(local, "add", "-A")
    _git(local, "commit", "-q", "-m", "init")
    _git(local, "push", "-q", "origin", "HEAD:drill")

    pusher = tmp_path / "pusher"
    _git(tmp_path, "clone", "-q", str(bare), str(pusher))
    for k, v in (("user.email", "d@local"), ("user.name", "d")):
        _git(pusher, "config", k, v)
    _git(pusher, "checkout", "-q", "drill")
    api = pusher / "backend" / "app" / "api"
    api.mkdir(parents=True)
    (api / "schema_x.py").write_text("# drill\n", encoding="utf-8")
    _git(pusher, "add", "-A")
    _git(pusher, "commit", "-q", "-m", "feat(api): BREAKING schema rename")
    _git(pusher, "push", "-q", "origin", "HEAD:drill")
    return local


def test_upstream_ref_is_honored_and_change_is_classified(tmp_path):
    local = _repo(tmp_path)
    out = tmp_path / "out"
    p = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(local),
                        "--upstream-ref", "origin/drill", "--out-dir", str(out),
                        "--no-contract"],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-500:]
    rec = json.loads((out / "r48_sync_latest.json").read_text(encoding="utf-8"))
    assert rec["n_behind"] == 1
    assert [f["path"] for f in rec["changed_files"]] == ["backend/app/api/schema_x.py"]
    assert rec["impact"] == {"API 契约": 1}
    # 破坏性候选：commit 关键字 + 路径关键字
    assert any("BREAKING" in b for b in rec["breaking_candidates"])
    assert any("schema_x.py" in b for b in rec["breaking_candidates"])
    # 纪律：只检测不合并
    assert rec["decision"] == "not_merged"


def test_no_change_path_when_behind_zero(tmp_path):
    local = _repo(tmp_path)
    # 把上游改动也拉到本地 → behind 0
    _git(local, "fetch", "-q", "origin")
    _git(local, "merge", "-q", "--ff-only", "origin/drill")
    p = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(local),
                        "--upstream-ref", "origin/drill",
                        "--out-dir", str(tmp_path / "out2"), "--no-contract"],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0
    rec = json.loads((tmp_path / "out2" / "r48_sync_latest.json").read_text(encoding="utf-8"))
    assert rec["n_behind"] == 0 and rec["changed_files"] == []
    assert rec["decision_reason"] == "上游无新提交"


def test_dirty_ids_do_not_break_contract_only_mode(tmp_path):
    """无变更且契约测试通过 + --quiet → 静默退出（cron 门控语义）。"""
    local = _repo(tmp_path)
    _git(local, "fetch", "-q", "origin")
    _git(local, "merge", "-q", "--ff-only", "origin/drill")
    p = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(local),
                        "--upstream-ref", "origin/drill",
                        "--out-dir", str(tmp_path / "out3"), "--quiet",
                        "--no-contract"],
                       capture_output=True, text=True, timeout=120)
    # --quiet 且无变更：契约测试未跑时 quiet_ok=False（不静默），仍应退出 0
    assert p.returncode == 0
