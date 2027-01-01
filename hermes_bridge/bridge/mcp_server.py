"""项目内 MCP 服务端（stdio）：把 TSP 信号库 / 行情 / 指令生成暴露给 Hermes。

与 TSP 自带的 mcp-server 区别：
- 不需要 TSP_TOKEN（走本机回环只读接口），因此无任何密钥依赖；
- 新增了信号库与「结构化指令清单」两个能力。

运行: python -m bridge.mcp_server   (stdio)
"""
from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from .planner import Limits
from .runner import load_pool, run
from .tsp_client import DEFAULT_BASE, TspClient, TspError

mcp = MCPServer(
    "hermes-bridge",
    instructions=(
        "TSP 信号库与行情只读桥。generate_instructions 产出的指令清单**只输出不下单**，"
        "执行需人工确认。signal_source 可用 TSP 信号库反查。"
    ),
)


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


@mcp.tool()
def list_signals(enabled_only: bool = True) -> str:
    """读取 TSP 信号库（自定义信号定义）：id / 名称 / 方向 / 列名 / 条件。"""
    try:
        raw = TspClient().signals()
    except TspError as e:
        return _dumps({"ok": False, "error": str(e)})
    items = [s for s in raw if s.get("enabled", True)] if enabled_only else raw
    return _dumps({
        "ok": True,
        "count": len(items),
        "signals": [
            {"id": s.get("id"), "name": s.get("name"), "kind": s.get("kind"),
             "timeframe": s.get("timeframe"), "column": s.get("column"),
             "conditions": s.get("conditions")}
            for s in items
        ],
    })


@mcp.tool()
def get_kline(symbol: str, days: int = 30) -> str:
    """读取 TSP 单标日K（前复权 + enrich 指标）。"""
    try:
        rows = TspClient().daily(symbol, days=days)
    except TspError as e:
        return _dumps({"ok": False, "error": str(e)})
    keep = ("symbol", "date", "open", "high", "low", "close", "volume",
            "amount", "change_pct", "turnover_rate")
    return _dumps({"ok": True, "count": len(rows),
                   "rows": [{k: r.get(k) for k in keep if k in r} for r in rows]})


@mcp.tool()
def generate_instructions(
    as_of: str = "",
    positions_json: str = "{}",
    max_symbols: int = 30,
    max_total_ratio: float = 1.0,
    max_positions: int = 30,
) -> str:
    """按给定日期与持仓，生成结构化操作指令清单（只输出，不下单）。

    as_of 为空取最新交易日；positions_json 形如 {"000001.SZ": 0.1}。
    每条指令含 symbol/action/qty_ratio/signal_source/strategy_version/timestamp。
    """
    try:
        positions = json.loads(positions_json or "{}")
        if not isinstance(positions, dict):
            return _dumps({"ok": False, "error": "positions_json 必须是对象"})
    except ValueError as e:
        return _dumps({"ok": False, "error": f"positions_json 解析失败: {e}"})
    try:
        res = run(
            as_of=as_of or None,
            base_url=DEFAULT_BASE,
            pool=load_pool()[:max_symbols],
            positions={str(k): float(v) for k, v in positions.items()},
            limits=Limits(max_total_ratio=max_total_ratio, max_positions=max_positions),
        )
    except TspError as e:
        return _dumps({"ok": False, "error": str(e)})
    return _dumps({"ok": True, "result": json.loads(res.payload.model_dump_json())})


def main() -> None:
    mcp.run()  # stdio 传输


if __name__ == "__main__":
    main()
