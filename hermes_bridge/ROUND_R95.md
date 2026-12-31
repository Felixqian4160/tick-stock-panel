# ROUND R95 — 基线实测 + 轮次报告（2026-12-31）

> HEAD `14db1edb` ｜ 分支 `feature/r28-build-optimize` ｜ 工作区干净 ｜ PR #1 = **OPEN**（head `14db1edb`）
> 上一版阶段总结 `REPORT_SUMMARY_R90_R94.md` ｜ 本轮**未做新实验**（只做核验 + 缺口登记更新）

## 1. 基线实测（本轮）

| 项 | 本轮实测 |
|---|---|
| HEAD | `14db1edb`（R94b 之后工作区干净） |
| TSP `/health` | **ok**，v0.5.4，mode free |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED**（HEAD `14db1edb`） |
| `hermes_bridge` pytest | **1664 passed / 4 skipped** |
| ruff | All checks passed（上一轮已确认） |
| 判据 32 项 | **PASS 29 / PASS_WITH_GAPS 3 / PARTIAL 0 / FAIL 0** |
| 因子定义 / 面板列 | **768 / 552** |
| eval_v1 | **2304 行** = 768 × 3 窗口 |
| 字段字典 | 24 表 / **1411 字段** |
| wiki 源 md | **172** |

### 1.1 上游同步（本轮）

| 项 | 上轮记录 | 本轮 |
|---|---:|---:|
| `upstream_head` | `32d4624d` | **`84bce699`** |
| n_ahead（我们领先） | 193 | **198** |
| n_behind（上游领先） | 10 | **65** |
| decision | not_merged | **not_merged** |

**变化原因**：本轮 `git fetch origin` 时上游 main 前进（32d4624d → 84bce699，+55 commit）；ahead 193→198 来自本人 R90–R94 新增的 5 个 commit（5715d1ee / 5119f782 / e60b5f43 / 1acee0a1 / 14db1edb）。按纪律**不自动合并**；破坏性候选 3 条待人工评估。

## 2. PASS_WITH_GAPS 逐条（3 条）

| 判据 | 状态 | 本轮处理 | 说明 |
|---|---|---|---|
| ⑦ 核心功能未破坏 | PASS_WITH_GAPS | **未修（默认口径不跑 backend 全量）** | 默认口径按设计不跑 backend 全量；`HB_BACKEND_TESTS=1` 时 ⑦ 判 PASS（31/1/0） |
| ⑦b TSP 核心回归 | PASS_WITH_GAPS | 同上 | 同上；上轮实测 1 failed / 5952 passed / 14 skipped，新增回归 0 |
| ㉘ R50 监控门控在线误报率 | PASS_WITH_GAPS | **未修**，口径已写死（`ONLINE_FALSE_POSITIVE_CRITERIA.md`） | warn/crit 事件仅 3 条，远低于 30 条门槛 → **已跨 9 轮未处理** |

> 数量无变化（3 → 3）；此前 R77 从 8 → 3 的逐条修复记录见 `REPORT_R77_BASELINE_GAP_AUDIT.md`（⑦ ⑦b ⑨ ㉕ ㉖ ㉙ ㉚ 共 7 条已修）。

## 3. skipped（4 条，逐条列名）

| # | 测试 | skip 原因 | 归类 | 新旧 |
|---|---|---|---|---|
| 1 | `tests/test_integration_mcp.py:227` | 实盘信号随日期漂移（2026-12-16 的跌破MA10/MACD死叉已过期） | 证据会过期 | 上轮遗留 |
| 2 | `tests/test_integration_mcp.py:253` | 同上（去重断言） | 证据会过期 | 上轮遗留 |
| 3 | `tests/test_r13_invariants.py:172` | 缺 ext 分区 | 数据缺失 | 上轮遗留 |
| 4 | `tests/test_r54_core_regression.py:95` | 本轮基线未声明已知偶发集 | 未声明 | 上轮遗留 |

本轮**未新增 skipped**；已补进 `GAP_REGISTER.md` 的 GAP-E2。

## 4. backend 全量（本轮未跑）

- **本轮未跑**：原因——本轮未改动 backend 代码（只改 hermes_bridge 文档/脚本），按纪律不重跑 15 分钟全量；**沿用上轮实测**：**1 failed / 5952 passed / 14 skipped**。
- 唯一 failed：`test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限），**不阻塞**、修复计划不变。

## 5. 10× 目标（本轮未重测）

- **本轮未重测**；R86 上限证据仍为最近有效上界：需 CAGR 80.06% / Sharpe 9.71，实测 Sharpe max 1.390（差 7.0×），120 条候选命中 0。
- 不上调、不降级、不写「不可达」。

## 6. 自动策略工厂三循环（本轮未执行）

| 循环 | 状态 | 原因 |
|---|---|---|
| 日循环 | **未执行** | 用户 2026-12-30 裁定「不需要这种循环」→ cron 不接，工厂为手动工具 |
| 周循环 | **未执行** | 同上 |
| 月循环 | **未执行** | 同上 |

下轮计划：保持手动工具（`r82_factory.py daily|weekly|monthly`）；若用户重开，再按 5.1 报告。

## 7. 本轮缺口登记更新

- **GAP-E2 已补**：4 条 skipped 逐条列出（上表），见 `GAP_REGISTER.md`。
- GAP-E1 已复核（上轮）；GAP-E3（㉘）仍开；其余 33 条不变。

## 8. 委派与模型

- 本轮**未委派** Flash / Pro（无独立可拆分任务；本轮为核验 + 文档）→ 委派覆盖率 **0%**，Pro 复核覆盖率 0%（沿用主代理自检）。
- 模型约定：Flash = DeepSeek Flash 1214 ／ Pro = deepseek v4.0 pro。

## 9. 下一轮任务

1. 若用户要求继续研究：从 GAP-T2 剩余财务字段或 GAP-T1 未翻译列里再选预注册；
2. 否则维持：㉘ 等窗口、GAP-E2 已补、backend 全量按需重跑。
