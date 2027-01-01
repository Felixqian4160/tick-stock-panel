# Hermes → TSP MCP 集成闭环 · 交付总结报告

- 交付日期：2026-12-16
- 项目路径：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
- 依赖对象：TSP 引擎 `http://127.0.0.1:3018`（v0.4.4，**只读**）
- 结论：**verify 4/4 全部通过，退出码 0**。指令只输出、系统中不存在任何下单路径。

---

## 1. 验收结论对照

| 验收要求 | 实测证据 | 结论 |
|---|---|---|
| 启动命令 exit code 0，无 traceback | `bash bin/verify` → `VERIFY_EXIT=0`（1m12s）；端到端 CLI exit 0，stderr 无 `Traceback` | ✅ |
| 单测全绿 | `31 passed in 3.84s` | ✅ |
| 集成 (a) MCP 真实调用 TSP 返回非空信号 | 经 stdio 拉起服务，`list_signals` 返回 124 个启用信号；`get_kline` 返回真实行情 | ✅ |
| 集成 (b) 信号+持仓文件 → schema 校验 | 真实 CLI + `positions.example.json`，30 条指令逐条 `Instruction.model_validate` 通过 | ✅ |
| 集成 (c) 去重 + 超仓位上限截断 | `deduped=1`；`truncated_by_position_cap=145`；总量 93.39% ≤ 100% | ✅ |
| 手工端到端：当前日期 ≥1 条带溯源指令 | `as_of=2026-12-16`，30 条（买 28 / 卖 2），813 只全池，0 抓取失败 | ✅ |
| 按 signal_source 在信号库反查 | 100% 成功（失败 0） | ✅ |
| 每条指令都有 strategy_version | 0 条缺失，形如 `tsp-0.4.4/ma10_breakdown@6858f072` | ✅ |

---

## 2. 架构

```
Hermes ──MCP stdio──▶ bridge/mcp_server.py ──HTTP GET(无凭据)──▶ TSP :3018
                            │                                    （只读）
                            └─ list_signals / get_kline / generate_instructions
```

**为什么不需要凭据**：TSP 面板对**本机回环且不带 Authorization 头**的请求放行；
携带无效凭据反而返回 401。因此本桥刻意不发送认证头，整个链路零密钥。

**为什么 TSP 只读**：仅调用三个查询接口 ——
`GET /api/custom-signals`（信号库定义）、`GET /api/kline/daily`（日K + 299 enrich 指标）、
`GET /api/screener/trading-dates`（交易日历）。
**刻意避开** `POST /api/screener/run_preset` —— 该接口会在 TSP 侧写盘缓存，超出只读边界。

**Hermes 配置隔离**：`bin/hermes-tsp --config config/hermes.yaml` 把项目内配置副本
物化到 `.runtime/hermes_home/config.yaml`，再以 `HERMES_HOME` 指向它；运行时只软链
已装好的 Hermes（64K，不重复安装 115MB 依赖）。用户全局 `config.yaml` 未被触碰
（mtime 仍为 2026-12-13）。

---

## 3. 指令契约

每条指令：`symbol` / `action` / `qty_ratio` / `signal_source` / `strategy_version` / `timestamp`
（+ 可选 `price_ref` / `rank` / `name` / `position_before` / `reason`）。

- `qty_ratio` 是**占组合总资产比例**，不是股数
- 买入单票 ≤ 20%；**卖出额度 = 实际持仓**，可超过 20%（否则涨过上限的仓位清不掉）
- `signal_source` = `tsp:signal:<id>`，可在信号库按 id 反查
- `strategy_version` = `tsp-<VERSION>/<id>@<sha256(定义内容)[:8]>`，改信号定义即自动换版
- 版本缺失 → **拒绝输出该条**并记入 `skipped`，绝不填占位值

