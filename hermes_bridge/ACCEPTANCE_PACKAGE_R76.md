# ACCEPTANCE_PACKAGE_R76 —— 20 项验收包（本轮汇总，2026-12-29，R76f 修订）

> 分支 `feature/r28-build-optimize`；本文件为 **R76f** 版本（评审后修订：补 12 个判据锚点、统一数字）。
> 判据 32 项：**PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**（不得宣称全绿）。
> 门禁：`bin/verify` 211 PASS / 0 FAIL / exit 0（新增 r32 判据项）；`hermes_bridge` pytest 1637 passed / 6 skipped；ruff All checks passed。

## 1. 验收判据脚本
- `scripts/r32_acceptance_check.py`（32 项）：本轮新增 `--json-out`、㉗ 面板子项、第 32 项「条款覆盖登记」。
  - 变更说明：验收包由 19 项扩到 20 项（新增第 20 项条款覆盖登记）→ 新增第 32 条判据。
- `tests/test_r76_progress_panel.py`（8 条，本轮新增）：契约 / 8 视图 / node --check / 只读 / 分发 sha / 行级一致 / gap 展开 / 可追溯与过期探测。
- `bin/verify` 本轮接入 `r32_acceptance_check.py`（评审指出 32 项判据不在门禁里 → FAIL 无人发现）。
- 本轮修复：c10 因本文件缺 12 个 `## N.` 锚点而 FAIL → 已补齐；`r76_gate_snapshot.py` 失败判定补 `rc==0 and passed>0 and exit_code==0`。
- 复现：`cd hermes_bridge && ../backend/.venv/bin/python scripts/r32_acceptance_check.py --json-out out/r76_acceptance.json`

## 2. 基线 / 候选指标表
| 项 | 值 | 来源 |
|---|---|---|
| 基线 C00（跨轮引用） | CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330 | `out/r46_bound_results.json#baseline` |
| 本轮门禁 | `bin/verify` 211 PASS / 0 FAIL；pytest 1637 passed / 6 skipped | `out/r76_gate.json` |
| 10× 目标 | Calmar 13.297；需 CAGR 80.06% / 所需 Sharpe ≈ 9.71 | `out/r46_bound_results.json#verdict`（原文） |
| 候选最高 | OOS Calmar 2.2175 / Sharpe 1.390（差 7.0×） | `out/r52_search_log.json#summary`（跨轮引用） |

## 3. 策略候选表
- 12 轮 / **120 条候选**（跨轮引用 `out/r52_search_log.json`）；本轮为面板/验收/门禁工作，**无新增候选**。
- 逐轮校正见 `out/r52_search_log.json#per_round_correction`。

## 4. 回撤硬约束对照表
- 基线 MDD **−6.0210%**（`mdd_floor`）；候选 MDD 不劣化通过 **69 / 120**；命中 10× 目标 **0**；两者同时 **0**。
- 拒绝记录：`out/r52_search_log.json#rounds`（每轮逐条）；收益与回撤冲突时回撤优先（本轮无例外）。

## 5. 非 ok 分布表
- `hermes_bridge` pytest：**0 failed**；6 skipped（逐条，`out/r76_gate.json#pytest.skipped_tests`）：
  1. `tests/test_properties_core.py:20` — 需要 hypothesis：用 .venv 运行
  2. `tests/test_integration_mcp.py:227` — 实盘信号随日期漂移：当日 600519.SH 无卖出信号
  3. `tests/test_integration_mcp.py:253` — 实盘信号随日期漂移：同上
  4. `tests/test_r13_invariants.py:172` — 缺 ext 分区（`data/ext_data/hb_r7_score_i19fix` 已在 R27 归档 `.backups/ext_cleanup_r27/phaseB/`）
  5. `tests/test_r42_sw.py:79` — manifest 未生成（`data/research/r42_sw_l1/_manifest.json`）
  6. `tests/test_r54_core_regression.py:95` — 本轮基线未声明已知偶发集
