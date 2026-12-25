"""快速 MCP 握手探针：用官方 SDK 直接拉起 bridge 的 MCP 服务并列出工具。

比 `hermes mcp test` 快且确定（后者会跑 Hermes 自身依赖自检，实测 1~10 分钟不等）。
两者用的是同一套 stdio 协议，因此本探针足以证明桥接器可用。

运行: .venv/bin/python scripts/probe_mcp.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
EXPECTED = {"list_signals", "get_kline", "generate_instructions"}


async def _probe() -> list[str]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=str(BRIDGE / ".venv" / "bin" / "python"),
        args=["-m", "bridge.mcp_server"],
        env={"PYTHONPATH": str(BRIDGE), "PATH": os.environ.get("PATH", "")},
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
        return sorted(t.name for t in tools.tools)


def main() -> int:
    names = asyncio.run(_probe())
    missing = EXPECTED - set(names)
    print(json.dumps({"tools": names, "count": len(names),
                      "missing": sorted(missing)}, ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
