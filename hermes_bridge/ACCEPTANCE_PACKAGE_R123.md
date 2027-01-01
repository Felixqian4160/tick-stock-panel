# ACCEPTANCE_PACKAGE_R123 — 21 项验收包（逐项：有/无/不适用 + 产物路径）

> 轮次：R123（2027-01-01）｜ HEAD `47ee0a15` ｜ 分支 `feature/r28-build-optimize` ｜ PR #1 OPEN（head = HEAD）

| # | 项 | 有/无 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | 有 | `scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（28 PASS / 4 GAPS / 0 PARTIAL / 0 FAIL） |
| 2 | 指标表 | 有 | `REPORT_SUMMARY_R90_R122.md` §3；`ACCEPTANCE_PACKAGE_R84.md` §2 |
| 3 | ≥10 候选策略表 | 有（**本轮无新产物，沿用 R84**） | `ACCEPTANCE_PACKAGE_R84.md` §3 |
| 4 | MDD 对照及拒绝记录 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §4；`FAILED_PATHS.md` |
| 5 | 非 OK 分布 | 有 | backend **1 failed / 5952 passed / 14 skipped**（R119）；pytest 1664/4（§5 明细见下） |
| 6 | 非有限 IC | 有 | `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN） |
| 7 | 权威字典口径 | 有 | `registry/factor_definitions.json`（768）/ `field_definitions.json`（24 表 1411） |
| 8 | Bug→测试映射 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §8；`hermes_bridge/tests/`（1664） |
| 9 | 数据正确性 | 有 | `verify_panel_freshness.py` 9/9；`data_structure_contract --check` PASS |
| 10 | 数字自更正 | 有 | **见 §10（本轮新增：日期敏感）** |
| 11 | 未达标/帕累托/扩展 | 有 | `FAILED_PATHS.md`；`REPORT_R86_TENX_REACHABILITY.md` §4 |
| 12 | 未验证及 gap | 有 | `REPORT_SUMMARY_R90_R122.md` §6；`GAP_REGISTER.md`（新增 GAP-D19 / D20） |
| 13 | TSP 前端及 8 视图 | 有 | `out/r76_panel_evidence.json`（all_ok True） |
| 14 | 每日同步双路径 | 有 | §5.1 演练（`REPORT_SUMMARY_R90_R122.md`）；behind 65 → ㉖ 临时 GAPS |
| 15 | 闭环模拟及时间锁 | 有 | `out/r47_paper_loop_v2.json` |
| 16 | 实时监控 | 有（㉘ 观察窗口不足，标已知局限） | cron `4b156a58f18f` |
| 17 | Hermes 数据源 | 有 | `out/r77f_fuyao_real_fetch.json`（12/12） |
| 18 | 搜索及多重比较 | 有（**本轮无新搜索，沿用 R77d/R52**） | `out/r52_search_log.json` |
| 19 | Flash/Pro 委派记录 | **无**（未委派；理由 = 依赖 out/ 未入库缓存，见 `REPORT_R117_MID_FACTORS.md` §4.1） | — |
| 20 | 用户裁定及替代门禁 | 有 | CI NA（用户裁定）；PR #1 OPEN；只推 fork |
| 21 | PASS_WITH_GAPS 处理进度 | 有 | `REPORT_SUMMARY_R90_R122.md` §3.5（⑦ ⑦b ㉘ ㉖ 四条，逐条状态） |

## 10. 数字自更正（本轮新增 · P2-1）

| 项 | 曾报告 | 实际 | 错因 |
|---|---|---|---|
| 日期敏感测试 | R115：`test_targeted_repair_passes_defect_symbols_and_selfheals` 记「**偶发**」（单跑通过、整文件通过） | **日期错位**：`TODAY` 双重用途（写分区 + 扫描期望），`TODAY` 为交易日时「写 day-1 / 扫 today」错位 → 失败可预测 | 把跨夜 `TODAY` 变化误判为随机偶发，未查 `TODAY` 的双重用途 |

- 曾报告出处：`REPORT_SUMMARY_R90_R115.md` §3.1；本轮回复 R115。
- 更正依据：R118 冻结 `TODAY = date(2027,1,1)`（元旦）→ 10 passed；R123 加 `assert (TODAY.month, TODAY.day)==(1,1)` 守卫。
- **根因未改**（`TODAY` 仍双重用途）→ 已写入 `REPORT_SUMMARY_R90_R122.md` §4 第 8 条。
- 替换范围：`REPORT_SUMMARY_R90_R122.md` §3.1 / §3.5 均已改为「临时修（冻结非交易日）」，**不新旧并存**。