- backend 全量（跨轮引用 R70）：1 failed / 5952 passed — `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限，CI 通过）。
- 本轮失败测试逐条登记：0 条（`failed_tests: []`）。

## 6. 非有限 IC 因子清单
- `out/factor_eval_v1.parquet`（2286 行 × 27 列，762 因子 × 3 窗口）；`ls_t` 为 NaN 的 5 个因子（整列空）：`uf_alph_alpha026_v2`、`uf_gith_resmom_6m`、`uf_idio20`、`uf_zb_dmi_pdi_adx`、`uf_zb_dmi_pdi_adxr`。
- 计数前已过滤 NaN/Inf。

## 7. 权威口径声明
- 字段字典 `DATA_FIELD_DICTIONARY.md`、因子字典 `FACTOR_DICTIONARY.md`、`registry/factor_definitions.json`（762 条，effective 749）；并存口径的权威版本与废弃计划见两字典头部。
- 单位口径：`volume`=股、`amount`=元、`turnover_rate`=百分比（5.0=5%）。

## 8. bug → 测试映射表
| 缺陷（本轮评审） | 修复 | 测试 |
|---|---|---|
| c10 判据 FAIL（验收包缺 12 锚点） | 本文件补 12 节 | `bin/verify` 新增 r32 判据检查 |
| 面板缺口计数把非分级行算进缺口（9 vs 8） | `ext_pages/hb_progress.js` 用 GRADES 集合 | `test_G2_eight_views_present` / `test_G7` |
| 面板「10× 不可达」硬编码 | 发布器改读 `r46_bound_results.json#verdict` 原文 | `test_G6_rows_match_source_products` |
| gate 判定漏洞（pytest 崩溃也返回 0） | `r76_gate_snapshot.py` 返回条件补 `rc==0 and passed>0` | 本轮人工复跑 |
| 验收包齐全性写死「20 项」 | 改读 ⑩ 判据条目 | `test_G6` |
| 数字自更正未统一（1639/4 vs 1637/6） | 重跑 acceptance + 重发布 hb_progress | `test_G6` 逐位一致 |

## 9. 数据正确性指标
- `hb_progress` 快照表 111 行，与 `out/r76_progress_rows.json` 逐位一致（G6 实测）。
- `factor_values` 546 列 × 17 年（2010–2026）；`factor_eval_v1.parquet` 2286 行 × 27 列；数据源台账 3 源（`out/r51_datasource_ledger.json`）。
- 数据审计：`out/r16_data_audit.json`；`scripts/data_structure_contract.py --check` PASS。

## 10. 数字自更正留痕
| 曾报告 | 真实 | 错因 | 统一位置 |
|---|---|---|---|
| pytest 1639 passed / 4 skipped（R76c） | **1637 passed / 6 skipped** | 2 条测试因 R27 归档数据缺失而 skip（无 failed） | COVERAGE_REGISTRY / REPORT_R76 / 本文件 / 面板 |
| 判据 31 项 PASS 23 / 8 | **32 项 PASS 24 / 8** | 新增第 32 项「条款覆盖登记」 | COVERAGE_REGISTRY / REPORT_R76 / 本文件 |
| 面板「10× 目标结构性不可达」 | r46 verdict 原文：「只能判『当前已试路径未达标』，不得写『不可达』」 | 发布器硬编码 | 发布器改读 verdict |
| 需 Sharpe 9.58 | **≈ 9.71** | 口头估算未取产物 | 本文件 §2 |
| 1638 passed / 4 skipped（COVERAGE_REGISTRY） | 1637 / 6 | 同上 | 已改 |

## 11. 未达标项表
| 项 | 现状 | 原因/证据 | 帕累托判断 | 扩展路径 |
|---|---|---|---|---|
| 10× 收益目标（Calmar 13.30） | **未达标** | 需 CAGR 80.06%、Sharpe ≈9.71；120 条实测最高 1.390（差 7.0×）；r46 上界证明 | 真冲突：MDD 不劣化（硬约束）与 10× 收益不可同时满足 | 外部数据 / 分钟级 / 对冲与现金管理 / 预注册新判据 |
| 8 条 PASS_WITH_GAPS | 已披露 | 见 §12 | — | 逐条补测 |
| TSP OOM 性能优化 | NA | 基线未 OOM，按口径不强制 | — | — |
| GitHub CI | NA | 用户裁定「只作版本管理」 | — | 已登记 `COVERAGE_REGISTRY.md` |

