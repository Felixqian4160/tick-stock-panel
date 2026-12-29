# ruff: noqa: N802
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


def test_S7_contract_env_strips_ambient_pythonpath(monkeypatch):
    """契约测试的环境必须剥掉 PYTHONPATH / PYTHONHOME（确定性）。

    事故：R48 首次调度触发时契约测试 rc=1（2 个 MCP 集成测试失败），手动复跑却全绿。
    真因是契约测试继承调用者的 `PYTHONPATH` —— 开发 shell 指向另一个含 `mcp` 的 venv，
    cron 的最小环境没有。修法有两层：测试不再在进程内 import mcp（见
    test_integration_mcp.test_mcp_tests_do_not_import_sdk_in_test_process），
    以及本函数锁住的「启动契约测试时显式清环境」。
    """
    monkeypatch.setenv("PYTHONPATH", "/tmp/should-be-stripped")
    monkeypatch.setenv("PYTHONHOME", "/tmp/should-be-stripped")
    env = sync.contract_env()
    assert "PYTHONPATH" not in env, "契约测试不得继承 PYTHONPATH（会导致假失败/假通过）"
    assert "PYTHONHOME" not in env
    assert env.get("TICK_HEAVY_MIN_AVAILABLE_BYTES") == "0", "重负载闸门必须固定"


def test_S8_mcp_sdk_owned_by_bridge_venv_only():
    """`mcp` 属于 bridge 自己的 .venv（requirements.txt），不得要求 backend/.venv 有。

    这条把「依赖归属」写成断言：如果哪天有人为了跑测试往 backend/.venv 装 mcp，
    就违反 requirements.txt 里「backend 是生产环境、不往里装东西」的约定。
    """
    probe = HERE / "scripts" / "mcp_probe.py"
    assert probe.is_file(), "缺少 scripts/mcp_probe.py（MCP SDK 的唯一合法入口）"
    src = probe.read_text(encoding="utf-8")
    assert "BRIDGE_DIR / \".venv\" / \"bin\" / \"python\"" in src, "探测脚本必须用 bridge .venv 解释器"
    req = (HERE / "requirements.txt").read_text(encoding="utf-8")
    assert "mcp" in req, "mcp 必须在 bridge requirements.txt 里声明"
