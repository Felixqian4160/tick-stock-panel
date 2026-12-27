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
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
# 基线必须放在**被 git 跟踪**的位置：out/ 在 .gitignore 里，
# 若基线落到 out/，换台机器/新 clone 上判据就失去了比较基准。
BASELINE = HERE / "registry" / "backend_tests_baseline.json"


def parse(text: str) -> dict:
    failed = sorted(set(re.findall(r"^FAILED\s+(\S+)", text, flags=re.M)))
    errors = sorted(set(re.findall(r"^ERROR\s+(\S+)", text, flags=re.M)))
    # 根因分类：按 pytest 失败分隔块归类（分隔线下划线数量不固定，用 4+）。
    # 不分类的话，315 个失败会被误读成「TSP 有 315 个真 bug」，
    # 实际绝大多数是环境缺口（pytest-asyncio 未安装 → async 用例全挂）。
    parts = re.split(r"\n_{4,} (.+?) _{4,}\n", text)
    pairs = [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
    causes = [
        ("env_missing_pytest_asyncio", "async def functions are not natively supported"),
        ("env_polars_version_drift", "arithmetic on dtypes"),
        ("env_missing_optional_dep", "No module named"),
        ("frontend_contract_gate", "FAIL CN"),
    ]
    by_cause: dict[str, int] = {}
    for _name, body in pairs:
        tag = "assertion"
        for t, needle in causes:
            if needle in body:
                tag = t
                break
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
        "note": (
            "TSP 核心测试的既存失败基线。判据 ⑦b 只判「不得出现基线之外的新失败」，"
            "不要求全绿。**root_cause_blocks 表明绝大多数是环境型失败**"
            "（pytest-asyncio 未安装 → 所有 async 用例报 not natively supported），"
            "不是 TSP 逻辑缺陷；backend/.venv 是生产环境，本工程不往里装包，"
            "故不能靠装包「修好」。刷新方式见本脚本 docstring。"
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="pytest -q 的输出文件")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    src = Path(a.src)
    if not src.is_file():
        print(f"缺输入 {src}", file=sys.stderr)
        return 1
    d = parse(src.read_text(encoding="utf-8", errors="replace"))
    if not d["summary"]:
        print("输入里没有 pytest 汇总行 —— 可能没跑完，拒绝写基线", file=sys.stderr)
        return 1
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
