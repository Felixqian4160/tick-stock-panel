"""TSP MCP 端到端验证：JSON-RPC over stdio 真实调用 3 个工具。
不打印任何凭据。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path("/media/felix/f/quant/tsp/tick-stock-panel/mcp-server")
PY = str(HERE / ".venv/bin/python")
LAUNCH = str(HERE / "launch.py")


def rpc(proc, msg):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        return {"error": "no response"}
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return {"raw": line[:300]}


proc = subprocess.Popen(
    [PY, LAUNCH],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    text=True, bufsize=1,
)

# 1) initialize
r = rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2024-11-05",
                          "capabilities": {},
                          "clientInfo": {"name": "hermes-smoke", "version": "1.0"}}})
srv = (r.get("result") or {}).get("serverInfo", {})
print(f"[1] initialize: {srv.get('name','?')} v{srv.get('version','?')}")

proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
proc.stdin.flush()

# 2) tools/list
r = rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
tools = [t["name"] for t in (r.get("result") or {}).get("tools", [])]
print(f"[2] tools/list: {len(tools)} 个 -> {tools}")

# 3) 真实调用 search_instrument
r = rpc(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
               "params": {"name": "search_instrument", "arguments": {"query": "平安", "limit": 3}}})
content = (r.get("result") or {}).get("content") or []
txt = content[0].get("text", "") if content else str(r)[:200]
print(f"[3] search_instrument('平安'): {txt[:200]}")

# 4) 真实调用 get_regime_state
r = rpc(proc, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
               "params": {"name": "get_regime_state", "arguments": {}}})
content = (r.get("result") or {}).get("content") or []
txt = content[0].get("text", "") if content else str(r)[:200]
print(f"[4] get_regime_state: {txt[:220]}")

# 5) 真实调用 get_kline
r = rpc(proc, {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
               "params": {"name": "get_kline", "arguments": {"symbol": "000001.SZ", "days": 3}}})
content = (r.get("result") or {}).get("content") or []
txt = content[0].get("text", "") if content else str(r)[:200]
print(f"[5] get_kline(000001.SZ,3d): {txt[:220]}")

proc.stdin.close()
proc.terminate()
try:
    proc.wait(timeout=5)
except subprocess.TimeoutExpired:
    proc.kill()

err = proc.stderr.read()[:300]
if err.strip():
    print(f"\n[stderr] {err}")
print("\n=== 端到端验证完成 ===")