实测样例：
```json
{"symbol":"600519.SH","action":"sell","qty_ratio":0.05,
 "signal_source":"tsp:signal:ma10_breakdown",
 "strategy_version":"tsp-0.4.4/ma10_breakdown@6858f072",
 "timestamp":"2026-12-16T23:51:50+08:00"}
```

---

## 4. 三条安全规则（均有回归测试）

| 规则 | 触发缺陷 | 实现 |
|---|---|---|
| **恒真信号剔除** | `cash_slot_t1` 条件为 `close > 0`，对全池恒真，曾为每只持仓生成假卖出 | 命中率 ≥ 90% 池子的信号无横截面区分度 → 整条剔除并计数 |
| **方向不明不猜** | `kind=both` 里同时装着「突破MA20」(买) 和「跌破MA20」(卖)，曾把死叉当买入 | 用可审计词表判定：`breakout/golden/_high…`→买，`breakdown/dead/_low…`→卖；匹配不上一律剔除并计数 |
| **同一标的只卖一次** | 茅台同时命中「跌破MA10」+「MACD死叉」→ 被卖两次（超卖） | 按 symbol 归并，合并为一条全额卖出，其余信号写入 `reason` |

---

## 5. 信号库实测事实

| 指标 | 数值 |
|---|---|
| 库内信号 | 127（启用 124） |
| kind 分布 | entry 50 / exit 53 / **both 24** |
| 条件总数 | 150（算子 `> < >= <=`，支持 `leftDays/rightDays` 偏移） |
| 方向判定结果 | 买 59 / 卖 66 / **无方向 2**（`cash_slot_t1`、`volume_surge`） |

---

## 6. 端到端运行报告（2026-12-16，全池 813 只）

| 统计项 | 数值 |
|---|---|
| 扫描标的 | 813 |
| 抓取失败 | 0 |
| 库内信号 / 有命中 | 124 / 70 |
| 恒真剔除 / 方向不明剔除 | 0 / 2 |
| 去重 | 1 |
| 超仓位上限截断 | 145（→ 28 只） |
| 碎仓剔除 | 2 |
| 输出指令 | **30 条（买 28 / 卖 2）** |
| 总买入仓位 | 93.39% |
| 单票仓位范围 | 0.61% ~ 6.06% |
| 耗时 | 约 1 分 28 秒（4 并发） |

> 说明：`cash_slot_t1` 在本次运行中被「方向不明」规则先捕获（计入该桶），
> 恒真守卫仍生效并有独立回归测试覆盖。

---

## 7. 修复的 10 个真实缺陷（每个都补了回归测试）

| # | 缺陷 | 根因 | 修复 |
|---|---|---|---|
| 1 | 恒真信号生成假卖出 | `close > 0` 占位信号命中 100% | 恒真守卫（≥90% 剔除） |
| 2 | 死叉/跌破被当买入 | 信任 `kind=both` 作方向 | 可审计词表 + 无方向剔除 |
| 3 | 同一持仓被卖两次 | 按 (symbol, signal) 而非 symbol 去重 | 按 symbol 归并 |
| 4 | 大仓位无法清仓 | 卖出被 20% 单票上限钳住 | 上限只约束买入 |
| 5 | 请求超时冒成裸异常 | `socket.timeout` 不是 `TspError` | 转换 + 重试，并补回归 |
| 6 | 持仓文件注释键崩溃 | `_说明` 被当标的解析 | 跳过 `_` 前缀键 |
| 7 | `timedelta` 未导入 | schema 顶部漏 import | 补 import |
| 8 | MCP 服务端无 token 不可用（TSP 原生） | 无条件发认证头，空值即 401 | 不改 TSP：新建项目内服务端，headerless 回环 |
| 9 | Hermes 新 home 触发 115MB 重装 | `HERMES_HOME` 变更触发自举 | 软链共享运行时，仅 config.yaml 用副本 |
| 10 | 碎仓指令不可执行 | 末位权重低于 `min_ratio` 仍输出 | 剔除并计数 |

---

## 8. 约束遵守

