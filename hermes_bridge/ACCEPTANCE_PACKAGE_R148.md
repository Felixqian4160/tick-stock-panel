# ACCEPTANCE_PACKAGE_R148 — 21+1 项验收包（逐项：有/无/不适用 + 产物路径）

> 轮次：R148（2027-01-02）｜ HEAD `47483a25` ｜ 分支 `feature/r28-build-optimize` ｜ PR #1 OPEN（head = 分支 tip）
> 模型：Flash = DeepSeek Flash 1214 ｜ Pro = deepseek v4.0 pro

## 1. 验收判据脚本

`scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（**28 PASS / 4 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL**）。

## 2. 基线 / 候选指标表

C00 基线：CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330；10× 目标 Calmar 13.297。
详见 `ACCEPTANCE_PACKAGE_R84.md` §2、`out/r46_bound_results.json`。

## 3. 策略候选表

≥10 候选（工厂观察池 20 条）见 `ACCEPTANCE_PACKAGE_R84.md` §3；**本轮无新候选产物，沿用 R84**。

## 4. 回撤硬约束对照表

见 `ACCEPTANCE_PACKAGE_R84.md` §4；失败路径总表见 `FAILED_PATHS.md`（含 R142 行）。

## 5. 非 ok 分布表

backend 全量 **1 failed / 5952 passed / 14 skipped**（R136 实测，干净 env）；pytest **1667 passed / 4 skipped**；
`bin/verify` **212 PASS / 0 FAIL / 0 SKIPED**。

## 6. 非有限 IC 因子清单

见 `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN）。

## 7. 权威口径声明

`registry/factor_definitions.json`（768 条）/ `registry/field_definitions.json`（24 表 1411 字段）/ `DATA_FIELD_DICTIONARY.md`。

## 8. bug → 测试映射表

见 `ACCEPTANCE_PACKAGE_R84.md` §8；本轮新增：`scripts/r140_cross_check.py` 接入 `bin/verify`（第 212 项）；
日期敏感测试（`tests/test_integrity_symbol_repair.py` 冻结 `TODAY` + 元旦断言）。

## 9. 数据正确性指标

`scripts/verify_panel_freshness.py` **9/9**；`data_structure_contract --check` **PASS**；
本轮复发：GAP-D18（2026 `factor_values` 546 列）→ `scripts/r109_post_pipeline_fix.sh` → 552 列恢复。

## 10. 数字自更正留痕

| 项 | 曾报告 | 实际 | 错因 |
|---|---|---|---|
| 日期敏感测试 | R115 记「偶发」 | 日期错位（`TODAY` 双重用途） | 误判为随机偶发 |
| wiki 失败案例占比 | R134 前写 `143 / 205 = 70%` | 以 `REPORT_SUMMARY_R90_R138.md` §3.3 的最新对账为准（三数：磁盘 md / unique / 五类合计） | 旧快照未同步 |

## 11. 未达标项表

10× 未达（命中 0；最高 OOS Calmar 1.42 V2a 不显著）；**本轮未重测**，R86 上限仍为最近有效上界。

R142–R148 新增路径级失败（均未改变 R86 上限推导）：
- **R144** 带符号 IC 权重（`|IC|` → signed IC）：OOS 1.44% / 0.32（劣于基线 1.33）
- **R145** 执行口径 T+1 开盘成交：OOS 8.15% / 1.46 → **被 R145b 安慰剂否证**（shift0/shift2 同样改善 1.37/1.55）→ 不采纳
- **R142** 打分覆盖放宽（全部因子非空 → ≥50%）：覆盖 43→44，OOS 7.83% / 1.31
- **R147** backend 日期敏感测试复发（真实日期跨到 2027-01-02）→ 已修（钉住 `daily_pipeline.cn_today()`）

## 12. 覆盖局限声明

**当前所有合法路径已尝试，全部路径级失败；所有数据边界不可放宽；当前边界下 10× 可达上限 = R86 推导
（Sharpe 需 9.71，实测 max 1.390，差 7.0×）；新突破须至少满足之一：采购新数据 / 改 TSP 后端 / 放宽纯多头约束。**
**继续在当前边界内做路径级探索，同时如实记录上限。**