## 12. 覆盖局限声明
- 8 条 PASS_WITH_GAPS（同条进入）：⑦ 只跑 hermes_bridge/tests；⑦b 需 `HB_BACKEND_TESTS=1`；⑨ PIT 层2 只扰动价量；㉕ ST 5% 涨跌停缺口 E13；㉖ 契约测试真失败后的回退决策链未验证；㉘ 在线误报率未验证；㉙ fuyao failover daily/financial 真实取数未验证；㉚ 搜索日志 BH 混用两基线口径。
- 6 条 skipped 测试（逐条见 §5）；其中 2 条因 R27 归档数据缺失，1 条缺 hypothesis，2 条实盘信号日期漂移，1 条偶发集未声明。
- 未验证：TSP OOM 未触发；GitHub CI 已裁定 NA；backend 全量（⑦b）默认未跑。
- 本轮评审 P0/P1 修复后：c10 锚点、数字统一、面板硬编码、gate 判定、r32 入 verify 均已处理；`out/` 仍被 .gitignore（证据通过 `R76_ARTIFACT_MANIFEST.json` 的 sha256 登记）。

## 下一步扩展路径
- A 外部数据（另类 / 分钟级，需权限与采购）；B 对冲与现金管理（此前禁杠杆、无期货账户）；C 预注册新判据后重做样本外 + 多重比较校正。

## 13. 20 项验收包对照（本轮产物）
| # | 验收项 | 本轮产物 / 证据 | 状态 |
|---|---|---|---|
| 1 | 判据脚本入库 | `scripts/r32_acceptance_check.py`；`out/r76_acceptance.json`（32 项） | PASS |
| 2 | 指标表 | `out/r46_bound_results.json`（基线）；`out/r76_gate.json`（verify/pytest） | PASS |
| 3 | ≥10 条策略候选 | `out/r52_search_log.json`（12 轮 / 120 条） | PASS |
| 4 | 回撤对照表 + 拒绝记录 | `out/r46_bound_results.json#pareto_front`；r52 summary | PASS |
| 5 | 非 ok 分布 | `out/r76_gate.json`：`failed_tests: []`；6 skipped 逐条见 §5 | PASS_WITH_GAPS |
| 6 | 非有限 IC 清单 | `out/factor_eval_v1.parquet` | PASS |
| 7 | 权威口径 | `DATA_FIELD_DICTIONARY.md` / `FACTOR_DICTIONARY.md` | PASS |
| 8 | bug → 测试映射 | `tests/test_r76_progress_panel.py`（8 条） | PASS |
| 9 | 数据正确性 | `out/r16_data_audit.json`；`data_structure_contract.py --check` | PASS |
| 10 | 数字自更正留痕 | §10（1639/4→1637/6、31→32、不可达→未达标、9.58→9.71） | PASS |
| 11 | 未达标项 | §11 | PASS_WITH_GAPS |
| 12 | 覆盖局限 | §12 | PASS_WITH_GAPS |
| 13 | 前端可用性（含面板 8 视图） | ㉗ 明细含 `进度面板(8视图)=ok`；`out/r76_panel_tabs.json` | PASS |
| 14 | 每日同步 | `out/r48_sync_latest.json`；`out/r73_sync_branches.json` | PASS_WITH_GAPS |
| 15 | 闭环模拟 | `out/r47_paper_loop_v2.json` | PASS_WITH_GAPS |
| 16 | 实时监控 | `out/cron_heartbeat.jsonl`；cron 已注册并实测触发 | PASS_WITH_GAPS |
| 17 | Hermes 数据源 | `out/r51_datasource_ledger.json`；`out/r64_failover_drill*.json` | PASS_WITH_GAPS |
| 18 | 搜索日志与多重比较 | `out/r52_search_log.json`（BH executed，n=120，拒绝 10） | PASS_WITH_GAPS |
| 19 | 委派记录 | `DELEGATION_LOG_R61.md`；本轮评审由 Pro 子代理执行（见委派批次 deleg_3203d98f） | PASS_WITH_GAPS |
| 20 | 条款覆盖登记 | `COVERAGE_REGISTRY.md` | PASS |

## 复现
```
cd hermes_bridge
../backend/.venv/bin/python scripts/r76_install_panel.py
../backend/.venv/bin/python scripts/r76_publish_progress.py
../backend/.venv/bin/python scripts/r32_acceptance_check.py --json-out out/r76_acceptance.json
../backend/.venv/bin/python scripts/r76_gate_snapshot.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify
```