| 约束 | 状态 |
|---|---|
| 新增依赖仅 MCP 客户端 / pydantic / 测试框架，附理由 | ✅ `mcp>=1.20`、`pydantic>=2.13`、`pytest>=9.0`，逐项注释理由 |
| 代码风格跟随项目 linter，不新增格式化工具 | ✅ 复用已有 ruff + `backend/pyproject.toml` → `All checks passed!` |
| 运行时错误优先；每修一 bug 补回归测试 | ✅ 10 个缺陷全部补测（31 个测试） |
| 只改项目目录内文件 | ✅ 仅新增 `hermes_bridge/` |
| 项目内配置副本 + `--config`，不写 `~/.hermes/` | ✅ 见 §9 偏差说明 |
| TSP 数据目录只读 | ✅ 仅 3 个 GET 接口，未写任何数据 |

### 必须如实说明的偏差

**Hermes 没有 `--config` 参数** —— 源码里配置路径固定为 `$HERMES_HOME/config.yaml`
（`HERMES_CONFIG_PATH` 只是环境变量白名单，不是路径覆盖）。
因此 `bin/hermes-tsp --config <file>` 内部把它翻译成项目内 `HERMES_HOME`：
配置仍是**项目内副本**、仍**通过 `--config` 传入**、仍**不写 `~/.hermes/`**，
只是中间多了一层翻译。

---

## 9. 已知限制

1. **ext 依赖的信号无法求值**：`/api/kline/daily` 的 `ext_*` 列实测为空，引用 ext 字段的信号
   会在 `skipped` 标注原因，不会被当成 0/False 参与判断。
2. **需要 TSP 在跑**：默认 `http://127.0.0.1:3018`，可用 `--base-url` 覆盖。
3. **指令是建议不是委托**：`qty_ratio` 未换算股数，未处理涨跌停/停牌/最小 100 股，
   执行前须人工确认。
4. **信号质量未做收益验证**：本工程只负责「把信号库变成可校验的指令表」，
   不评估信号本身是否有 alpha。信号有效性需另做回测（当前 TSP 冠军策略 5-offset 无偏
   CAGR 21.69% / MDD -23.4%，未达 MDD 15% 目标）。

---

## 10. 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# 一键验收（4 项全过才 exit 0）
bash bin/verify

# 产出某日指令
.venv/bin/python -m bridge.cli --date 2026-12-16 \
  --positions positions.example.json --out out/instructions.json

# 导出指令 JSON Schema
.venv/bin/python -m bridge.cli --print-schema

# Hermes 侧
./bin/hermes-tsp --config config/hermes.yaml mcp list
./bin/hermes-tsp --config config/hermes.yaml mcp test hermes-bridge

# 代码风格
ruff check --config ../backend/pyproject.toml bridge/ tests/ bin/hermes-tsp
```

---

## 11. 交付清单

```
hermes_bridge/                      1674 行（bridge 971 + tests 524 + 脚本 179）
├── bridge/
│   ├── schema.py        指令契约（pydantic，可导出 JSON Schema）
│   ├── tsp_client.py    只读 HTTP 客户端（零密钥、超时转可读错误）
│   ├── signals.py       信号库解析 + 方向判定 + 因果安全求值器
│   ├── planner.py       去重 / 卖出优先 / 排名加权 / 双上限 / 碎仓剔除
│   ├── runner.py        并发抓取 + 两道守卫 + 运行报告
│   ├── mcp_server.py    MCP 三工具（stdio）
│   └── cli.py           人工端到端入口
├── bin/
│   ├── hermes-tsp       --config → 项目内 HERMES_HOME
│   └── verify           一键验收
├── config/hermes.yaml   项目内 Hermes 配置副本
├── tests/               31 个测试（18 planner + 10 集成 + 3 守卫）
├── requirements.txt     3 个依赖及理由
├── positions.example.json
├── README.md
└── out/                 端到端产物（gitignore）
```
