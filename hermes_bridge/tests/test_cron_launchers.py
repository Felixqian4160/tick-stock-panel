# ruff: noqa: N802
"""Hermes cron 启动器的契约测试。

背景：Hermes cron 的 `script` 只能相对 `HERMES_HOME/scripts/` 解析，不能指向项目目录。
因此启动器必须部署到项目外，而判定逻辑必须留在项目内 —— 这构成一个「两份代码」的
隐式不变量，最容易分叉。本测试把该不变量显式化：

C1 项目内权威副本存在且可编译（部署源不丢）
C2 部署副本存在时与权威副本逐字节一致（漂移即失败）
C3 启动器不调 LLM（无 openai/anthropic/llm 等 import）
C4 启动器对 TSP 只读（无 method=POST/PUT/DELETE、无下单函数名）
C5 启动器不含判定逻辑（阈值常量必须在项目内 scripts/r50_monitor_gate.py，不在启动器）
C6 心跳文件路径落在项目 hermes_bridge/out/ 内（不得写到项目外）
C7 启动器以 backend/.venv 解释器与 hermes_bridge cwd 调子脚本（复现口径固定）
"""

import hashlib
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent
REPO_LAUNCHERS = BRIDGE / "cron_launchers"
DEPLOYED_DIR = Path.home() / ".hermes/profiles/buffett/scripts"

LAUNCHERS = ("hb_r48_daily_sync.py", "hb_r50_monitor_gate.py", "hb_r21_daily_refresh.py")


def _read(name: str) -> str:
    p = REPO_LAUNCHERS / name
    return p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- C1
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C1_repo_copy_exists_and_compiles(name):
    p = REPO_LAUNCHERS / name
    assert p.is_file(), f"权威副本缺失: {p}"
    compile(p.read_text(encoding="utf-8"), str(p), "exec")


# ---------------------------------------------------------------- C2
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C2_deployed_copy_matches_repo_copy(name):
    dep = DEPLOYED_DIR / name
    if not dep.is_file():
        pytest.skip(f"未部署（预期：cron 注册待用户批准）: {dep}")
    a = hashlib.sha256((REPO_LAUNCHERS / name).read_bytes()).hexdigest()
    b = hashlib.sha256(dep.read_bytes()).hexdigest()
    assert a == b, (
        f"部署副本与权威副本已分叉: {dep}\n"
        f"  权威 {a[:16]} / 部署 {b[:16]}\n"
        f"  修复：cp hermes_bridge/cron_launchers/{name} {DEPLOYED_DIR}/"
    )


# ---------------------------------------------------------------- C3
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C3_no_llm_imports(name):
    src = _read(name)
    bad = re.findall(r"^\s*(?:import|from)\s+(openai|anthropic|llama_index|langchain)", src, re.M)
    assert not bad, f"{name} 出现 LLM 依赖: {bad}"


# ---------------------------------------------------------------- C4
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C4_tsp_is_read_only(name):
    src = _read(name)
    assert "method=POST" not in src and "method='POST'" not in src
    assert "method=PUT" not in src and "method=DELETE" not in src
    for fn in ("place_order", "cancel_order", "submit_order", "transfer_cash"):
        assert fn not in src, f"{name} 出现写操作 {fn}"


# ---------------------------------------------------------------- C5
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C5_no_decision_logic_duplicated(name):
    """阈值/判定必须留在项目内脚本；启动器只做路径+解释器+心跳+输出裁剪。"""
    src = _read(name)
    for token in ("nav_drawdown_warn", "nav_drawdown_crit", "cash_idle_days", "TH = {"):
        assert token not in src, f"{name} 复制了判定逻辑（{token}），应只在 scripts/ 内"
    assert ("scripts/r4" in src or "scripts/r5" in src
            or "scripts/r21" in src), f"{name} 未引用项目内脚本"


# ---------------------------------------------------------------- C6
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C6_heartbeat_path_inside_project(name):
    src = _read(name)
    m = re.search(r'HEARTBEAT\s*=\s*f?"([^"]+)"', src)
    assert m, f"{name} 缺少 HEARTBEAT 常量"
    raw = m.group(1)
    # 允许 f-string 形式 f"{BRIDGE}/out/..."；两种写法都必须落在项目的 out/ 下
    assert raw.endswith("/out/cron_heartbeat.jsonl"), raw
    assert "hermes_bridge" in raw or "{BRIDGE}" in raw, raw
    repo_m = re.search(r'REPO\s*=\s*"([^"]+)"', src)
    assert repo_m, f"{name} 缺少 REPO 常量"
    assert repo_m.group(1).endswith("tick-stock-panel"), repo_m.group(1)
    bridge_m = re.search(r'BRIDGE\s*=\s*f?"([^"]+)"', src)
    assert bridge_m and "hermes_bridge" in bridge_m.group(1), bridge_m


# ---------------------------------------------------------------- C7
@pytest.mark.parametrize("name", LAUNCHERS)
def test_C7_interpreter_and_cwd_pinned(name):
    src = _read(name)
    assert 'backend/.venv/bin/python' in src, f"{name} 未固定解释器"
    assert "cwd=BRIDGE" in src, f"{name} 未固定 cwd（out/ 会落到项目外）"
    assert "TICK_HEAVY_MIN_AVAILABLE_BYTES" in src, f"{name} 未固定重负载闸门变量"


# ---------------------------------------------------------------- 附：README 与调度口径
def test_README_records_pending_schedule():
    txt = (REPO_LAUNCHERS / "README.md").read_text(encoding="utf-8")
    assert "weekdays at 9:05" in txt or "工作日 09:05" in txt
    assert "工作日 16:00" in txt
    assert "PASS_WITH_GAPS" in txt, "README 必须声明定时触发尚未生效"
