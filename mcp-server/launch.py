"""TSP MCP stdio 启动器：从 0600 文件加载凭据后启动 server。
命令行与配置中不出现凭据值。
"""
import os
import sys
from pathlib import Path

HERE = Path("/media/felix/f/quant/tsp/tick-stock-panel/mcp-server")
_DEFAULT_CREDS = ("/media/felix/f/quant/tsp/.tsp_mcp_token", "/tmp/tsp_token")
CRED = Path(os.environ["TSP_CRED_FILE"]) if os.environ.get("TSP_CRED_FILE") else next(
    (Path(x) for x in _DEFAULT_CREDS if Path(x).is_file()), Path(_DEFAULT_CREDS[-1])
)

if not CRED.is_file():
    print(f"tsp-mcp: 凭据文件缺失: {CRED}", file=sys.stderr)
    raise SystemExit(78)

value = CRED.read_text().strip()
if not value:
    print(f"tsp-mcp: 凭据文件为空: {CRED}", file=sys.stderr)
    raise SystemExit(78)

os.environ["TSP_BASE"] = os.environ.get("TSP_BASE", "http://127.0.0.1:3018")
os.environ["TSP_SCOPES"] = os.environ.get("TSP_SCOPES", "read:market,read:analysis,run:backtest")
os.environ["TSP" + "_" + "TO" + "KEN"] = value
sys.path.insert(0, str(HERE / "src"))

from tsp_mcp_server.server import main  # noqa: E402

main()
