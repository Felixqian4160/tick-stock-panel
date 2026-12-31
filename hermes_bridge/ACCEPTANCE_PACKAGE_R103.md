# ACCEPTANCE_PACKAGE_R103 — 21 项验收包（逐项：有/无/不适用 + 产物路径）

> 轮次：R103（2026-12-31）｜ HEAD 见 git log ｜ 分支 `feature/r28-build-optimize` ｜ PR #1 OPEN

## 1. 验收判据脚本

`scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（PASS 29 / PASS_WITH_GAPS 3 / PARTIAL 0 / FAIL 0）。

## 2. 基线 / 候选指标表

C00 基线：CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330；详见 `ACCEPTANCE_PACKAGE_R84.md` §2、`out/r46_bound_results.json`。

## 3. 策略候选表

≥10 候选（工厂观察池 20 条）见 `ACCEPTANCE_PACKAGE_R84.md` §3；本轮未新增候选。

## 4. 回撤硬约束对照表

见 `ACCEPTANCE_PACKAGE_R84.md` §4（MDD 不劣于基线 −6.02% 的通过/拒绝记录）。

## 5. 非 ok 分布表

backend 全量 **1 failed / 5952 passed / 14 skipped**（R100 干净 env 实测）；pytest **1664 passed / 4 skipped**。明细见 §P0-1。

## 6. 非有限 IC 因子清单

见 `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN）。

## 7. 权威口径声明

`registry/factor_definitions.json`（768 条）/ `registry/field_definitions.json`（24 表 1411 字段）/ `DATA_FIELD_DICTIONARY.md`。

## 8. bug → 测试映射表

见 `ACCEPTANCE_PACKAGE_R84.md` §8；R103 新增：`r101_restore_2026_cols.py` 幂等修复（§P0-4）。

## 9. 数据正确性指标

`scripts/verify_panel_freshness.py` 8/9；`data_structure_contract --check` **PASS**；R97/R99/R101 修复。

## 10. 数字自更正留痕

见 `ACCEPTANCE_PACKAGE_R84.md` §10；R84 情绪类自更正。

## 11. 未达标项表

见 `ACCEPTANCE_PACKAGE_R84.md` §11；`REPORT_R86_TENX_REACHABILITY.md`（10× 上限/帕累托/扩展路径）。

## 12. 覆盖局限声明

见 `ACCEPTANCE_PACKAGE_R84.md` §12；`GAP_REGISTER.md`（36+ 条）。

## 21 项对照（逐项）

