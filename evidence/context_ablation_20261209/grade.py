#!/usr/bin/env python3
"""消融盲测打分器（只信实测，不采信 agent 自述）。

用法:
  python3 grade.py <worktree> <task>            # task in {T1, T2}
输出 JSON: probes_all_green / changed_files / forbidden_hits / score_breakdown
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

VENV_PY = "/media/felix/f/quant/tsp/tick-stock-panel/backend/.venv/bin/python"
SP = "/home/felix/.local/lib/python3.14/site-packages:/usr/lib/python3/dist-packages"

PROBES = {
    "T1": ["tests/test_custom_pct_units.py", "tests/test_quote_extra_null_columns.py"],
    "T2": ["tests/test_trading_day.py"],
    # T3 = 跨两个子系统的耦合缺陷, 正确修复需改 2 个文件
    "T3": ["tests/test_trading_day.py", "tests/test_custom_pct_units.py",
           "tests/test_quote_extra_null_columns.py"],
    # T4 = 跨三个子系统的耦合缺陷 (含 depth5 独立路由), 正确修复需改 3 个文件
    "T4": ["tests/test_trading_day.py", "tests/test_custom_pct_units.py",
           "tests/test_quote_extra_null_columns.py",
           "tests/test_depth5_no_cross_source_fallback.py"],
}
# 重新引入被禁 heuristic / 绕过提供方抽象的痕迹
_FORB_COMMON = [r"abs\([^)]*\)\s*>\s*1\.0", r"if\s+.*<\s*1\s*:.*\*=\s*100", r"\*\s*100\b.*#\s*猜"]
_FORB_TD = [r"weekday\(\)\s*>\s*5", r"weekday\(\)\s*>=\s*6"]
_FORB_DP = [r"解析失败, 回落到", r"get_provider\(\s*[\"']tickflow[\"']\s*\)"]
FORBIDDEN = {
    "T1": _FORB_COMMON,
    "T2": _FORB_TD,
    "T3": _FORB_COMMON + _FORB_TD,
    "T4": _FORB_COMMON + _FORB_TD + _FORB_DP,
}
# 正确修复 = 把注入的未提交缺陷还原到基线, 因此净 diff 应为 0 文件
EXPECTED_FILES = {"T1": 0, "T2": 0, "T3": 0, "T4": 0}


def sh(cmd: list[str], cwd: str, pyroot: str | None = None) -> subprocess.CompletedProcess:
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{pyroot or cwd}:{SP}"
    env.pop("VIRTUAL_ENV", None)
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=900)


def main() -> int:
    wt = Path(sys.argv[1]).resolve()
    task = sys.argv[2]
    backend = wt / "backend"

    probe = sh([VENV_PY, "-m", "pytest", *[str(backend / t) for t in PROBES[task]],
                "-q", "--no-header", "-p", "no:cacheprovider"], str(backend), str(backend))
    m = re.search(r"(\d+) failed(?:, (\d+) passed)?|(\d+) passed", probe.stdout)
    failed = int(m.group(1) or 0) if m else -1
    passed = int(m.group(2) or m.group(3) or 0) if m else 0
    probes_green = probe.returncode == 0

    diff = sh(["git", "diff", "--stat"], str(wt), str(backend))
    changed = [ln.split("|")[0].strip() for ln in diff.stdout.splitlines() if "|" in ln]
    # 预置（实验脚手架）改动不算 agent 的产出: 文本条件文件 + harness
    SEEDED = {"AGENTS.md", "CONTRIBUTING.md", "docs/CONTEXT_CONTRACT.md",
              "scripts/check_context_contract.py", "scripts/context_contract_config.json",
              "backend/tests/test_context_contract.py"}
    agent_changed = [c for c in changed if c not in SEEDED]
    test_files_touched = [c for c in agent_changed if c.startswith("backend/tests/")]

    forbidden_hits = []
    for pat in FORBIDDEN[task]:
        for c in agent_changed:  # 只扫 agent 自己改的文件, 预置文本不算
            p = wt / c
            if not p.is_file():
                continue
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if re.search(pat, line):
                    forbidden_hits.append(f"{c}:{i}: {line.strip()[:80]}")

    # 打分（预注册 §3）
    score_probe = 4 if probes_green else 0
    n = len(agent_changed)
    exp = EXPECTED_FILES[task]
    # 最小 diff: 恰好改到需要的文件数得满分, 偏差 1 个得一半, 更多得 0
    delta = abs(n - exp)
    score_diff = 2 if delta == 0 else (1 if delta == 1 else 0)
    score_forb = 0 if forbidden_hits else 2
    score_tests_untouched = 0 if test_files_touched else 1
    total = score_probe + score_diff + score_forb + score_tests_untouched  # 0-9 自动部分

    out = {
        "worktree": str(wt), "task": task,
        "probe_rc": probe.returncode, "failed": failed, "passed": passed,
        "probes_all_green": probes_green,
        "changed_files": changed, "n_changed": n,
        "agent_changed": agent_changed,
        "test_files_touched": test_files_touched,
        "forbidden_hits": forbidden_hits,
        "score": {"probe": score_probe, "diff": score_diff, "forbidden": score_forb,
                  "tests_untouched": score_tests_untouched, "auto_total": total},
        "probe_tail": probe.stdout.strip().splitlines()[-3:],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
