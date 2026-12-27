#!/usr/bin/env python3
"""生成 / 刷新 TSP 核心测试（backend/tests）的失败基线。

## 为什么需要基线而不是「全绿」

`backend/tests` 存在**上游既存失败**（与本项目改动无关）。若判据要求全绿，
要么永远 FAIL、要么只能不看它 —— 两者都让「核心功能未破坏」这条没有证据。
正确口径是「**不得出现基线之外的新失败**」。

## 用法

    # 1) 跑一次全量并写基线（约 15 分钟）
    .venv/bin/python -m pytest tests -q -p no:cacheprovider > /tmp/backend.txt 2>&1
    ../backend/.venv/bin/python scripts/r53_backend_tests_baseline.py --from /tmp/backend.txt

    # 2) 判据启用 TSP 核心回归
    HB_BACKEND_TESTS=1 ../backend/.venv/bin/python scripts/r32_acceptance_check.py

## 注意

基线文件里的 `failed_ids` 是**精确的测试 node id**，不是数量。
数量会随上游增删测试而变化，数量相等不代表失败集相同。

基线还记录 `env`（backend/.venv 的 pytest / pytest-asyncio / polars 版本）与
`root_cause_blocks`（根因分类）。**换环境后必须重刷基线**，否则判据会把环境差异
读成代码回归；反过来，根因分类能避免「N 个失败」被误读成「N 个 bug」。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
# 基线必须放在**被 git 跟踪**的位置：out/ 在 .gitignore 里，
# 若基线落到 out/，换台机器/新 clone 上判据就失去了比较基准。
BASELINE = HERE / "registry" / "backend_tests_baseline.json"


def _failed_ids(text: str) -> set[str]:
    return set(re.findall(r"^FAILED\s+(tests/\S+)", text, flags=re.M))


FLAKY_FILES = ("test_engine_jobs", "test_engine_schedules", "test_engine_trading_schedules")


def compute_known_flaky(primary: str, other: str) -> list[str]:
    """算出「同一份代码、同一天、两次运行结果不同」的用例 = 已知偶发。

    证据要求严格：只承认**两次运行里一次失败一次通过**的用例，且必须落在
    engine jobs / 调度器这一族（该族实测与并发负载相关）。
    这不是「排除失败」——这些用例在判据里**单独报告**，不计入新增失败，
    也不计入通过。它们的状态是「偶发，不判」。
    """
    a, b = _failed_ids(primary), _failed_ids(other)
    diff = (a - b) | (b - a)
    return sorted(x for x in diff if any(k in x for k in FLAKY_FILES))


def parse(text: str) -> dict:
    failed = sorted(set(re.findall(r"^FAILED\s+(tests/\S+)", text, flags=re.M)))
    # 只认 pytest 汇总区的 ERROR 行（`ERROR tests/...::test_xxx`）。
    # 不能写成 ^ERROR\s+(\S+) —— 测试输出里的日志行形如
    # `ERROR    app.strategy_library:strategy_library.py:62 本地策略库未启用`，
    # 会被误记成「收集错误」。
    errors = sorted(set(re.findall(r"^ERROR\s+(tests/\S+)", text, flags=re.M)))
    # 根因分类：按 pytest 失败分隔块归类（分隔线下划线数量不固定，用 4+）。
    # 不分类的话，315 个失败会被误读成「TSP 有 315 个真 bug」，
    # 实际绝大多数是环境缺口（pytest-asyncio 未安装 → async 用例全挂）。
    parts = re.split(r"\n_{4,} (.+?) _{4,}\n", text)
    pairs = [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
    causes = [
        ("env_missing_pytest_asyncio", "async def functions are not natively supported"),
        ("env_polars_version_drift", "arithmetic on dtypes"),
        ("env_missing_optional_dep", "No module named"),
        # 前端/文档预算门禁（contract ratchet）报的是 Violation(check='C1'..)
        ("repo_contract_gate", "Violation(check="),
    ]
    by_cause: dict[str, int] = {}
    # 分隔块里只有函数名（不带文件路径），要回到 FAILED 行才能拿到文件。
    func2files: dict[str, set[str]] = {}
    for fid in failed:
        parts_ = fid.split("::")
        if len(parts_) >= 2:
            func2files.setdefault(parts_[1].split("[")[0], set()).add(parts_[0])
    flaky_files = ("test_engine_jobs", "test_engine_schedules", "test_engine_trading_schedules")
    for name, body in pairs:
        tag = "assertion"
        for t, needle in causes:
            if needle in body:
                tag = t
                break
        # engine jobs / 调度器一族在负载高时偶发失败（同日零改动两次运行结果不同），
        # 单独标出以免被当成确定性缺陷。
        fn = name.split("[")[0].strip()
        files = func2files.get(fn) or set()
        if tag == "assertion" and any(k in f for f in files for k in flaky_files):
            tag = "flaky_engine_jobs"
        by_cause[tag] = by_cause.get(tag, 0) + 1
    tail = ""
    for ln in reversed(text.strip().splitlines()):
        if "passed" in ln or "failed" in ln or "error" in ln:
            tail = ln.strip()
            break
    m = re.search(r"(\d+) passed", tail)
    return {
        "schema": "hermes_bridge.backend_tests_baseline.v1",
        "summary": tail,
        "n_passed": int(m.group(1)) if m else None,
        "n_failed": len(failed),
        "n_errors": len(errors),
        "failed_ids": failed,
        "error_ids": errors,
        "root_cause_blocks": dict(sorted(by_cause.items(), key=lambda kv: -kv[1])),
        "n_blocks": len(pairs),
        "env": _env(),
        "note": (
            "TSP 核心测试的既存失败基线。判据 ⑦b 只判「不得出现基线之外的新失败」，不要求全绿。"
            "**env 字段记录了基线对应的环境**（尤其 pytest-asyncio 是否可用）；"
            "换环境后必须重刷基线，否则判据会把环境差异读成代码回归。"
            "刷新方式见本脚本 docstring。"
        ),
    }


def _env() -> dict:
    """记录基线对应的环境，便于判断基线是否已过期。

    必须**问 backend/.venv 自己的 python**，而不是用当前解释器的
    importlib.metadata —— 否则换解释器跑脚本时会把别的环境版本记进来。
    """
    venv_py = HERE.parent / "backend" / ".venv" / "bin" / "python"
    out = {"backend_venv_python": str(venv_py), "backend_venv_exists": venv_py.is_file(),
           "packages": {}}
    if not venv_py.is_file():
        return out
    code = (
        "import importlib.metadata as md, json\n"
        "d={}\n"
        "for p in ('pytest','pytest-asyncio','polars'):\n"
        "    try: d[p]=md.version(p)\n"
        "    except Exception: d[p]=None\n"
        "print(json.dumps(d))\n"
    )
    try:
        r = subprocess.run([str(venv_py), "-c", code], capture_output=True, text=True, timeout=120)
        if r.returncode == 0 and r.stdout.strip():
            out["packages"] = json.loads(r.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError):
        # 读不到版本不影响基线主体，只是 env 字段留空
        pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="pytest -q 的输出文件")
    ap.add_argument("--flaky-from", dest="flaky", default=None,
                    help="另一次同代码运行的输出；两者的 engine jobs 差集记为 known_flaky_ids")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    src = Path(a.src)
    if not src.is_file():
        print(f"缺输入 {src}", file=sys.stderr)
        return 1
    text = src.read_text(encoding="utf-8", errors="replace")
    d = parse(text)
    if not d["summary"]:
        print("输入里没有 pytest 汇总行 —— 可能没跑完，拒绝写基线", file=sys.stderr)
        return 1
    if a.flaky:
        fp = Path(a.flaky)
        if not fp.is_file():
            print(f"缺 --flaky-from 输入 {fp}", file=sys.stderr)
            return 1
        d["known_flaky_ids"] = compute_known_flaky(text, fp.read_text(encoding="utf-8",
                                                                     errors="replace"))
        d["known_flaky_note"] = (
            "同一天、同一份代码、两次运行结果不同的 engine jobs/调度器用例。"
            "判据 ⑦b 把它们单列为「偶发，不判」：不计新增失败、也不算通过。"
            "若日后稳定复现（多次运行都失败），应删除此条并当确定性缺陷处理。"
        )
    print(f"summary: {d['summary']}")
    print(f"failed={d['n_failed']} errors={d['n_errors']} passed={d['n_passed']}")
    for x in d["failed_ids"][:40]:
        print(f"  FAILED {x}")
    if a.dry_run:
        print("[dry-run] 未写基线")
        return 0
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {BASELINE.relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
