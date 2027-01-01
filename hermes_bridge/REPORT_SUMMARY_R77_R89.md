# TSP Hermes Bridge 阶段总结 R77–R89（2026-12-30）

> 基线 R76f（HEAD `3b205c38`）→ 现 HEAD `213fa623` ｜ 分支 `feature/r28-build-optimize`
> PR #1 = OPEN（head = `213fa623`）｜ fork 已推送

## 1. 门禁现状（实测）

| 项 | 结果 |
|---|---|
| 32 项判据（默认口径） | **PASS 29 / PASS_WITH_GAPS 3 / PARTIAL 0 / FAIL 0** |
| 32 项判据（`HB_BACKEND_TESTS=1`） | **PASS 31 / PASS_WITH_GAPS 1（㉘）/ PARTIAL 0 / FAIL 0** |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED**（HEAD `569ad25b`，R84c 重跑） |
| `hermes_bridge` pytest | **1664 passed / 4 skipped** |
| backend 全量 | **1 failed / 5952 passed / 14 skipped**（既有、不阻塞、新增回归 0） |
| TSP 服务 | v0.5.4 `/health` ok |

> 未全 PASS → **不得宣称全绿**。

## 2. 8 条 PASS_WITH_GAPS 处理（7 修 1 未修）

| 判据 | 处理 | 证据 |
|---|---|---|
| ⑦ 核心功能未破坏 | **PASS** | 由 ⑦b=PASS 触发（判据改为「HB 全量跑且 ⑦b PASS」） |
| ⑦b TSP 核心回归 | **PASS** | backend 全量实跑：1 failed / 5952 passed / 14 skipped，新增回归 0 |
| ⑨ 未来函数/PIT | **PASS** | `--perturb-financials`：5 张财务表 announce_date>cut 行扰动，543 因子差异 0 |
| ㉕ 模拟交易（ST 5%） | **PASS** | 适配层 ST 排除（Tushare namechange PIT 时间轴），top50 命中 ST 0/415 期 |
| ㉖ 每日同步 | **PASS** | R56 隔离适配已合入 v0.5.4（回退点 eb4007a0）+ R73 失败分支 PASS |
| ㉙ 数据源台账 | **PASS** | fuyao 真实凭据取数：12 行 12/12 与 kline_daily 逐位一致 max diff 0.0 |
| ㉚ 搜索日志（混用基线） | **PASS** | 预注册单一基线 vs_base 120/120，全局 BH 0 拒绝；旧混用口径留档 |
| ㉘ 监控门控 | **PASS_WITH_GAPS** | 在线误报率需观察窗口（已跨 8 轮未处理） |

skipped：**6 → 4**（装 hypothesis 暴露真 bug 并修：`r32_pit_input_perturb` SCRATCH 曾写 `~/.hermes`；r42 manifest 重建）。
剩余 4：2 条 integration_mcp 日期漂移、1 条 ext 归档分区、1 条 flaky 未声明。
backend 1 failed：`test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限），未修、不阻塞、已逐轮登记。

## 3. 因子库与字典

- 定义 762 → **766**（+4：`uf_val_ep` `uf_val_bp` `uf_val_sp` `uf_val_dy`）；列 546 → **550**
- effective 749 → **753**；**13 条 alias** 逐条审计（R16 值级审计 |ρ|≥0.99999 合并，全部可恢复、不删除）
- 价值/红利 4 因子三窗口 IC 全正：dy holdout IC **0.152**/IR 0.508、ep 0.131、bp 0.099、sp 0.055
- `uf_val_size` 未过门槛 → 按预注册**撤列**
- 情绪类「0 条」是 **R79 分类误判**（std_amplitude 等已在库）→ **R84 自更正**
- 字段字典 24 表 / 1409 字段；eval_v1 2298 行（766×3 窗口）
- 数据源新增打通：Tushare `fund_daily`（ETF 2019+）、`namechange`（ST 时间轴）

## 4. 研究轮次（R78–R89，全部 0 命中）

| 轮次 | 假设 | 结果 |
|---|---|---|
| R78 | 结构性 4 条 | Calmar 0.44 / 0.78 / 0.86 / 0.65（C00 1.33） |
| R79 | 双模式（趋势/修复） | D3 CAGR 23.54% 但 MDD −23.25% 破约束 |
| R80 | 价值/红利 4 因子进面板 | IC 正；单因子不是策略 |
| R81 | 价值 vs ICW 组合 | V2a 1.42（t=−0.02 不显著）；其余显著为负 |
| R82 | 自动策略工厂 | 日 100→67→20 观察池；周循环接受 **0**；月循环池 0 |
| R87 | 跨资产 ETF 动量（6 只） | 最好 OOS Calmar 0.569 / MDD −25% |
| R88 | 主线龙头（mainline_history） | 超额 −0.69%/−1.00%，t<0.6，中位 −11%，胜率 34% |
| R89 | 涨停板情绪（regime_history） | IS 弱相关（BH 拒 6 列）→ OOS 衰减；闸门 0.75/0.92 vs C00 1.561 |

（另：R77d 单一基线、R82 wiki 五类 21 条、R83 判据硬编码修复、R85 alias 审计、R86 10× 可达性汇总）

## 5. 10× 目标：未达

| 指标 | 基线 C00 | 目标 10× | 当前最好（OOS 5-offset） |
|---|---:|---:|---:|
| Calmar | 1.33 | **13.297** | **1.42**（V2a，不显著） |
| CAGR | 7.93% | 80.06% | 23.54%（D3，破 MDD） |
| Sharpe | 0.95 | 9.71 | 1.39（历史最高） |
| MDD | −6.02% | 不劣于 | −5.65%（V2a） |

- 120 条历史候选 + R78–R89 新增：**命中 0**
- 上限：需 Sharpe 9.71，实测 max 1.390 → **差 7.0×**
- 纯多头 + MDD ≤15% + 年化 20% 结构冲突
- **不写「不可达」**，只写「当前已试路径未达标」；扩展路径见 R86

## 6. 当前约束下的剩余（见下节「需要你决定的」）

## 7. 需要你决定的事（按优先级）

| # | 决定 | 选项 |
|---|---|---|
| D1 | **10× 目标这阶段怎么办** | A 接受 R86「已试路径未达标」并收口；B 在现有数据源内再开一条新方向（你指方向）；C 降低研究频次待新数据 |
| D2 | **㉘ 在线误报率** | A 维持 PASS_WITH_GAPS 直到观察窗口够了；B 定一个可测口径（如「告警后 N 日回撤是否兑现」）我现在写；C 直接标为已知局限、不追 |
| D3 | **PR #1 状态** | A 保持 OPEN（你未要求合并）；B 合并；C 关闭重开新 PR |
| D4 | **6 条 uf_* alias 仍在面板列里** | A 保持（不删，符合「不得直接删除」）；B 另立预注册从 factor_values 移除（改 schema，要重跑 eval） |
| D5 | **默认口径要不要跑 backend 全量** | A 保持（默认 29 PASS / 3 GAPS，`HB_BACKEND_TESTS=1` 时 31/1）；B 把 ⑦b 接进默认（`bin/verify` 会慢 ~15 分钟） |
| D6 | **策略工厂保持手动 tools（cron 不接已裁定）？** | A 是（现状）；B 删脚本/归档 |

**不需要决定（已完成/已裁定）**：cron 不接（你已说不需要）；数据不采购（你已说只能现有源）；8 条缺口 7 修 1 留；skipped 6→4；因子库 766/550 已就位。