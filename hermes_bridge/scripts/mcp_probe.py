"""MCP 客户端探测：必须用 bridge 自己的 venv 运行（`mcp` SDK 只装在那里）。

为什么单独一个脚本而不是在测试里 import mcp：

  `requirements.txt` 明确「backend/.venv 是 TSP 生产环境，本工程只读调用它，
  不往里装东西」。因此测试进程（跑在 backend/.venv 下）**不可能也不应该**拥有
  `mcp`。原先两个集成测试在测试进程内 `from mcp import ClientSession`，之所以
  能通过，纯粹是因为开发 shell 的 `PYTHONPATH` 偶然指向了别的 venv ——
  换成 cron 的最小环境立刻报 `ModuleNotFoundError: No module named 'mcp'`
  （实测：`env -i PATH=/usr/bin:/bin pytest` 两个测试失败）。

  把 SDK 的使用放到 bridge venv 里执行，依赖归属就与 requirements.txt 一致：
  `mcp` 装在 `.venv`，测试进程只需要 subprocess + json。

用法（由测试调用，不面向人）：

    .venv/bin/python scripts/mcp_probe.py list_signals
    .venv/bin/python scripts/mcp_probe.py get_kline 000001.SZ 20

输出：单行 JSON（成功与失败都是 JSON，退出码 0/1 分别对应）。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[1]
PYTHON = str(BRIDGE_DIR / ".venv" / "bin" / "python")


def _server_env() -> dict:
    """MCP 服务子进程的环境：只要 PYTHONPATH 与 PATH。

    不继承 HOME/PYTHONPATH 等外部变量，避免「开发机能跑、cron 跑不了」。
    """
    return {
        "PYTHONPATH": str(BRIDGE_DIR),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONUNBUFFERED": "1",
    }


async def _session():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=PYTHON,
        args=["-m", "bridge.mcp_server"],
        env=_server_env(),
    )
    return stdio_client, params, ClientSession


async def probe_list_signals() -> dict:
    stdio_client, params, session_cls = await _session()
    async with stdio_client(params) as (read, write), session_cls(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()
        res = await session.call_tool("list_signals", {"enabled_only": True})
        return {
            "tool_names": [t.name for t in tools.tools],
            "payload": json.loads(res.content[0].text if res.content else "{}"),
        }


async def probe_get_kline(symbol: str, days: int) -> dict:
    stdio_client, params, session_cls = await _session()
    async with stdio_client(params) as (read, write), session_cls(read, write) as session:
        await session.initialize()
        res = await session.call_tool("get_kline", {"symbol": symbol, "days": days})
        return {"payload": json.loads(res.content[0].text)}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(json.dumps({"ok": False, "error": "usage: mcp_probe.py list_signals|get_kline [symbol] [days]"}))
        return 1
    cmd = argv[1]
    try:
        if cmd == "list_signals":
            out = asyncio.run(probe_list_signals())
        elif cmd == "get_kline":
            symbol = argv[2] if len(argv) > 2 else "000001.SZ"
            days = int(argv[3]) if len(argv) > 3 else 20
            out = asyncio.run(probe_get_kline(symbol, days))
        else:
            print(json.dumps({"ok": False, "error": f"unknown command {cmd}"}))
            return 1
    except Exception as exc:  # noqa: BLE001 - 任何失败都必须以 JSON 报出，不能静默
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, **out}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