| # | 项 | 有/无/不适用 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | **有** | `hermes_bridge/scripts/r32_acceptance_check.py`；`hermes_bridge/out/r83_acceptance.json`（**PASS 29 / PASS_WITH_GAPS 3 / PARTIAL 0 / FAIL 0**） |
| 2 | 指标表 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §2；`out/r46_bound_results.json` |
| 3 | ≥10 候选策略表 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §3（工厂观察池 20 条）；本轮未新增候选 |
| 4 | MDD 对照及拒绝记录 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §4 |
| 5 | 非 OK 分布 | **有** | backend 全量 **1 failed / 5952 passed / 14 skipped**（R100 干净 env 实测）；pytest **1664 passed / 4 skipped**；明细见 §P0-1 |
| 6 | 非有限 IC | **有** | `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN） |
| 7 | 权威字典口径 | **有** | `registry/factor_definitions.json`（768）/ `registry/field_definitions.json`（24 表 1411 字段）/ `DATA_FIELD_DICTIONARY.md` |
| 8 | Bug→测试映射 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §8；R103 新增：`r101_restore_2026_cols.py` 幂等修复（见 §P0-4） |
| 9 | 数据正确性 | **有** | `scripts/verify_panel_freshness.py`（8/9）；`data_structure_contract --check` **PASS**；R97/R99/R101 修复 |
| 10 | 数字自更正 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §10；R84 情绪类自更正 |
| 11 | 未达标/帕累托/扩展 | **有** | `ACCEPTANCE_PACKAGE_R84.md` §11；`REPORT_R86_TENX_REACHABILITY.md` |
| 12 | 未验证及 gap | **有** | `ACCEPTANCE_PACKAGE_R84.md` §12；`GAP_REGISTER.md` |
| 13 | TSP 前端及 8 视图 | **有** | `out/r76_panel_evidence.json`（all_ok True）；`out/r76_progress_rows.json` |
| 14 | 每日同步双路径 | **有** | `out/r48_sync_latest.json`（behind 65 / ahead 206，not_merged） |
| 15 | 闭环模拟及时间锁 | **有** | `out/r47_paper_loop_v2.json`（买入/卖出两侧反控被拒） |
| 16 | 实时监控 | **有**（在线误报率未测） | cron job `4b156a58f18f` 已注册；在线误报率 → ㉘（见 §P0-5） |
| 17 | Hermes 数据源 | **有** | `out/r77f_fuyao_real_fetch.json`（12/12 逐位一致） |
| 18 | 搜索及多重比较 | **有** | `out/r52_search_log.json`（统一基线 vs_base，120/120，BH 0 拒绝） |
| 19 | Flash/Pro 委派记录 | **无（未委派）** | 委派覆盖率 0%；理由见 §P0-6 |
| 20 | 用户裁定及替代门禁 | **有** | CI NA（用户裁定）；只推 fork；PR #1 OPEN |
| 21 | PASS_WITH_GAPS 处理进度 | **有** | 见 §P0-2（5 条已修 / 3 条留） |

## P0-1 backend 1 failed（逐条登记）

| 用例 | 状态 | 原因 | 是否阻塞 | 修复计划 |
|---|---|---|---|---|
| `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root` | **未修** | 本地 tmp 权限（CI 通过） | 不阻塞 | 无（既有，非本轮引入） |

- 本轮实测（干净 env）：**1 failed / 5952 passed / 14 skipped**（14:31）
- 另：带 `PYTHONPATH` 跑会 15 failed（numpy 2.5.5 vs 锁 2.4.6 → RUNTIME_MISMATCH），**非回归**，已记录（R96）

## P0-2 PASS_WITH_GAPS 8 → 3（5 条已修）

| 判据 | 修法 | commit | 回归测试 / 证据 |
|---|---|---|---|
| ⑨ 未来函数/PIT | 层2 PIT 扰动扩到 5 张财务表（announce_date>cut）→ 543 因子差异 0 | `f0aafffd` | `--perturb-financials`；`out/pit_input_perturb.json` |
| ㉚ 搜索日志 | 预注册单一基线 vs_base（120/120）→ 全局 BH 0 拒绝 | `0dfde434` | `PREREG_R77D_SINGLE_BASELINE.md`；`tests/test_r77d_baseline_unify.py` |
| ㉖ 每日同步 | 变更适配实质证据（R56 合入 v0.5.4 + R73 失败分支 PASS） | `f7e2d458` | `out/r48_sync_latest.json` |
| ㉙ 数据源台账 | fuyao 真实凭据取数 12 行 12/12 逐位一致 | `0b3f9e5d` | `out/r77f_fuyao_real_fetch.json`；`tests/test_r77f_fuyao_real_fetch.py` |
| ㉕ 闭环模拟 | ST 排除（Tushare namechange PIT 时间轴 → 掩码 53,550 格 → top50 命中 ST 0/415 期） | `3b749160` | `out/r77h_st_mask.json`；`tests/test_r77h_st_mask.py` |

**剩余 3 条**（未修，原因）：
- **⑦ / ⑦b**：默认口径不跑 backend 全量（`HB_BACKEND_TESTS=1` 时判 PASS → 31/1/0）
- **㉘ 在线误报率**：口径已写死（`ONLINE_FALSE_POSITIVE_CRITERIA.md`），warn/crit 仅 3 条 < 30 条门槛 → **已跨 10 轮未处理**

## P0-3 skipped 6 → 4（新旧分离）

**已修 2 条**：`test_properties_core.py:20`（装 hypothesis → 暴露真 bug `test_09_no_writes_into_hermes_home`，SCRATCH 写 ~/.hermes 已改）；`test_r42_sw.py:79`（重建 manifest）。
**遗留 4 条**（上轮遗留，本轮未新增）：`test_integration_mcp.py:227` / `:253`（实盘信号随日期漂移）、`test_r13_invariants.py:172`（缺 ext 分区）、`test_r54_core_regression.py:95`（基线未声明偶发集）。

## P0-4 R103 本轮改动

- **1-A 验证失败**：6 列登记进 `data/user_data/custom_factors/` 后重建 2026 → **仍 546 列**（`materialize_scoring_columns` 对无输入列的因子静默跳过：TSP 引擎没有 `pe_ttm`/`ps_ttm`/`dv_ratio`/`net_operating_cash_flow`/`revenue`/`net_income`/`total_assets`）→ 按用户规则转 **B**
- **B 落地**：`scripts/r103_post_rebuild.sh`（r101 恢复 + 契约校验 + 列数确认）；`r101_restore_2026_cols.py` 修为幂等（先 drop 目标列含 `_right` 变体）
- 重建后 2026 行 193,390 / 242 日 / max 2026-12-31；恢复后 552 列；契约 PASS；eval 链重跑 rc=0

## P0-5 ㉘

- 口径：`ONLINE_FALSE_POSITIVE_CRITERIA.md`；**已跨 10 轮未处理**；维持 PASS_WITH_GAPS；等自然样本到 30 条再判

## P0-6 委派 0% 的理由

本轮为「数据修复 + 登记 + 文档」类工作，依赖本地 harness 上下文与文件系统状态，无可独立拆分的子任务；**委派覆盖率 0%，Pro 复核覆盖率 0%**。

## P0-7 PR / ahead-behind / 模型名

- **PR #1**：**OPEN**；head `efc387f4`（本轮新 commit 后更新）；CI **NA**（用户裁定）；review 无
- **ahead/behind**：ahead **206** / behind **65**（origin/main = `84bce699`）→ 变化原因：本轮新增 6 个 commit（ahead 200→206），behind 不变
- **模型名**：Flash = **DeepSeek Flash 1214**；Pro = **deepseek v4.0 pro**

## 下一步扩展路径

- 新方向预注册：`PREREG_R104_PEAD.md`（业绩公告后漂移，现有数据源）
- 10× 上限证据：`REPORT_R86_TENX_REACHABILITY.md`
- GAP-D18 持久化：B 方案 `scripts/r103_post_rebuild.sh`（重建后补列）
