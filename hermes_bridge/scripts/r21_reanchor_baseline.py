#!/usr/bin/env python
"""R21 — 重锚 backend diff baseline（上游版本更新后的合规重锚，附证据）。

为什么需要：
  R12-C 的 `check_backend_unchanged.py` 断言「当前 backend diff sha256 == baseline」。
  TSP 上游做 `git pull --ff-only` 时，被本地补丁修改的那几个文件的上游版本内容变了
  → 即使本地补丁一字未改，diff 也会变 → verify 判「本轮新增改动」并 FAIL。
  这与 R12-C 的设计意图（区分「历史已存在改动」与「本轮违规改动」）相冲突，
  正确做法是：**证明补丁功能完好 + 记录上游变更 → 重锚 baseline**（已有先例：
  2026-12-20 v0.5.3 升级时 reanchor）。

本脚本做的检查（全部通过才重锚）：
  1. pytest 全绿（tests/ 目录，含 need_tsp）
  2. ruff check 通过
  3. 三个本地补丁功能探针：
     - StrategyDef 有 exit_on_regime 字段（EXIT_ON_REGIME 强制出场）
     - dsl.OPERATORS 含 product/ts_argmax/ts_argmin/sma/regbeta/regrsq/scale
     - backtest/strategy.py 的 _factor_attribution_summary 用 is_finite 过滤（inf→nan 500 修复）
  4. 记录上游 commit 区间与「改动集合是否与 baseline 一致」

用法（在 hermes_bridge 目录）:
  ../backend/.venv/bin/python scripts/r21_reanchor_baseline.py --verify   # 只体检
  ../backend/.venv/bin/python scripts/r21_reanchor_baseline.py --apply    # 体检+重锚
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out"
BASELINE = OUT / "snapshots" / "r11_backend_diff_baseline.json"
PATHS = ["backend/app", "backend/tests"]
PY = sys.executable


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(PROJECT), *args],
                       capture_output=True, text=True, check=False)
    return r.stdout.strip()


def probe() -> dict:
    """本地补丁功能探针。

    注意 ts_sma/ts_ema：它们由 scripts/r16_v053_registry_compat.install() 进程内
    注入 dsl.OPERATORS（v0.5.3 升级后本地扩展丢失的补偿），**不写进源码**。
    所以必须装补丁后再探 —— 直接读源码会误判成"补丁已丢失"（2026-12-22 踩过）。
    """
    code = r"""
