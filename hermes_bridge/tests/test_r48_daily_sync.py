"""R48 每日同步检测的回归测试。

锁定不变量：
  S1 只检测不合并：脚本源码里不得出现 git merge / git pull
  S2 影响评估归类必须「先长后短」（backend/app/api/ 不能被 backend/app/ 抢走）
  S3 破坏性关键字列表非空且覆盖 schema/migrat
  S4 产物结构：fetch_ok / n_ahead / n_behind / decision 必须存在
  S5 决策必须是 not_merged（脚本永不自动合并）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r48_daily_sync as sync  # noqa: E402

OUT = HERE / "out"


def test_S1_no_merge_or_pull_in_source():
    src = (HERE / "scripts" / "r48_daily_sync.py").read_text(encoding="utf-8")
    # 只允许出现在说明/注释里；命令数组中不得出现
    for bad in ('"merge"', '"pull"', "'merge'", "'pull'"):
        assert bad not in src, f"脚本含自动合并命令 {bad}"


def test_S2_impact_classification_longest_prefix_first():
    assert sync.classify("backend/app/api/paper.py") == "API 契约"
    assert sync.classify("backend/app/strategy/paper.py") == "模拟盘引擎"
    assert sync.classify("backend/app/strategy/paper_auto.py") == "模拟盘引擎"
    assert sync.classify("backend/app/other.py") == "后端其它"
    assert sync.classify("frontend/src/App.vue") == "前端"
    assert sync.classify("unknown/path.txt") == "其它"


def test_S3_breaking_hints_present():
    assert sync.BREAKING_HINTS
    joined = " ".join(sync.BREAKING_HINTS).lower()
    for kw in ("schema", "migrat", "deprecat", "remove"):
        assert kw in joined


def test_S4_output_structure():
    p = OUT / "r48_sync_latest.json"
    if not p.is_file():
        pytest.skip("未跑过同步检测")
    d = json.loads(p.read_text(encoding="utf-8"))
    for k in ("fetch_ok", "n_ahead", "n_behind", "decision", "decision_reason",
              "impact", "contract_test", "changed_files"):
        assert k in d, f"缺字段 {k}"


def test_S5_never_auto_merged():
    p = OUT / "r48_sync_latest.json"
    if not p.is_file():
        pytest.skip("未跑过同步检测")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["decision"] == "not_merged", "脚本永不自动合并"
    assert d["decision_reason"], "必须写清不合并的理由"


def test_S6_log_is_append_only_jsonl():
    p = OUT / "r48_sync_log.jsonl"
    if not p.is_file():
        pytest.skip("未跑过同步检测")
    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert lines, "日志为空"
    for ln in lines:
        rec = json.loads(ln)  # 每行必须是合法 JSON
        assert "checked_at" in rec and "local_head" in rec
