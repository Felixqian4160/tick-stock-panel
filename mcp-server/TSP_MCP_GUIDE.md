# TSP MCP 使用指南（2026-12-02 实测通过）

## 状态

| 项 | 值 |
|---|---|
| MCP server | `tick-stock-panel` ✓ enabled（Hermes buffett profile）|
| 工具数 | **9 个**（按 scope 过滤）|
| 传输 | stdio |
| 启动命令 | `mcp-server/.venv/bin/python mcp-server/launch.py` |
| 面板地址 | `http://127.0.0.1:3018` |
| 授权范围 | `read:market,read:analysis,run:backtest` |

## 9 个工具

| 工具 | 用途 | 参数 |
|---|---|---|
| `search_instrument` | 代码/名称/拼音搜标的 | `query`, `limit=8` |
| `get_kline` | 标的日K（前复权，含 ~40 技术指标）| `symbol`, `days>=10` |
| `get_index_kline` | 指数日K | `symbol="000001.SH"`, `days=60` |
| `get_market_overview` | 涨跌家数/成交额/涨停连板/情绪 | — |
| `get_regime_state` | 最新市场环境阶段 | — |
| `list_strategies` | 策略库 ID/名称/标签 | — |
| `get_strategy_detail` | 单策略完整定义 | `strategy_id` |
| `get_recent_alerts` | 最近告警（最多7天）| `limit=20` |
| `run_backtest` | 策略回测（默认前复权）| `strategy_id`, `symbols`, `days=90` |

## 典型工作流

search_instrument("平安") -> 拿 symbol
get_kline("000001.SZ", days=60) -> 个股走势+技术指标
get_regime_state() -> 大盘环境 weak/strong/range
list_strategies() -> 拿策略 ID
run_backtest("custom_boll_breakout", symbols, days=90)

## 实测样本（2026-12-02）

- regime: date 2026-12-01, state=weak, score=13, limit_up=65, limit_down=18, up_ratio=0.3842, index_pct=-0.0058
- kline 000001.SZ: open 12.11 / high 12.16 / low 12.04 / close 12.11; vol_ratio_5d 0.743; momentum_20d +3.15%; RSI14 53.6; ma20 12.10 / ma60 11.70
- strategies: 35 个（custom_boll_breakout / custom_breakout_new_high_60d / custom_broken_board_recovery / custom_bullish_alignment / custom_consecutive_limit_ups ...）

## 已知约束

1. get_kline 的 days 最小 10（传 3 返回 422）
2. 凭据存放于 0600 权限的本地文件，由 launch.py 运行时读取注入；配置文件与命令行不含明文
3. /tmp 重启会清空，凭据丢失需重新签发
4. 网络门禁：通道默认仅本机/内网，远程需 SSH 隧道
5. 需 /reload mcp 或新会话才能加载工具

## 文件

- mcp-server/launch.py — stdio 启动器（运行时加载凭据）
- mcp-server/e2e_verify.py — 端到端验证（JSON-RPC 真实调用）
- mcp-server/src/tsp_mcp_server/server.py — 上游 server（12 工具定义，scope 过滤后暴露 9 个）
