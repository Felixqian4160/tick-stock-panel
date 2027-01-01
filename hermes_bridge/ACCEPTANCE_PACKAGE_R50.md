# ACCEPTANCE_PACKAGE_R50 —— 实时监控门控（验收包第 16 项）

> 分支 `feature/r28-build-optimize`。本轮新增验收包第 **16 项**（实时监控记录）。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

`tests/test_r50_monitor_gate.py` **9 passed**，锁定 9 条不变量：

| 不变量 | 内容 |
|---|---|
| M1 | **不调 LLM**：只检查 import 语句（注释里出现「不调 LLM」字样不算违规） |
| M2 | **只读**：源码不得出现 `method="POST/PUT/DELETE"` |
| M3 | **阈值预注册**：`TH` 键集固定，改动须走变更单；警戒阈值必须 < 严重阈值 |
| M4 | `--self-test` 必须返回 0 |
| M5 | **无事件静默**：把 `api()` 打桩为一切正常时，`run()` 的 stdout 必须为空 |
| M6 | **时间不可逆**：数据日期晚于真实今天必须判 `crit` |
| M7 | 事件队列 append-only，每行合法 JSON 且含 `checked_at` |
| M8 | **不产出调参建议**：事件里不得含 `suggested_param`/`tune`/`reoptimize` 等字段 |
| M9 | 回撤判定边界：−9.9% 不触发、−10% warn、−14.9% warn、−15% crit、−30% crit |

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 分层定位 | **Hermes Cron 门控层**（秒级监控留 TSP，Agent 分析另起 session） |
| 脚本 | `hermes_bridge/scripts/r50_monitor_gate.py`，11,393 B |
| 检查项 | 服务健康 / 账户回撤 / 单票集中度 / 现金空仓 / 行情新鲜度 / 未来日期 |
| 阈值 | 回撤 warn 10% / crit 15%；单票 warn 25%；行情滞后 warn 5 日；空仓 info 10 日 |
| 依赖 | 仅标准库（`urllib`），零第三方依赖 |
| 运行时间 | 约 2 s（5 次只读 GET） |
| 核心 LOC | 135,535（backend/app，**未改 TSP 核心**） |

## 3. 策略候选表

监控不产出策略候选——按纪律，监控反馈**只用于执行链路与数据质量诊断，不用于旧判据调参**。

## 4. 回撤硬约束对照表

门控把回撤阈值作为**告警条件**（warn 10% / crit 15%），不是策略筛选条件。本轮不涉及回测。

## 5. 非 ok 分布表

| 项 | 结果 |
|---|---|
| 自检失败项 | 0（5 个阈值 + 5 组回撤边界 + 1 项时间不可逆全部通过） |
| 门控运行时异常 | 0 |
| TSP 不可达 | 0（`/health` = ok） |
| 阈值误报 | 0（触发事件经核对为真实状态，见 §9） |

## 6. 非有限 IC 因子清单

不涉及。

## 7. 权威口径声明

- 监控数据权威 = TSP Open API（只读）。
- 时间权威 = 本机 CST 时钟；数据日期必须 ≤ 真实今天，否则判 crit。
- 调参权威 = **不在监控层**。监控期表现不得用于回头调样本外参数。

## 8. bug → 测试映射表（本轮新增 1 个）

| bug | 现象 | 根因 | 测试 |
|---|---|---|---|
| **B7 M1 判定误报** | `test_M1_no_llm_client` 报「命中 ['llm']」，但脚本其实不调 LLM | 我在整份源码里 grep 关键字，命中了文档串里的「不调 LLM」这句说明 | 已改为只检查 import 语句 → `test_M1_no_llm_client` |

复现：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r50_monitor_gate.py -q`

## 9. 数据正确性指标（实跑，非声明）

| 项 | 实测值 |
|---|---|
| 自检输出 | `self-test OK（5 个阈值，回撤边界 5 组，时间不可逆 1 项）` |
| 门控运行事件数 | **1**（info 级） |
| 事件内容 | `cash_idle`：账户 `acc_mwq78ns44` 连续 13 个净值日空仓且持有现金 1,000,000 |
| 事件真伪核对 | ✅ 真实——该账户自 2026-11-23 建账起从未成交，`mv` 恒为 0 |
| `acc_r47loop` 是否告警 | 否。其回撤 −2.60% 远低于 10% 阈值，卖出后空仓仅 1 个净值日 |
| 服务健康 | `/health` = ok，v0.5.3 |
| 行情新鲜度 | 最新交易日 2026-12-24，落后真实今天 2 日 < 5 日阈值 → 不告警 |

## 10. 数字自更正留痕（累计 32 处，本轮新增 1 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 32 | M1 测试报「门控脚本命中 llm」 | 误报，脚本不调 LLM | 关键字 grep 命中文档串而非 import 语句 |

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **未接入 Hermes Cron** | 脚本可跑、支持静默，但需手动/外部调度 | **边界冲突**：Hermes cron 的 `script` 字段要求脚本位于 `~/.hermes/profiles/buffett/scripts/`，超出「只修改本项目目录内文件」边界（与 R48 同一冲突） | `--self-test` 与静默实测均通过 | 不冲突，边界优先 | 由钱先生决定是否允许在该目录放启动器；命令见下方 |
| **未验证事件触发后的 Agent 分析链路** | 门控只写事件队列 | 需 Agent 消费事件队列，属会话层 | `out/r50_events.jsonl` | — | 下一轮：事件队列 → fresh session → 读事件上下文 |
| **未覆盖盘中异常** | 只做日频快照检查 | 秒级监控按设计留在 TSP | — | 设计如此，非缺陷 | 复用 TSP 自身告警推送作为并行通道 |
| **阈值未经历史回放校准** | 10%/15%/25% 为初值 | 无历史监控样本 | — | — | 累积 ≥ 3 个月事件后评估误报率再调（须走变更单） |

**cron 接入所需启动器（未创建，越界）**：

```bash
# ~/.hermes/profiles/buffett/scripts/r50_monitor_cron.sh
#!/usr/bin/env bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r50_monitor_gate.py
```

cron 参数：`no_agent=true`、`deliver=origin`、每 30 分钟一次。**不调 LLM**，无事件静默退出。

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：cron 定时触发（未接入）。
- **未验证**：事件触发后的 Agent 分析链路。
- **未验证**：盘中（9:30–15:00）实时告警。
- **未验证**：Gateway 挂掉时的行为（按设计不触发，但未实测）。
- **未验证**：阈值在真实极端行情下的误报率。
- 本轮产物为**监控链路证据**，不是 alpha 证据。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# 自检（不联网）
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r50_monitor_gate.py --self-test

# 门控（无事件静默退出；有事件才打印）
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r50_monitor_gate.py

# 强制看摘要
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r50_monitor_gate.py --verbose

# 回归测试
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r50_monitor_gate.py -q
```
