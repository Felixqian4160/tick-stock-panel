"""验证第 9 个工具 run_backtest（经 MCP stdio 真实调用）。"""
import json
import subprocess
from pathlib import Path

HERE = Path("/media/felix/f/quant/tsp/tick-stock-panel/mcp-server")
PY = str(HERE / ".venv/bin/python")
LAUNCH = str(HERE / "launch.py")


def rpc(proc, msg):
    assert proc.stdin and proc.stdout
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    return json.loads(line) if line else {"error": "no response"}


proc = subprocess.Popen([PY, LAUNCH], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True, bufsize=1)

rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
           "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                      "clientInfo": {"name": "smoke", "version": "1"}}})
assert proc.stdin
proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
proc.stdin.flush()

syms = ["000001.SZ", "600519.SH", "000002.SZ", "600036.SH", "601318.SH"]
print(f"[run_backtest] strategy=custom_boll_breakout symbols={len(syms)} days=90 ...")
r = rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
               "params": {"name": "run_backtest",
                          "arguments": {"strategy_id": "custom_boll_breakout",
                                        "symbols": syms, "days": 90}}})

res = r.get("result") or {}
is_err = res.get("isError")
content = res.get("content") or []
txt = content[0].get("text", "") if content else ""

print(f"  isError: {is_err}")
print(f"  返回长度: {len(txt)} 字符")

try:
    d = json.loads(txt)
    print(f"  顶层 keys: {list(d.keys())[:12]}")
    if d.get("error"):
        print(f"  error: {str(d['error'])[:200]}")
    st = d.get("stats") or d.get("result_summary") or d.get("summary") or {}
    if isinstance(st, dict) and st:
        for k in ["annual_return", "max_drawdown", "sharpe", "profit_factor", "n_trades", "total_return", "win_rate"]:
            if k in st:
                print(f"    {k}: {st[k]}")
    if d.get("run_id"):
        print(f"  run_id: {d['run_id']}")
except json.JSONDecodeError:
    print(f"  原始返回: {txt[:400]}")

proc.terminate()
try:
    proc.wait(timeout=5)
except subprocess.TimeoutExpired:
    proc.kill()
print("=== 完成 ===")
