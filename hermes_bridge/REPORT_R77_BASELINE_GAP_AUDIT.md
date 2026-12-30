# R77 —— 基线核验 + 遗留缺口审计（2026-12-30）

> 起点：HEAD `384469b8`（R77d），分支 `feature/r28-build-optimize`，工作区干净，fork 已推送；TSP `v0.5.4`，`/health` 正常。
> 本文件只记录 R77 实测与处理；不重写历史。

## 1. 基线核验（实测，2026-12-30）

| 项 | 实测 | 备注 |
|---|---|---|
| git HEAD | `384469b8`；working tree 干净；ahead 150 / behind 0 | 开工时 |
| TSP 服务 | `{"status":"ok","version":"0.5.4","mode":"free"}` | `/health` |
| `bin/verify` | 首次 **210 PASS / 1 FAIL** → 修 ruff 后 **211 PASS / 0 FAIL / 0 SKIPED** | 见 §2 |
| `hermes_bridge` pytest | **1637 passed / 6 skipped** | 与 R76f 一致 |
| backend 全量（`HB_BACKEND_TESTS=1`） | **1 failed / 5952 passed / 14 skipped**（875.65s） | 与基线一致，无新增回归 |
| 32 项判据（默认） | PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0 | |
| 32 项判据（`HB_BACKEND_TESTS=1`） | **PASS 26 / PASS_WITH_GAPS 6 / PARTIAL 0 / FAIL 0**（实测确认，`out/r77_acceptance.json`） | ⑦b 转 PASS；⑦ 由 ⑦b=PASS 触发转 PASS |
| 验收包 | R76 版 20 项 + §14；R77 起扩到 21 项（第 21 项 PASS_WITH_GAPS 处理进度，见 §4） | |

## 2. 本轮发现并修复的门禁缺陷

| 缺陷 | 证据 | 修复 | 回归 |
|---|---|---|---|
| `bin/verify` R11「删代码后 pytest 全绿 + ruff 通过」FAIL | `ruff check scripts bridge tests` → `scripts/r77_hs300_fetch.py:I001 import 排序`（R77c 新增脚本） | `ruff --fix`（import 排序） | 重跑 verify → **211 PASS / 0 FAIL**（`/tmp/r77_verify2.log`） |
| ⑦ 的缺口「backend/tests 未跑」无法关闭 | `c7_tests` 硬编码 PASS_WITH_GAPS | 改判：若本轮 `HB_BACKEND_TESTS=1` 且 ⑦b 判 PASS，则 ⑦ 判 PASS（否则维持） | 改为 `c7b` 先于 `c7`；`HB_BACKEND_TESTS=1` 实跑验证 |

## 3. 8 条 PASS_WITH_GAPS 逐条审计（本轮处理状态）

| 判据 | 缺口（原文） | 本轮处理 | 现状 / 出路 |
|---|---|---|---|
| ⑦ 核心功能未破坏 | 「backend/tests 由 ⑦b 覆盖（默认未运行）」 | **已修 → PASS**（`HB_BACKEND_TESTS=1` 本轮实跑 ⑦b=PASS） | 默认不跑时仍 PASS_WITH_GAPS（设计） |
| ⑦b TSP 核心回归 | 「本轮未运行 backend/tests」 | **已修 → PASS**（本轮实跑：1 failed / 5952 passed / 14 skipped；基线失败 1 本轮 1，**新增回归 0**） | 失败用例与基线同一条（本地 tmp 权限），未修 |
| ⑨ 未来函数/PIT | 「层2 只扰动价量输入、财务 PIT 靠既有回归」 | **未修**（已跨 8 轮未处理 R70–R77） | 需把扰动扩展到财务输入列并重跑层2 |
| ㉕ R47 闭环模拟交易 | 「ST 5% 涨跌停缺口 E13」 | **未修** | 需在有 ST 标记数据上补测；当前数据无 ST 列 |
| ㉖ R48 每日同步 | 「路径=no_change_only（真实变更适配路径未演练）」 | **未修** | 需真实上游变更触发一次 `change_path_exercised` |
| ㉘ R50 监控门控 | 「离线误报率，非在线误报率」 | **未修** | 需在线观察窗口积累真实告警计数 |
| ㉙ R51 数据源台账 | 「R71 dummy key 通路 PASS，真实取数未验证」 | **未修** | 需 fuyao 真实 key 下 daily/financial failover 实取 |
| ㉚ R52 搜索日志 | 「混用基线 vs_base / vs_C20」 | **未修** | 需预注册单一基线口径后重算全局 BH（不可回溯改判） |

> 本轮未新增 PASS_WITH_GAPS。8 条中 2 条（⑦ / ⑦b）已修转 PASS，剩 6 条「已跨 8 轮未处理」。

## 4. 6 条 skipped 逐条（新旧分离）

| # | 测试 | 新旧 | 原因 | 分类 | 可恢复？ |
|---|---|---|---|---|---|
| 1 | `tests/test_properties_core.py:20` | 上轮遗留 | 需要 hypothesis：用 .venv 运行 | 环境（backend venv 无 hypothesis） | 可：装 hypothesis |
| 2 | `tests/test_integration_mcp.py:227` | 上轮遗留 | 实盘信号随日期漂移（600519.SH 当日无卖出信号） | 数据/时间依赖 | 否（需固定历史日重放） |
| 3 | `tests/test_integration_mcp.py:253` | 上轮遗留 | 同上（去重验证） | 数据/时间依赖 | 否 |
| 4 | `tests/test_r13_invariants.py:172` | 上轮遗留 | 缺 ext 分区（`data/ext_data/hb_r7_score_i19fix` 已于 R27 归档 `.backups/ext_cleanup_r27/phaseB/`） | 数据缺失（归档） | 可：从归档恢复（需决定） |
| 5 | `tests/test_r42_sw.py:79` | 上轮遗留 | manifest 未生成（`data/research/r42_sw_l1/_manifest.json`） | 数据缺失 | 可：重跑 R42 lab 生成 manifest |
| 6 | `tests/test_r54_core_regression.py:95` | 上轮遗留 | 本轮基线未声明已知偶发集 | 测试基线声明 | 可：声明偶发集 |

## 5. backend 1 failed 逐条现状

| 用例 | 状态 | 说明 |
|---|---|---|
| `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root` | **未修**（未阻塞） | 本地 tmp 权限（CI 通过）；本轮实跑仍 1 failed；基线同一条；新增回归 0 |
| 本轮 passed / failed / skipped | **5952 / 1 / 14** | 与 R70 基线一致 |

## 6. 下一轮（R78）候选动作（按优先级）

1. ⑨：把层2 L2 扰动扩到财务输入列（当前只扰价量），重跑网格 → 若 0 变化可判 PASS。
2. ㉚：预注册「单一基线（vs_base）」并重算 120 条全局 BH（读数会变 0 拒绝），新段落里同时保留旧混用口径记录。
3. ㉖：等一次真实上游变更，或构造隔离上游变更演练 `change_path_exercised`。
4. skipped：装 hypothesis（①）、恢复归档表（④）或补 manifest（⑤）→ 可各减 1 条 skip。
5. 10× 目标：R77 新增的连续轴指标（vs 沪深300）显示最高连续 Calmar 0.33（H05_ind_top10）；需新预注册搜索空间，不再回头用旧 120 条。
