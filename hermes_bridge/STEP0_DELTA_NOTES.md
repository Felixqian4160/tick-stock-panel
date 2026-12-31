# STEP0_DELTA_NOTES — HTML 摘要 vs `REPORT_SUMMARY_R77_R89.md` 底稿

> 只列差异，不解决、不修改原报告。以 `REPORT_SUMMARY_R77_R89.md`（md 底稿）为准，
> HTML 摘要（`~/.answer-me-with-html/pages/tsp-hermes-bridge-r77-20261231-075708.html`）只作阅读版。

## 1. HTML 摘要缺失、但 md 底稿有的信息

| # | 缺失项 | md 底稿中的位置 / 内容 |
|---|---|---|
| 1 | **R86 扩展路径**（外部数据 / 分钟级 / 对冲做空 / 跨资产 / 现金管理） | §5：**扩展路径见 R86**（R86_TENX_REACHABILITY） |
| 2 | **skipped 6→4 的原因** | §2：装 hypothesis 暴露真 bug（`r32_pit_input_perturb` SCRATCH 曾写 `~/.hermes`）、r42 manifest 重建；剩 4 条 = 2 条 integration_mcp 日期漂移 + 1 条 ext 归档分区 + 1 条 flaky 未声明 |
| 3 | **`uf_val_size` 撤列** | §3：IC 未过门槛 → 按预注册撤列（**不复活**） |
| 4 | **R79 情绪分类误判 + R84 自更正** | §3：「情绪类 0 条」是 R79 分类误判（`std_amplitude` 等已在库）→ R84 自更正 |
| 5 | **因子 IC/IR 细节** | §3：dy holdout IC **0.152**/IR 0.508；ep 0.131；bp 0.099；sp 0.055 |
| 6 | **字段字典 24 表 / 1409 字段** | §3：字段字典 24 表 / 1409 字段 |
| 7 | **eval_v1 2298 行** | §3：eval_v1 2298 行（766×3 窗口） |
| 8 | **数据源 fund_daily / namechange** | §3：数据源新增打通 Tushare `fund_daily`（ETF 2019+）、`namechange`（ST 时间轴） |
| 9 | **PR / HEAD / 分支信息** | 头部：基线 R76f HEAD `3b205c38` → 现 HEAD `213fa623`；分支 `feature/r28-build-optimize`；PR #1 OPEN |
| 10 | **backend 1 failed 的测试名** | §2：`test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限）、不阻塞、新增回归 0 |
| 11 | **13 条 alias 的审计口径** | §3：R16 值级审计 `|ρ|≥0.99999` 合并，全部可恢复、不删除 |
| 12 | **R77d / R83 / R85 等辅助轮次** | §4 尾注：R77d 单一基线、R82 wiki 五类 21 条、R83 判据硬编码修复、R85 alias 审计、R86 10× 可达性汇总 |
| 13 | **D1–D6 待决策表** | §7（HTML 只用 bullet 列了 4 条，缺 D4/D5/D6 选项细节） |

## 2. 矛盾 / 待澄清点（只列，不改）

| # | 点 | 说明 |
|---|---|---|
| 1 | **`bin/verify` 证据 HEAD 不一致** | md §1 写「HEAD `569ad25b`，R84c 重跑」；而当前 HEAD = `213fa623`（R84c 后又有 R85–R89 提交）→ 门禁快照不是当前 HEAD。见 GAP-E1（P0） |
| 2 | **6 条 `uf_*` alias 仍在面板列 vs effective 753** | 753 = 766 − 13 alias（去 alias 口径）；但 6 条 `uf_*` alias 物理列**仍在 `factor_values` 面板列里**（与 canonical 数值等价）→ 两种口径并存，需说明。见 GAP-T4 / D4 |
| 3 | **㉘ 已跨 8 轮未处理** | 32 项判据里唯一 PASS_WITH_GAPS（在线误报率，需观察窗口）。见 GAP-E3 / D2 |
| 4 | **判据 29/3 vs 31/1 两口径** | 默认 29 PASS / 3 GAPS（⑦⑦b 未跑 backend 全量）；`HB_BACKEND_TESTS=1` 时 31/1 → 两个数字都对，但引用时必须带口径 |
| 5 | **backend 1 failed** | md 有、HTML 也有（列为 warn），但 HTML 未写测试名 |
| 6 | **verify 211 PASS 是 R84c 的数字** | 之后 R85–R89 加了新报告与新脚本，未再重跑 verify（本轮禁止重跑） |

## 3. 结论

- HTML 是**阅读版**（少 13 项），md 底稿为准；
- 4 个矛盾点里 **P0 只有 1 个**：verify 证据 HEAD 不一致（GAP-E1）。
- 差异不修改原报告（本轮只读）。
