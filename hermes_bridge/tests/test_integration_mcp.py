"""集成测试：真实调用 TSP。

覆盖任务要求的三个集成项：
(a) MCP 真实调用 TSP 返回非空信号
(b) 给定信号 + 持仓文件，输出指令格式通过 schema 校验
(c) 重复信号被去重、超仓位上限被截断
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
from pathlib import Path

import pytest

from bridge.planner import Limits, build_instructions
from bridge.runner import load_pool, run
from bridge.schema import Instruction
from bridge.tsp_client import DEFAULT_BASE, TspClient, TspError

BRIDGE_DIR = Path(__file__).resolve().parents[1]
PYTHON = str(BRIDGE_DIR / ".venv" / "bin" / "python")
SMALL_POOL = ["000001.SZ", "000002.SZ", "000063.SZ", "000100.SZ", "000157.SZ",
              "000166.SZ", "000333.SZ", "000338.SZ", "000425.SZ", "000538.SZ",
              "000568.SZ", "000596.SZ", "000625.SZ", "000651.SZ", "000725.SZ",
              "000768.SZ", "000776.SZ", "000783.SZ", "000786.SZ", "000792.SZ"]


def _require_tsp() -> None:
    if not TspClient().health():
        pytest.fail(f"TSP 不可用 ({DEFAULT_BASE})，集成测试无法进行")


# ── (a) MCP 真实调用 ────────────────────────────────────
# 为什么要走 scripts/mcp_probe.py 而不是在测试进程里 import mcp：
#   requirements.txt 规定「backend/.venv 是 TSP 生产环境，本工程只读调用它，不往里装东西」，
#   所以测试进程（跑在 backend/.venv 下）没有 mcp。原写法能通过只是因为开发 shell 的
#   PYTHONPATH 偶然指向了别处的 venv；cron 的最小环境下实测报
#   `ModuleNotFoundError: No module named 'mcp'`（R48 契约测试 rc=1 的真因）。
#   现在 SDK 只在 bridge 自己的 .venv 里用，与依赖归属一致。
PROBE = BRIDGE_DIR / "scripts" / "mcp_probe.py"


def _probe(*argv: str) -> dict:
    """在干净子环境里跑 MCP 探测，返回解析后的 JSON。"""
    proc = subprocess.run(
        [PYTHON, str(PROBE), *argv],
        cwd=BRIDGE_DIR,
        capture_output=True,
        text=True,
        timeout=180,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "")},
    )
    tail = (proc.stdout or "").strip().splitlines()
    assert tail, f"探测无输出 rc={proc.returncode} stderr={proc.stderr[-400:]}"
    out = json.loads(tail[-1])
    assert out.get("ok") is True, out
    return out


@pytest.mark.need_tsp
def test_mcp_list_signals_returns_non_empty():
    """经 MCP stdio 协议真实调用 TSP 信号库，必须拿到非空信号。"""
    _require_tsp()

    out = _probe("list_signals")
    tool_names = out["tool_names"]
    assert "list_signals" in tool_names
    assert "generate_instructions" in tool_names

    payload = out["payload"]
    assert payload.get("ok") is True, payload
    assert payload["count"] > 0
    ids = [s["id"] for s in payload["signals"]]
    assert ids and all(isinstance(i, str) and i for i in ids)


@pytest.mark.need_tsp
def test_mcp_get_kline_returns_market_data():
    """MCP 读行情（任务要求「信号库与行情」两条都要通）。"""
    _require_tsp()

    payload = _probe("get_kline", "000001.SZ", "20")["payload"]
    assert payload["ok"] is True
    assert payload["count"] > 0
    assert payload["rows"][-1]["close"] > 0


def test_mcp_tests_do_not_import_sdk_in_test_process():
    """回归锁：测试进程内不得 `import mcp`（用 AST，不靠字符串匹配）。

    这条不变量踩过真实事故 —— 测试进程里 import mcp 只有开发 shell 能过
    （`PYTHONPATH` 偶然指向别处的 venv），cron 的最小环境立刻
    `ModuleNotFoundError: No module named 'mcp'`，导致 R48 契约测试假失败（rc=1）。
    `mcp` 只属于 bridge 自己的 `.venv`，因此任何 tests/ 下的模块都不得直接 import 它，
    需要时走 scripts/mcp_probe.py（由 `.venv/bin/python` 执行）。
    """
    offenders = []
    for py in sorted(Path(__file__).resolve().parent.glob("*.py")):
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except SyntaxError:  # 语法错由别的测试负责
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for nm in names:
                if nm == "mcp" or nm.startswith("mcp."):
                    offenders.append(f"{py.name}:{getattr(node, 'lineno', '?')} import {nm}")
    assert not offenders, (
        "tests/ 下不得直接 import mcp（cron 环境没有该包）：\n  " + "\n  ".join(offenders)
        + "\n修复：改走 scripts/mcp_probe.py，由 bridge 的 .venv 执行。"
    )



# ── (b) 信号 + 持仓文件 → 指令通过 schema 校验 ───────────
@pytest.mark.need_tsp
def test_cli_output_passes_schema_with_positions_file(tmp_path):
    """给定真实信号与持仓文件，CLI 产出的每条指令都必须通过 Instruction 校验。"""
    _require_tsp()
    pos = tmp_path / "positions.json"
    pos.write_text(json.dumps({"000001.SZ": 0.12, "000002.SZ": 0.08}), encoding="utf-8")
    out = tmp_path / "instructions.json"

    proc = subprocess.run(
        [PYTHON, "-m", "bridge.cli", "--max-symbols", "20", "--positions", str(pos),
         "--out", str(out), "--quiet"],
        cwd=BRIDGE_DIR, capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout[-800:]} stderr={proc.stderr[-800:]}"
    assert "Traceback" not in proc.stderr

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["as_of"], "as_of 不能为空"
    assert payload["instructions"], "应至少产出 1 条指令"

    for raw in payload["instructions"]:
        ins = Instruction.model_validate(raw)   # 逐条 schema 校验
        assert ins.strategy_version, "每条指令必须有 strategy_version"
        assert ins.signal_source.startswith("tsp:")
        assert ins.qty_ratio > 0 or ins.action == "hold"


@pytest.mark.need_tsp
def test_instructions_are_traceable_to_signal_library():
    """signal_source 必须能在 TSP 信号库按 id 反查到。"""
    _require_tsp()
    res = run(pool=SMALL_POOL, max_symbols=len(SMALL_POOL), limits=Limits(max_positions=10))
    assert res.payload.instructions, "应至少产出 1 条指令"
    library = {s["id"] for s in TspClient().signals()}
    for ins in res.payload.instructions:
        sid = ins.signal_source.split(":", 2)[2]
        assert sid in library, f"{sid} 不在 TSP 信号库中"


# ── (c) 去重 + 超仓位上限截断 ────────────────────────────
@pytest.mark.need_tsp
def test_real_signals_deduped_and_truncated():
    """用真实信号构造重复项，并压下仓位上限，两条规则必须同时生效。"""
    _require_tsp()
    res = run(pool=SMALL_POOL, max_symbols=len(SMALL_POOL), limits=Limits(max_positions=5))
    real = res.payload.instructions
    assert real, "应至少产出 1 条指令"

    first = real[0]
    sid = first.signal_source.split(":", 2)[2]
    hit = {"symbol": first.symbol, "signal_id": sid, "name": first.name,
           "price_ref": first.price_ref, "rank": 1, "ts": "2026-12-16"}
    ins, stats, _ = build_instructions(
        as_of="2026-12-16",
        entries=[hit, dict(hit)],          # 完全重复
        exits=[], positions={},
        versions={sid: first.strategy_version},
        limits=Limits(max_positions=5),
    )
    assert len(ins) == 1
    assert stats["deduped"] == 1

    # 超上限：40 个候选压到 5
    many = [{"symbol": f"{i:06d}.SZ", "signal_id": sid, "rank": i,
             "price_ref": 10.0, "ts": "2026-12-16"} for i in range(1, 41)]
    ins2, stats2, _ = build_instructions(
        as_of="2026-12-16", entries=many, exits=[], positions={},
        versions={sid: first.strategy_version},
        limits=Limits(max_positions=5),
    )
    assert len(ins2) == 5
    assert stats2["truncated_by_position_cap"] == 35
    assert sum(i.qty_ratio for i in ins2) <= 1.0 + 1e-9


@pytest.mark.need_tsp
def test_portfolio_constraints_with_oversized_position():
    """A3 实盘持仓集成：>20% 单票时四条约束必须同时成立。

    用真实 TSP 信号跑一次（600519.SH 在 2026-12-16 命中跌破MA10 与 MACD死叉）：
      1) 卖出额度 = 实际持仓（0.25，不被 20% 上限钳住）
      2) 买入单票 <= 20%
      3) 买卖冲突时卖出优先（同一标的不同时买）
      4) 同一标的只卖一次（两条卖出信号合并）
    """
    _require_tsp()
    pool = ["600519.SH", "000001.SZ", "000002.SZ", "000063.SZ", "000100.SZ",
            "000157.SZ", "000166.SZ", "000333.SZ", "000338.SZ", "000425.SZ",
            "000538.SZ", "000568.SZ", "000596.SZ", "000625.SZ", "000651.SZ"]
    positions = {"600519.SH": 0.25, "000002.SZ": 0.04}

    res = run(pool=pool, positions=positions, limits=Limits(max_positions=10))
    ins = res.payload.instructions
    assert ins, "应至少产出 1 条指令"

    buys = [i for i in ins if i.action == "buy"]
    sells = [i for i in ins if i.action == "sell"]

    # 1) 卖出额度 = 实际持仓（可以超过 20% 的单票上限）
    for i in sells:
        assert i.qty_ratio == pytest.approx(positions[i.symbol]), (
            f"{i.symbol} 卖出 {i.qty_ratio} != 实际持仓 {positions[i.symbol]}"
        )
    if not any(i.symbol == "600519.SH" for i in sells):
        pytest.skip("实盘信号随日期漂移：当日 600519.SH 无卖出信号，"
                    "无法验证超额持仓清仓（2026-12-16 的跌破MA10/MACD死叉已过期）")
    assert any(i.symbol == "600519.SH" and i.qty_ratio > 0.20 for i in sells), "大仓位必须能全额卖出"

    # 2) 买入受 20% 单票上限
    assert all(i.qty_ratio <= 0.20 + 1e-9 for i in buys), "买入单票超过 20%"

    # 3) 冲突时卖出优先
    assert not ({i.symbol for i in sells} & {i.symbol for i in buys}), "同一标的既卖又买"

    # 4) 同一标的只卖一次
    sold = [i.symbol for i in sells]
    assert len(sold) == len(set(sold)), f"同一标的被卖多次: {sold}"

    # 卖出释放的额度应让买入总量可继续占用组合
    assert sum(i.qty_ratio for i in buys) <= 1.0 + 1e-9


@pytest.mark.need_tsp
def test_same_symbol_two_exit_signals_merged_in_real_run():
    """A3 补充：茅台同日命中两条卖出信号，真实链路也必须只出一条卖出。"""
    _require_tsp()
    res = run(pool=["600519.SH"], positions={"600519.SH": 0.25},
              limits=Limits(max_positions=5))
    sells = [i for i in res.payload.instructions if i.action == "sell"]
    if not sells:
        pytest.skip("实盘信号随日期漂移：当日 600519.SH 无卖出信号，无法验证去重")
    assert len(sells) == 1, f"应只卖一次，实际 {len(sells)} 条"
    assert sells[0].qty_ratio == pytest.approx(0.25)


def test_pool_file_is_813_symbols():
    """股票池来自 TSP 的 universe_813.json（只读）。"""
    pool = load_pool()
    assert len(pool) == 813
    assert all(s.endswith((".SZ", ".SH", ".BJ")) for s in pool)


def test_tsp_errors_are_readable():
    """TSP 不可达时给出可读错误而不是 traceback。"""
    client = TspClient(base_url="http://127.0.0.1:1", timeout=2)
    with pytest.raises(TspError):
        client.signals()


def test_timeout_surfaces_as_tsp_error():
    """回归：请求超时必须抛 TspError（可读），不能把裸 socket.timeout 冒到 CLI。"""
    client = TspClient(base_url="http://10.255.255.1:9", timeout=0.5)
    with pytest.raises(TspError):
        client.signals()


def test_positions_file_ignores_comment_keys(tmp_path):
    """回归：示例持仓文件带 `_说明` 注释键，不能被当成标的解析而崩溃。"""
    from bridge.cli import _load_positions

    p = tmp_path / "positions.json"
    p.write_text(json.dumps({
        "_说明": "注释键，应被忽略",
        "000001.SZ": 0.06,
        "600519.SH": 0.05,
    }), encoding="utf-8")
    got = _load_positions(str(p))
    assert got == {"000001.SZ": 0.06, "600519.SH": 0.05}


def test_shipped_example_positions_file_parses():
    """仓库自带的 positions.example.json 必须能被解析（防止示例本身是坏的）。"""
    from bridge.cli import _load_positions

    got = _load_positions(str(BRIDGE_DIR / "positions.example.json"))
    assert got and all(0 <= v <= 1 for v in got.values())