#!/usr/bin/env python3
"""R73 — 每日同步脚本的两个未演练分支（fetch 失败 / 契约测试失败）。

㉖ 的 gap：只演练过「fetch 成功 + 契约测试 rc=0」的正常路径。
本脚本在**隔离的临时仓库 / 临时 out 目录**里把两条失败分支跑出来：

  A. fetch 失败：`--repo` 指向一个 origin 不可达的临时 git 仓库
     → `fetch_ok=false`，decision_reason 以「fetch 失败」开头
  B. 契约测试失败：`--contract-cmd` 指向必然 exit(1) 的命令（R73 给 r48 加的可测参数）
     → contract_test.rc != 0 被如实记录（不得静默成通过）
  C. 对照：默认契约命令（pytest tests -q）→ rc == 0

用法：../backend/.venv/bin/python scripts/r73_sync_branches_drill.py --run
产物：out/r73_sync_branches.json（out/*_a|b|c/r48_sync_latest.json 为各场景记录）
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "r48_daily_sync.py"
OUT = HERE / "out"
PROBE = OUT / "r73_probe_repo"


def _prep_probe() -> None:
    if PROBE.exists():
        shutil.rmtree(PROBE)
    PROBE.mkdir(parents=True)
    env = {"GIT_TERMINAL_PROMPT": "0"}
    subprocess.run(["git", "init", "-q"], cwd=PROBE, check=True, env={**env})
    subprocess.run(["git", "config", "user.email", "probe@example.invalid"], cwd=PROBE, check=True)
    subprocess.run(["git", "config", "user.name", "r73-probe"], cwd=PROBE, check=True)
    (PROBE / "README.md").write_text("r73 probe repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=PROBE, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=PROBE, check=True)
    # 远端指向一个不存在的路径 → git fetch 必失败（不走网络）
    subprocess.run(["git", "remote", "add", "origin", "/nonexistent/r73_remote.git"],
                   cwd=PROBE, check=True)


def _run_case(name: str, extra: list[str]) -> dict:
    out_dir = OUT / f"r73_case_{name}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    cmd = [sys.executable, str(SCRIPT), *extra, "--out-dir", str(out_dir)]
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=600)
    rec_p = out_dir / "r48_sync_latest.json"
    rec = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.is_file() else {}
    return {"exit_code": p.returncode, "stdout_tail": (p.stdout or "").strip()[-300:],
            "record": rec}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if not args.run:
        ap.error("必须显式 --run")

    _prep_probe()
    a = _run_case("a_fetch_fail", ["--repo", str(PROBE), "--upstream-ref", "origin/main",
                                   "--no-contract"])
    b = _run_case("b_contract_fail", ["--offline", "--contract-timeout", "60",
                                      "--contract-cmd",
                                      f'{sys.executable} -c "import sys; sys.exit(1)"'])
    c = _run_case("c_control", ["--offline"])

    ra, rb, rc_ = a["record"], b["record"], c["record"]
    ok_a = (ra.get("fetch_ok") is False
            and "fetch 失败" in (ra.get("decision_reason") or "")
            and ra.get("decision") == "not_merged")
    ok_b = ((rb.get("contract_test") or {}).get("rc") not in (None, 0))
    ok_c = ((rc_.get("contract_test") or {}).get("rc") == 0)
    payload = {
        "round": "R73",
        "purpose": "㉖ 每日同步：演练 fetch 失败 / 契约测试失败两条分支（隔离临时仓库与 out 目录）",
        "a_fetch_fail": {"ok": ok_a, "fetch_ok": ra.get("fetch_ok"),
                         "decision": ra.get("decision"),
                         "decision_reason": (ra.get("decision_reason") or "")[:200]},
        "b_contract_fail": {"ok": ok_b,
                            "contract_rc": (rb.get("contract_test") or {}).get("rc"),
                            "contract_tail": ((rb.get("contract_test") or {}).get("tail") or [])[-1:]},
        "c_control": {"ok": ok_c,
                      "contract_rc": (rc_.get("contract_test") or {}).get("rc"),
                      "contract_tail": ((rc_.get("contract_test") or {}).get("tail") or [])[-1:]},
        "pass": bool(ok_a and ok_b and ok_c),
    }
    (OUT / "r73_sync_branches.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0 if payload["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
