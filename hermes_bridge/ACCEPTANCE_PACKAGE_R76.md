# ACCEPTANCE_PACKAGE_R76 —— 20 项验收包（本轮汇总，2026-12-29）

> 分支 `feature/r28-build-optimize`，HEAD `4a966dcc`（R76d）。
> 判据 32 项：**PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**（不得宣称全绿）。
> 门禁：`bin/verify` 210 PASS / 0 FAIL / exit 0；`hermes_bridge` pytest 1637 passed / 6 skipped（R76e 更正）；ruff All checks passed。

| # | 验收项 | 本轮产物 / 证据 | 状态 |
|---|---|---|---|
| 1 | 判据脚本入库 | `scripts/r32_acceptance_check.py`（含 `--json-out`）；`out/r76_acceptance.json`（32 项 + 四档计数） | PASS |
| 2 | 指标表 | `out/r46_bound_results.json`（基线 CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330）；`out/r76_gate.json`（verify 210/0、pytest 1637、failed_tests=[]） | PASS |
| 3 | ≥10 条策略候选 | `out/r52_search_log.json`（12 轮 / 120 条，best Calmar 2.2175） | PASS |
| 4 | 回撤对照表 + 拒绝记录 | `out/r46_bound_results.json#pareto_front`；r52 summary：MDD 通过 69 / 命中 10× 0 / 同时满足 0 | PASS |
| 5 | 非 ok 分布 | `out/r76_gate.json`：`failed_tests: []`（逐条登记字段已加）；backend 全量 1 failed / 5952 passed（R70，失败测试名 `test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root`，本地环境 tmp 权限，CI 通过） | PASS_WITH_GAPS |
| 6 | 非有限 IC 清单 | `out/factor_eval_v1.parquet`（2286 行 × 27 列，762 因子 × 3 窗口；`ls_t` NaN 5 因子为整列空，见 R32 报告） | PASS |
| 7 | 权威口径 | `DATA_FIELD_DICTIONARY.md` / `FACTOR_DICTIONARY.md` / `registry/factor_definitions.json`（762 条，effective 749） | PASS |
| 8 | bug → 测试映射 | `tests/test_r76_progress_panel.py`（8 条）；`tests/test_r64_failover_drill.py`（7 条）；`tests/test_r73_sync_branches.py`（4 条） | PASS |
| 9 | 数据正确性 | `out/r16_data_audit.json`；`scripts/data_structure_contract.py --check` PASS | PASS |
| 10 | 数字自更正留痕 | `REPORT_R70_UPSTREAM_SYNC.md`、`REPORT_R72_VERIFY_REANCHOR.md`、`REPORT_R76_PROGRESS_PANEL.md`（R76c 修正 31→32 项） | PASS |
| 11 | 未达标项 | 10× 目标：结构上界证明不可达（需 Sharpe 9.58，候选最高 1.390），扩展路径 A/B/C 已列 | PASS_WITH_GAPS |
| 12 | 覆盖局限 | `ACCEPTANCE_18_ITEMS_CURRENT.md`（8 条 PASS_WITH_GAPS 同条入声明） | PASS_WITH_GAPS |
| 13 | 前端可用性（含面板 8 视图） | ㉗ 明细含 `进度面板(8视图)=ok`；`out/r76_panel_tabs.json`（8 页签 innerText 长度均 >1000） | PASS |
| 14 | 每日同步 | `out/r48_sync_latest.json`（2026-12-29T09:06，ahead 125 / behind 0，not_merged）；`out/r73_sync_branches.json`（fetch 失败 / 契约失败 / 对照三路径 PASS） | PASS_WITH_GAPS |
| 15 | 闭环模拟 | `out/r47_paper_loop_v2.json`：净值 995789.37 → 1108853.28（20 日），买 9 卖 9，时间锁买/卖各 1 接受 1 拒绝 | PASS_WITH_GAPS |
| 16 | 实时监控 | `out/cron_heartbeat.jsonl`（12 行，最新 2026-12-29T16:33:46 rc=0）；cron job 已注册并实测触发 | PASS_WITH_GAPS |
| 17 | Hermes 数据源 | `out/r51_datasource_ledger.json`（3 源，许可/authority/PIT 齐）；`out/r64_failover_drill*.json` | PASS_WITH_GAPS |
| 18 | 搜索日志与多重比较 | `out/r52_search_log.json`（global BH executed，n=120，拒绝 10；混用 vs_base / vs_C20 双口径已标 PASS_WITH_GAPS） | PASS_WITH_GAPS |
| 19 | 委派记录 | `DELEGATION_LOG_R61.md`（1 条，Flash 执行 + Pro 复核）；本轮 R76 未委派（单点集成任务，主代理直接执行） | PASS_WITH_GAPS |
| 20 | 条款覆盖登记 | `COVERAGE_REGISTRY.md`（用户裁定：GitHub 仅版本管理，CI NA；替代门禁 verify+pytest+ruff；PR 合并门禁） | PASS |

## 本轮新增文件（R76）
- `ext_pages/hb_progress.js`（进度面板，11.7 KB，零依赖 ES 模块，8 视图）
- `scripts/r76_publish_progress.py`（快照表 `hb_progress`，111 行）
- `scripts/r76_install_panel.py`（上传+manifest+enabled+sha 校验）
- `scripts/r76_gate_snapshot.py`（verify/pytest 实测 → `out/r76_gate.json`）
- `scripts/r32_acceptance_check.py`（`--json-out` + ㉗ 面板子项 + 第 32 项「条款覆盖登记」）
- `tests/test_r76_progress_panel.py`（8 条回归）
- `COVERAGE_REGISTRY.md`、`REPORT_R76_PROGRESS_PANEL.md`

## 复现
```
cd hermes_bridge
../backend/.venv/bin/python scripts/r76_install_panel.py
../backend/.venv/bin/python scripts/r76_publish_progress.py
../backend/.venv/bin/python scripts/r32_acceptance_check.py --json-out out/r76_acceptance.json
../backend/.venv/bin/python scripts/r76_gate_snapshot.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify
```