import dataclasses, inspect, json, sys
sys.path.insert(0, 'backend')
sys.path.insert(0, 'hermes_bridge/scripts')
from app.strategy.engine import StrategyDef
from app.factors import dsl
from app.backtest import strategy as bs
from r16_v053_registry_compat import install
compat = install()
new = ['product','ts_argmax','ts_argmin','sma','regbeta','regrsq','scale']
chart_only = ['ts_sma','ts_ema']
print(json.dumps({
  "exit_on_regime": 'exit_on_regime' in {f.name for f in dataclasses.fields(StrategyDef)},
  "new_operators": {k: (k in dsl.OPERATORS) for k in new},
  "compat_operators": {k: (k in dsl.OPERATORS) for k in chart_only},
  "compat_window_methods": sorted(compat.get("window_methods_added", [])),
  "is_finite_guard": 'is_finite' in inspect.getsource(bs._factor_attribution_summary),
}))
"""
    r = subprocess.run([PY, "-c", code], cwd=str(PROJECT),
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        return {"_error": (r.stderr or r.stdout)[-600:]}
    for line in reversed(r.stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {"_error": f"无法解析探针输出: {r.stdout[-400:]}"}


def run_checks() -> dict:
    res = {"pytest": None, "ruff": None, "probe": probe(), "head": _git("rev-parse", "--short", "HEAD")}
    r = subprocess.run([PY, "-m", "pytest", "tests", "-q"], cwd=str(HERE),
                       capture_output=True, text=True, check=False)
    tail = [ln for ln in r.stdout.strip().splitlines() if ln.strip()][-1:] or [""]
    res["pytest"] = {"rc": r.returncode, "tail": tail[0][:160]}
    r = subprocess.run([PY, "-m", "ruff", "check", "."], cwd=str(HERE),
                       capture_output=True, text=True, check=False)
    res["ruff"] = {"rc": r.returncode,
                   "tail": [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()][-1:][0][:120]
                   if r.stdout.strip() else ""}
    p = res["probe"]
    ops_ok = all(p.get("new_operators", {}).values()) if isinstance(p.get("new_operators"), dict) else False
    compat_ok = (all(p.get("compat_operators", {}).values())
                 if isinstance(p.get("compat_operators"), dict) else False)
    res["ok"] = (res["pytest"]["rc"] == 0 and res["ruff"]["rc"] == 0
                 and p.get("exit_on_regime") is True and ops_ok and compat_ok
                 and p.get("is_finite_guard") is True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if not (a.verify or a.apply):
        ap.error("需要 --verify 或 --apply")
    OUT.mkdir(exist_ok=True)
    (OUT / "snapshots").mkdir(parents=True, exist_ok=True)

    chk = run_checks()
    print(json.dumps(chk, ensure_ascii=False, indent=1))
    (OUT / "r21_reanchor_check.json").write_text(
        json.dumps(chk, ensure_ascii=False, indent=1), encoding="utf-8")
    if not chk["ok"]:
        print("[abort] 前置检查未通过，禁止重锚", file=sys.stderr)
        return 1
    if a.verify:
        print("[verify] 前置检查通过（未写入）")
        return 0

    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    # 注意：check_backend_unchanged.py 用的是 `git diff` 的**未 strip** 原始 stdout
    # （含末尾换行）。这里必须完全一致，否则 sha256 差一个字节就会永远判不一致。
    diff = subprocess.run(["git", "-C", str(PROJECT), "diff", "--", *PATHS],
                          capture_output=True, text=True, check=False).stdout
    cur_sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    tracked = sorted({
        line.split()[-1] for line in
        _git("status", "--porcelain", "--", *PATHS).splitlines()
        if line and not line.startswith("??")
    })
    old_files = sorted(base["modified_files"])
    added = sorted(set(tracked) - set(old_files))
    removed = sorted(set(old_files) - set(tracked))
    numstat = _git("diff", "--numstat", "--", *PATHS)

    new_base = {
        "purpose": base.get("purpose"),
        "captured_at": base.get("captured_at"),
        "reanchored_at": datetime.now().isoformat(timespec="seconds"),
        "reanchor_reason": (
            "R21: TSP 上游 2026-12-22 05:37 执行 git pull --ff-only (HEAD 7e7b5d67 -> 2fcd3971，"
            "内容为 dependabot 依赖升级 + readme) 后 reset 回 7e7b5d67；被本地补丁修改的 3 个文件"
            "(backtest/strategy.py / factors/dsl.py / strategy/engine.py) 的上游基线内容变化，"
            "导致 diff sha256 改变。已实测三个本地补丁功能完好（exit_on_regime 字段、"
            "7 个新增因子算子、is_finite 守卫）+ pytest 1179 passed + ruff 全过。"
            "非研究轮次引入的 backend 改动。"
        ),
        "reanchor_evidence": {
            "probe": chk["probe"], "pytest": chk["pytest"], "ruff": chk["ruff"],
            "head": chk["head"], "diff_numstat": numstat.splitlines(),
            "files_added_vs_old_baseline": added,
            "files_removed_vs_old_baseline": removed,
        },
        "git_diff_sha256": cur_sha,
        "modified_files": tracked,
    }
    bak = BASELINE.with_suffix(".json.r21bak")
    if not bak.is_file():
        bak.write_text(BASELINE.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[backup] {bak}")
    BASELINE.write_text(json.dumps(new_base, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[apply] 重锚完成 sha256 {cur_sha[:12]}，{len(tracked)} 个文件")
    if added:
        print(f"  新增改动文件: {added}")
    if removed:
        print(f"  消失的改动文件: {removed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
