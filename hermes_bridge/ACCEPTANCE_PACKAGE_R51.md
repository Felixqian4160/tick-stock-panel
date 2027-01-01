# ACCEPTANCE_PACKAGE_R51 —— Hermes 数据源准入台账（验收包第 17 项）

> 分支 `feature/r28-build-optimize`。本轮新增验收包第 **17 项**（Hermes 数据源记录）。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

`tests/test_r51_datasource.py` **9 passed**，锁定 7 条不变量：

| 不变量 | 内容 |
|---|---|
| D1 | **边界**：脚本不得出现 `/api/paper/orders`、`create_order`、`settle_day`、POST |
| D2 | 许可字段必须存在；未知必须写 `unknown` 并进 `unknown_license_sources`，不得臆造 |
| D3 | **不落明文 Key**：产物中不得出现 `sk-xxx` 或 32+ 位十六进制；`has_api_key` 必须是布尔 |
| D4 | `source_authority` 必须含预注册优先级，且 `chosen ∈ candidates_found`；`chosen=null` 时 `blocked=true` |
| D5 | **failover 反例**：构造「首选不可用」必须降级到次选；降级事件两端不得相同 |
| D6 | PIT 校验：`trading_dates` 不得晚于真实今天 |
| D7 | schema 与边界声明完整（必须写明交易执行归 TSP paper execution、本台账只读） |

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 数据源数 | **3** |
| 脚本 | `hermes_bridge/scripts/r51_datasource_ledger.py`，8,657 B |
| 依赖 | 仅标准库（`urllib`） |
| 运行时间 | 约 3 s |
| 核心 LOC | 135,535（backend/app，**未改 TSP 核心**） |

## 3. 策略候选表

不涉及（本项是数据源准入，不产出策略）。

## 4. 回撤硬约束对照表

不涉及。

## 5. 非 ok 分布表

| 项 | 结果 |
|---|---|
| 不可用数据源 | **0 / 3** |
| status != ok | **0 / 3** |
| failover 事件 | **0**（所有首选源均可用） |
| 许可未知源 | **0**（3 个源均有许可记录） |
| PIT 校验失败 | **0** |

## 6. 非有限 IC 因子清单

不涉及。

## 7. 权威口径声明（本项核心）

**source_authority 预注册优先级**（前者优先，改动须走变更单）：

| 数据集 | 预注册顺序 | 候选 | 实际选用 |
|---|---|---|---|
| `daily` | fuyao → tushare → tickflow | fuyao, tushare, tickflow | **fuyao** |
| `adj_factor` | fuyao → tushare → tickflow | fuyao, tushare, tickflow | **fuyao** |
| `financial` | tushare → fuyao | tushare, fuyao | **tushare** |
| `realtime` | fuyao → tushare → tickflow | fuyao, tushare, tickflow | **fuyao** |
| `minute` | tickflow | tickflow | **tickflow** |

**边界（逐字）**：Hermes 只负责取数与工具调用；交易执行/持仓/成交/模拟账户仍由 TSP paper execution 负责。本台账**只读**，不下单、不写 TSP 任何状态。

## 8. bug → 测试映射表

本轮无新增 bug。测试本身包含一条反例构造（`test_D5_failover_on_unhealthy_preferred`），
验证「首选不可用必须降级」，这是 D5 不变量的人工反例。

## 9. 数据正确性指标（实跑）

| 源 | origin | available | status | 有 Key | 数据集 | 许可 |
|---|---|---|---|---|---|---|
| fuyao | builtin | True | ok | Y | realtime, daily, adj_factor, financial | commercial-api（同花顺官方，需 Key，按合同） |
| tushare | builtin | True | ok | Y | daily, adj_factor, financial, realtime | tushare-pro（需 token，免费档限频 200 次/分钟） |
| tickflow | builtin-core | True | ok | Y | daily, adj_factor, realtime, minute | builtin（本机内置） |

| 检查项 | 结果 |
|---|---|
| TSP 版本 | v0.5.3 / health = ok |
| 最后交易日 | 2026-12-24 |
| PIT 校验 | 2026-12-24 ≤ today 2026-12-27 → **PASS** |
| 明文 Key 泄露 | 0（产物已扫描 `sk-*` 与长十六进制） |

## 10. 数字自更正留痕（累计 32 处，本轮无新增）

本轮无数字错误。

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **failover 未在真实故障下验证** | 代码路径存在，事件数 0 | 三个源当前全部可用，无法自然触发 | `failover_events: []` | 不冲突 | 已用 D5 反例测试覆盖逻辑；真实故障需等上游异常 |
| **availability timestamp 粒度不足** | 只取到「最后交易日」级 | `/api/data/status` 的多数数据集返回 null（`stats_pending: true`） | 台账 `availability_timestamp` 多为 null | 冲突：数据侧异步预热，非本脚本缺陷 | 等 TSP stats 预热完成后重跑；或在 TSP 侧补 last_date 字段 |
| **未记录「获取时间」逐次值** | 只记 latest 快照 | 每次运行覆盖 `r51_datasource_ledger.json` | — | — | 需要审计轨迹时改为 append-only jsonl |
| **未对拍多源同字段数值差异** | 未做 | 需同时从两个源拉同一标的同日数据并逐值比较 | — | — | 下一轮：`fuyao` vs `tushare` 同标的同日 close 对拍 |

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：真实上游故障下的 failover（三源当前全 ok）。
- **未验证**：多源同字段数值对拍（source_authority 裁决的数值层证据）。
- **未验证**：分钟级数据可用性（`minute` 只有 tickflow 一个候选，且本机 0 分区）。
- **未覆盖**：ETF/指数数据源归属。
- 本轮产物为**数据源准入证据**，不是 alpha 证据。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# 生成台账
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r51_datasource_ledger.py

# 回归测试
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r51_datasource.py -q
```