- **K① 已定：不能放开**（分钟级 / 行业 PIT 列 / 跨市场 / 另类数据四条边界全部不可选）
- **N① 已定（R141 自主裁定）**：停公式组合路径，记入 `FAILED_PATHS.md` §2.5
- ㉘ 已知局限：观察窗口不足（warn/crit 3 条 < 30）；㉖ 临时（behind 66）；GAP-D17/D18（上游）；GAP-D20（allow_paths 债务）
- **不得宣称全绿**

## 下一步扩展路径

- 当前边界内继续路径级探索（每条先预注册、单变量、多重比较校正、锁定 holdout）
- 需用户再裁定才可放宽的三条边界：采购新数据 / 改 TSP 后端 / 放宽纯多头约束
- 详见 `FAILED_PATHS.md` §2.5、§2.6 与 `GAP_REGISTER.md` GAP-D19

## 21+1 项对照（逐项）

| # | 项 | 有/无 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | 有 | `scripts/r32_acceptance_check.py` → `out/r83_acceptance.json`（28/4/0/0） |
| 2 | 指标表 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §2 |
| 3 | ≥10 候选策略表 | 有（**本轮无新产物，沿用 R84**） | `ACCEPTANCE_PACKAGE_R84.md` §3 |
| 4 | MDD 对照及拒绝记录 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §4；`FAILED_PATHS.md` |
| 5 | 非 OK 分布 | 有 | backend 1 failed / 5952 passed / 14 skipped；pytest 1667/4 |
| 6 | 非有限 IC | 有 | `ACCEPTANCE_PACKAGE_R84.md` §6 |
| 7 | 权威字典口径 | 有 | `registry/factor_definitions.json` / `field_definitions.json` |
| 8 | Bug→测试映射 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §8；`bin/verify` 第 212 项 |
| 9 | 数据正确性 | 有 | `verify_panel_freshness.py` 9/9；contract PASS |
| 10 | 数字自更正 | 有 | 见 §10 |
| 11 | 未达标/帕累托/扩展 | 有 | `FAILED_PATHS.md`；`REPORT_R86_TENX_REACHABILITY.md` §4 |
| 12 | 未验证及 gap | 有 | `GAP_REGISTER.md`（GAP-D19/D20）；见 §12 |
| 13 | TSP 前端及 8 视图 | 有 | `out/r76_panel_evidence.json`（all_ok True） |
| 14 | 每日同步双路径 | 有 | behind 66 → ㉖ 临时 GAPS；合入演练见 `REPORT_SUMMARY_R90_R138.md` §5.1 |
| 15 | 闭环模拟及时间锁 | 有 | `out/r47_paper_loop_v2.json` |
| 16 | 实时监控 | 有（㉘ 观察窗口不足） | cron `4b156a58f18f` |
| 17 | Hermes 数据源 | 有 | `out/r77f_fuyao_real_fetch.json`（12/12） |
| 18 | 搜索及多重比较 | 有（本轮无新搜索） | `out/r52_search_log.json`；预算 600/2500 |
| 19 | Flash/Pro 委派记录 | 无（0%；入口 `scripts/r123_delegate_pack.py` 已就绪） | `out/delegate_pack/` |
| 20 | 用户裁定及替代门禁 | 有 | CI NA（用户裁定）；PR #1 OPEN（head = 分支 tip） |
| 21 | PASS_WITH_GAPS 处理进度 | 有 | ⑦ ⑦b（默认不跑 backend 全量）｜㉘ 已知局限｜㉖ 临时（behind 66） |
| **22** | **公式组合探索** | 有 | 生成 600 / 过 IC 63 / 过 v2 2 / 过 harness **0** / 接受 0 / 累计假阳性期望 30；预注册 `PREREG_FORMULA_EXPLORATION.md` + `_v2.md`；**N① 已停路径**；查重 AST 去重 + IC 相关去重 |
