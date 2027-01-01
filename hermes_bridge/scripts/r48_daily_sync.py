#!/usr/bin/env python
"""R48 — 每日 TSP 上游同步检测（只检测，不自动合并）。

对应目标提示词「每日 TSP 同步」段：检测 → 影响评估（API/契约/字段/前端/模拟盘）
→ 契约测试 → 隔离适配 → 验收 → **合入或回退（由人决定，本脚本不自动合并）**。

设计约束（来自边界条款）：
- 只改本项目目录内文件；本脚本只读 TSP 仓库状态 + 写自己的日志。
- **不自动合并**：`git merge/pull` 一律不执行，只 `git fetch`。
- 破坏性变更不直接合入：输出迁移方案与回退点，由人决定。

产物：
- `out/r48_sync_log.jsonl`（每条一行，可 append，跨日累积）
- `out/r48_sync_latest.json`（最新一次完整记录）

用法：
  ../backend/.venv/bin/python scripts/r48_daily_sync.py            # 检测并记录
  ../backend/.venv/bin/python scripts/r48_daily_sync.py --offline   # 不 fetch，只看本地状态
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
OUT = HERE / "out"
CST = timezone(timedelta(hours=8))

# 影响评估分区：路径前缀 → 影响模块（按「先长后短」匹配，避免误归类）
IMPACT_RULES: list[tuple[str, str]] = [
    ("backend/app/api/", "API 契约"),
    ("backend/app/strategy/paper", "模拟盘引擎"),
    ("backend/app/strategy/", "策略引擎"),
    ("backend/app/backtest/", "回测引擎"),
    ("backend/app/factors/", "因子层"),
    ("backend/app/jobs/", "调度/管道"),
    ("backend/app/custom/", "扩展层"),
    ("backend/app/", "后端其它"),
    ("backend/tests/", "后端测试"),
    ("frontend/", "前端"),
    ("packages/", "打包依赖"),
    ("scripts/", "运维脚本"),
    ("docs/", "文档"),
]

# 破坏性变更候选（需人工评估）——只看路径与关键字，不猜语义
BREAKING_HINTS = ("BREAKING", "deprecat", "rename", "remove", "schema", "migrat")


def run(cmd: list[str], cwd: Path = REPO, timeout: int = 120,
        env: dict | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def contract_env() -> dict:
    """契约测试的确定性环境：剥掉会污染依赖解析的外部变量。

    踩过的坑（R48 首日调度实测）：契约测试继承调用者的 `PYTHONPATH`，而开发 shell 的
    `PYTHONPATH` 指向另一个 venv（含 `mcp`）。于是「本机能过、cron 报 rc=1」——
    失败原因与契约无关，是测试进程的依赖来自哪里的问题。
    这里显式清掉 PYTHONPATH/PYTHONHOME，让契约测试只反映本项目 venv 的真实状态。
    """
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
    env["TICK_HEAVY_MIN_AVAILABLE_BYTES"] = "0"
    return env


def classify(path: str) -> str:
    for prefix, label in IMPACT_RULES:
        if path.startswith(prefix):
            return label
    return "其它"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="不执行 git fetch")
    ap.add_argument("--repo", default=str(REPO),
                    help="被检测的 git 仓库根（默认本项目；演练时指向本地副本）")
    ap.add_argument("--upstream-ref", default="origin/main",
                    help="上游引用（默认 origin/main；演练时指向本地裸仓分支）")
    ap.add_argument("--out-dir", default=str(OUT),
                    help="日志落盘目录（默认 out/；演练时写独立目录，不污染生产日志）")
    ap.add_argument("--run-contract", action="store_true", default=True,
                    help="跑契约测试子集（默认开）")
    ap.add_argument("--no-contract", dest="run_contract", action="store_false")
    ap.add_argument("--contract-cmd", default=None,
                    help="契约测试命令（默认 pytest tests -q）；R73 演练失败分支用")
    ap.add_argument("--contract-timeout", type=int, default=540)
    ap.add_argument("--quiet", action="store_true",
                    help="门控模式：上游无变更且契约测试通过时零输出（供 cron 静默退出）")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    out_dir = Path(args.out_dir).resolve()
    upstream_ref = args.upstream_ref

    rec: dict = {
        "checked_at": datetime.now(CST).isoformat(),
        "repo": str(repo),
        "branch": "",
        "local_head": "",
        "upstream_ref": upstream_ref,
        "upstream_head": None,
        "fetch_ok": None,
        "n_ahead": None,
        "n_behind": None,
        "changed_files": [],
        "impact": {},
        "breaking_candidates": [],
        "contract_test": None,
        "decision": "not_merged",
        "decision_reason": "",
    }

    rc, out = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo)
    rec["branch"] = out.strip() if rc == 0 else "unknown"
    rc, out = run(["git", "rev-parse", "--short", "HEAD"], cwd=repo)
    rec["local_head"] = out.strip() if rc == 0 else "unknown"

    # 工作区是否干净（脏工作区时严禁合并，这里只记录）
    rc, out = run(["git", "status", "--porcelain"], cwd=repo)
    dirty = [ln for ln in out.splitlines() if ln.strip()]
    rec["worktree_dirty_count"] = len(dirty)

    # ── 1) 检测 ──
    if args.offline:
        rec["fetch_ok"] = None
        rec["decision_reason"] = "offline 模式：未执行 fetch，仅记录本地状态"
    else:
        rc, out = run(["git", "fetch", "origin", "--prune"], timeout=180, cwd=repo)
        rec["fetch_ok"] = (rc == 0)
        if rc != 0:
            rec["decision_reason"] = f"fetch 失败，未做变更评估：{out.strip()[:200]}"
            print(f"fetch 失败：{out.strip()[:200]}")

    if rec["fetch_ok"]:
        rc, out = run(["git", "rev-parse", "--short", upstream_ref], cwd=repo)
        rec["upstream_head"] = out.strip() if rc == 0 else None
        if rec["upstream_head"]:
            rc, out = run(["git", "rev-list", "--left-right", "--count",
                           f"HEAD...{upstream_ref}"], cwd=repo)
            if rc == 0 and out.strip():
                a, b = out.split()
                rec["n_ahead"], rec["n_behind"] = int(a), int(b)
            # 变更文件（本地独有与上游独有分开）
            rc, out = run(["git", "diff", "--name-status", f"HEAD...{upstream_ref}"], cwd=repo)
            for ln in out.splitlines():
                parts = ln.split("\t")
                if len(parts) < 2:
                    continue
                status, path = parts[0], parts[-1]
                rec["changed_files"].append({"status": status, "path": path,
                                             "impact": classify(path)})
            # 影响汇总
            imp: dict[str, int] = {}
            for f in rec["changed_files"]:
                imp[f["impact"]] = imp.get(f["impact"], 0) + 1
            rec["impact"] = dict(sorted(imp.items(), key=lambda kv: -kv[1]))
            # 破坏性候选：路径含 schema/migrat，或提交信息含关键字
            rc, out = run(["git", "log", "--oneline", f"HEAD..{upstream_ref}"], cwd=repo)
            msgs = [ln for ln in out.splitlines() if ln.strip()]
            rec["n_upstream_commits"] = len(msgs)
            for m in msgs:
                low = m.lower()
                if any(h.lower() in low for h in BREAKING_HINTS):
                    rec["breaking_candidates"].append(m[:160])
            for f in rec["changed_files"]:
                low = f["path"].lower()
                if any(h in low for h in ("schema", "migrat")):
                    rec["breaking_candidates"].append(f"path: {f['path']}")

            if rec["n_behind"] == 0:
                rec["decision_reason"] = "上游无新提交"
            else:
                rec["decision_reason"] = (
                    f"上游领先 {rec['n_behind']} 个 commit / "
                    f"{len(rec['changed_files'])} 个文件变更 → "
                    "按纪律不自动合并，等待人工评估")

    # ── 2) 契约测试（只跑本项目自己的，不跑 TSP 全量）──
    if args.run_contract:
        if args.contract_cmd:
            import shlex
            ccmd = shlex.split(args.contract_cmd)
        else:
            ccmd = [sys.executable, "-m", "pytest", "tests", "-q"]
        rc, out = run(ccmd, cwd=HERE, timeout=args.contract_timeout, env=contract_env())
        lines = [ln for ln in out.strip().splitlines() if ln.strip()]
        # 汇总行（含 passed/failed 数字）在 warnings 之前，取「最后 N 行」会只剩警告文字。
        summ = [ln for ln in lines if ("passed" in ln or "failed" in ln or "error" in ln)]
        tail = summ[-1:] if summ else lines[-3:]
        rec["contract_test"] = {"rc": rc, "tail": tail,
                                "note": "hermes_bridge 自身契约测试（非 TSP 全量）；"
                                        "已剥离 PYTHONPATH/PYTHONHOME 以保证确定性"}

    # ── 3) 落盘 ──
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "r48_sync_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (out_dir / "r48_sync_latest.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")

    quiet_ok = bool(args.quiet and rec["fetch_ok"] and (rec["n_behind"] or 0) == 0
                    and rec["contract_test"] and rec["contract_test"]["rc"] == 0)
    if quiet_ok:
        return 0        # 门控模式：无变更且契约通过 → 零输出静默退出

    print(f"分支 {rec['branch']} @ {rec['local_head']} | fetch_ok={rec['fetch_ok']}")
    if rec["upstream_head"]:
        print(f"上游 {rec['upstream_ref']} @ {rec['upstream_head']} | "
              f"ahead {rec['n_ahead']} / behind {rec['n_behind']}")
        if rec["impact"]:
            print("影响模块：", rec["impact"])
        if rec["breaking_candidates"]:
            print(f"破坏性候选 {len(rec['breaking_candidates'])} 条（需人工评估）")
    if rec["contract_test"]:
        print("契约测试：", rec["contract_test"]["tail"])
    print(f"结论：{rec['decision']} —— {rec['decision_reason']}")
    print("WROTE out/r48_sync_log.jsonl + out/r48_sync_latest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
