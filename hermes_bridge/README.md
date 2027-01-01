# hermes_bridge — Hermes → TSP 只读集成桥

在项目内把 **Hermes 经 MCP 读取 TSP 信号库与行情**，并产出**结构化操作指令清单**。
指令**只输出、不下单**：本工程不含任何委托/交易接口。

## 架构

```
Hermes  ──MCP stdio──▶  bridge/mcp_server.py  ──HTTP GET(无凭据)──▶  TSP :3018
                              │                                      (只读)
                              └── list_signals / get_kline / generate_instructions
```

三个工具：

| 工具 | 作用 |
|---|---|
| `list_signals` | 读 TSP 信号库（id / 名称 / 方向 / 列名 / 条件） |
| `get_kline` | 读单标日K（前复权 + 299 个 enrich 指标） |
| `generate_instructions` | 给定日期与持仓，产出结构化指令清单 |

**为什么不需要凭据**：TSP 面板对**本机回环、且不带 Authorization 头**的请求放行；
反之携带无效凭据会返回 401。因此本桥刻意不发送认证头，无需任何密钥文件。

**TSP 只读**：仅调用 `GET /api/custom-signals`、`GET /api/kline/daily`、
`GET /api/screener/trading-dates`，不写 TSP 任何数据、不触发会落盘的选股计算。

## 指令契约

每条指令包含：`symbol` / `action` / `qty_ratio` / `signal_source` /
`strategy_version` / `timestamp`（+ 可选 `price_ref` / `rank` / `name` /
`position_before` / `reason`）。

- `qty_ratio` 是**占组合总资产的比例**，不是股数；执行端按净值换算。
- 买入单票 ≤ 20%（`MAX_SINGLE_RATIO`）；卖出额度 = 实际持仓，可超过 20%。
- `signal_source` 形如 `tsp:signal:<id>`，可在 TSP 信号库按 id 反查。
- `strategy_version` 形如 `tsp-0.4.4/<id>@<内容指纹8位>`，信号定义一变版本即变。

## 三条安全规则（都有回归测试）

1. **恒真占位信号剔除**：命中率 ≥ 90% 池子的信号（如 `cash_slot_t1` 的
   `close > 0`）没有横截面区分度，不生成任何指令。
2. **方向不明不猜**：`kind=both` 的信号按 id 词表判定方向（`breakout`/`golden`/
   `_high`… → 买；`breakdown`/`dead`/`_low`… → 卖），匹配不上的一律剔除——
   「跌破MA20」绝不能被当成买入。
3. **同一标的只卖一次**：多条卖出信号命中同一持仓时合并为一条全额卖出指令，
   其余信号记入 `reason`，避免超卖。

## 安装

```bash
cd hermes_bridge
uv venv .venv --python 3.14
UV_HTTP_TIMEOUT=120 uv pip install --python .venv/bin/python \
  -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

依赖仅三类（MCP 客户端 / pydantic / pytest），理由见 `requirements.txt` 注释。

## 用法

### 1) 直接产出指令（端到端）

```bash
.venv/bin/python -m bridge.cli \
  --date 2026-12-16 \
  --positions positions.example.json \
  --out out/instructions.json
```

退出码 0 = 成功产出；`--max-symbols N` 可只扫前 N 只；`--print-schema` 导出 JSON Schema。

### 2) 经 MCP 交给 Hermes

Hermes 本身没有 `--config` 参数（配置路径固定为 `$HERMES_HOME/config.yaml`），
因此用项目内启动器把 `--config` 指定的文件物化到 `.runtime/hermes_home/`，
再用 `HERMES_HOME` 指向它——**不写 `~/.hermes/`，不改用户全局配置**：

```bash
./bin/hermes-tsp --config config/hermes.yaml mcp list          # 应显示 hermes-bridge ✓ enabled
./bin/hermes-tsp --config config/hermes.yaml mcp test hermes-bridge
./bin/hermes-tsp --config config/hermes.yaml chat              # 会话内即可调用三个工具
```

启动器只软链已装好的 Hermes 运行时（installs / cache / sessions / state.db /
auth / .env），仅 `config.yaml` 用项目内副本，不会重复安装依赖。

## 验收

```bash
bash bin/verify          # 一条命令跑完全部验收，退出码 0 = 通过
```

覆盖：单测全绿 → MCP 真实调用（信号库 + 行情）→ 端到端产物 schema 校验 →
按 signal_source 反查信号库 → 每条指令都有 strategy_version → 启动无 traceback。

## 已知限制

- **ext 依赖的信号无法求值**：`/api/kline/daily` 返回的 `ext_*` 列在实测中为空，
  引用 ext 字段的信号会在 `skipped` 里标注原因，不会被当成 0/False 参与判断。
- **需要 TSP 在跑**：默认 `http://127.0.0.1:3018`，可用 `--base-url` 覆盖。
- **指令是建议不是委托**：`qty_ratio` 未换算股数，未考虑涨跌停/停牌/最小 100 股，
  执行前须人工确认。
