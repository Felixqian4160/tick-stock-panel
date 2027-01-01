# ACCEPTANCE_PACKAGE_R123 — 21 项验收包（逐项：有/无/不适用 + 产物路径）

> 轮次：R123（2027-01-01）｜ HEAD `3b0cba3f` ｜ 分支 `feature/r28-build-optimize` ｜ PR #1 OPEN（head = HEAD）

## 1. 验收判据脚本

`scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（**28 PASS / 4 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL**）。

## 2. 基线 / 候选指标表

C00 基线：CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330；10× 目标 Calmar 13.297。详见 `ACCEPTANCE_PACKAGE_R84.md` §2、`out/r46_bound_results.json`。

## 3. 策略候选表

≥10 候选（工厂观察池 20 条）见 `ACCEPTANCE_PACKAGE_R84.md` §3；**本轮无新候选产物，沿用 R84**。

## 4. 回撤硬约束对照表

见 `ACCEPTANCE_PACKAGE_R84.md` §4；失败路径总表见 `FAILED_PATHS.md`（MDD 不劣于 −6.02% 的通过/拒绝记录）。

## 5. 非 ok 分布表

backend 全量 **1 failed / 5952 passed / 14 skipped**（R119 干净 env 实测）；pytest **1664 passed / 4 skipped**。

## 6. 非有限 IC 因子清单

见 `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN）。

## 7. 权威口径声明

`registry/factor_definitions.json`（768 条）/ `registry/field_definitions.json`（24 表 1411 字段）/ `DATA_FIELD_DICTIONARY.md`。

## 8. bug → 测试映射表

见 `ACCEPTANCE_PACKAGE_R84.md` §8；本轮：日期敏感 `tests/test_integrity_symbol_repair.py`（冻结 `TODAY` + 元旦断言守卫）。

## 9. 数据正确性指标

`scripts/verify_panel_freshness.py` **9/9**；`data_structure_contract --check` **PASS**。

## 10. 数字自更正留痕

| 项 | 曾报告 | 实际 | 错因 |
|---|---|---|---|
| 日期敏感测试 | R115：`test_targeted_repair_passes_defect_symbols_and_selfheals` 记「**偶发**」 | **日期错位**：`TODAY` 双重用途（写分区 + 扫描期望），`TODAY` 为交易日时「写 day-1 / 扫 today」错位 → **可预测** | 把跨夜 `TODAY` 变化误判为随机偶发，未查 `TODAY` 的双重用途 |

- 曾报告出处：`REPORT_SUMMARY_R90_R115.md` §3.1 + R115 本轮回复。
- 更正依据：R118 冻结 `TODAY = date(2027,1,1)`（元旦）→ 10 passed；R123 加 `assert (TODAY.month, TODAY.day)==(1,1)` 守卫。
- **根因未改**（`TODAY` 仍双重用途）→ 已写入 `REPORT_SUMMARY_R90_R122.md` §4 第 8 条。
- 替换范围：`REPORT_SUMMARY_R90_R122.md` §3.1 / §3.5 均改为「临时修（冻结非交易日）」，**不新旧并存**。

## 11. 未达标项表

10× 未达（命中 0；最高 OOS Calmar 1.42 V2a 不显著）；见 `FAILED_PATHS.md`。**本轮未重测 10×，R86 上限证据仍为最近有效上界**。

## 12. 覆盖局限声明

`REPORT_SUMMARY_R90_R122.md` §6：**GAP-D19**（可探索空间枯竭，P0）、**GAP-D20**（allow_paths 债务，P1）、㉘（已知局限：观察窗口不足，3 条 < 30）、㉖（临时，behind=65）、GAP-D17 / D18（上游）。**不得宣称全绿。**

## 下一步扩展路径

- **GAP-D19**（可探索空间枯竭）下，须放宽至少一条边界才有新突破可能：① 分钟级（需 Pro+ 权限）② 另类数据（需采购）③ 行业 PIT 列（`out_date` 全空，需补数据）④ 跨市场（港股/美股）。
- 现有数据内的剩余结构性假设（如组合构造/风险管理）仍可继续预注册试，但按 `FAILED_PATHS.md` 的分布预期止步路径级失败。
- 详见 `FAILED_PATHS.md` §4 与 `GAP_REGISTER.md` GAP-D19。

## 21 项对照（逐项）

| # | 项 | 有/无 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | 有 | `scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（28/4/0/0） |
| 2 | 指标表 | 有 | `REPORT_SUMMARY_R90_R122.md` §3 |
| 3 | ≥10 候选策略表 | 有（**本轮无新产物，沿用 R84**） | `ACCEPTANCE_PACKAGE_R84.md` §3 |
| 4 | MDD 对照及拒绝记录 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §4；`FAILED_PATHS.md` |
| 5 | 非 OK 分布 | 有 | backend **1 failed / 5952 passed / 14 skipped**；pytest 1664/4 |
| 6 | 非有限 IC | 有 | `ACCEPTANCE_PACKAGE_R84.md` §6 |
| 7 | 权威字典口径 | 有 | `registry/factor_definitions.json` / `field_definitions.json` |
| 8 | Bug→测试映射 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §8 |
| 9 | 数据正确性 | 有 | `verify_panel_freshness.py` 9/9；contract PASS |
| 10 | 数字自更正 | 有 | 见 §10（本轮新增：日期敏感） |
| 11 | 未达标/帕累托/扩展 | 有 | `FAILED_PATHS.md`；`REPORT_R86_TENX_REACHABILITY.md` §4 |
| 12 | 未验证及 gap | 有 | `REPORT_SUMMARY_R90_R122.md` §6；`GAP_REGISTER.md`（GAP-D19 / D20） |
| 13 | TSP 前端及 8 视图 | 有 | `out/r76_panel_evidence.json`（all_ok True） |
| 14 | 每日同步双路径 | 有 | `REPORT_SUMMARY_R90_R122.md` §5.1 演练；behind 65 → ㉖ 临时 GAPS |
| 15 | 闭环模拟及时间锁 | 有 | `out/r47_paper_loop_v2.json` |
| 16 | 实时监控 | 有（㉘ 观察窗口不足，标已知局限） | cron `4b156a58f18f` |
| 17 | Hermes 数据源 | 有 | `out/r77f_fuyao_real_fetch.json`（12/12） |
| 18 | 搜索及多重比较 | 有（**本轮无新搜索，沿用 R77d/R52**） | `out/r52_search_log.json` |
| 19 | Flash/Pro 委派记录 | **无**（未委派；理由 = 依赖 out/ 未入库缓存） | `REPORT_R117_MID_FACTORS.md` §4.1 |
| 20 | 用户裁定及替代门禁 | 有 | CI NA（用户裁定）；PR #1 OPEN（head=HEAD `3b0cba3f`） |
| 21 | PASS_WITH_GAPS 处理进度 | 有 | `REPORT_SUMMARY_R90_R122.md` §3.5 |
