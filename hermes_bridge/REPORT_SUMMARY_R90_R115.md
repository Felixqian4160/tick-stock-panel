# 阶段总结 R90–R115（2026-12-31 ~ 2027-01-01）

> 分支 `feature/r28-build-optimize` ｜ HEAD `fe94fa2b` ｜ PR #1 **OPEN**
> 上游：ahead **218** / behind **65**（origin/main `84bce699`）
> 上一版：`REPORT_SUMMARY_R90_R110.md`（HEAD `e5d20386`）
> 模型：**Flash = DeepSeek Flash 1214** ｜ **Pro = deepseek v4.0 pro**

---

## 1. 前因：R76f 基线 → R89

- 基线 R76f（`3b205c38`）：32 项判据 **24 PASS / 8 PASS_WITH_GAPS**；因子 762 定义 / 546 列。
- **R77**：8 条 PASS_WITH_GAPS 修了 5 条 → **29 PASS / 3 GAPS**
  - ⑨ PIT `f0aafffd`｜㉚ 单一基线 `0dfde434`｜㉖ 每日同步 `f7e2d458`｜㉙ 数据源台账 `0b3f9e5d`｜㉕ 闭环模拟 ST 排除 `3b749160`
  - 剩 ⑦ / ⑦b（默认口径不跑 backend 全量）、㉘（在线误报率）
  - skipped 6 → 4；backend 1 failed / 5952 passed / 14 skipped
- **R78–R89**：研究轮次全 0 命中（结构性 / 双模式 / 价值 4 因子 / 组合 / 工厂 / 情绪 / 跨资产 ETF / 主线龙头 / 涨停板情绪）
- **10×**：未达。`REPORT_R86_TENX_REACHABILITY.md` 给出上限：需 CAGR 80.06% / Sharpe 9.71；实测 Sharpe max 1.390（差 7.0×）；120 条候选命中 0。

## 2. 经过：R90–R115

| 轮次 | 做了什么 | 结果 | 出处 |
|---|---|---|---|
| R90 Step0–3 | 只读盘点 | 7 份交付（`STEP0_DELTA_NOTES` / `DATA_SOURCE_INVENTORY` / `TUSHARE_CAPABILITY_MATRIX` / `TSP_TRANSLATION_CONTRACT` / `FIELD_MAPPING.csv` 1409 行 / `GAP_REGISTER` 36 条 / `STEP0_3_SUMMARY`） | 同左 |
| R90 Step3.5 | 审计 + GAP-E1 复核 + D2 口径 + D1 草案 | verify 211/0、pytest 1664/4 | `STEP3_5_AUDIT.md` 等 |
| R91 | 财务 3 因子 eval | 1/3 过门槛（`uf_fin_ocf_ratio`） | `REPORT_R91_D1_FIN_FACTORS.md` |
| R92 | 财务 4 因子 eval | 0/4 | `REPORT_R92_D1_FIN_BATCH2.md` |
| R93 | 2 因子写面板 | 550→**552** 列、766→**768** 定义、eval 2298→**2304**、字段 1409→**1411** | `REPORT_R93_FIN_FACTORS_ADDED.md` |
| R94 | harness 策略层 | 无 alpha（OOS Calmar −0.31 / 0.09） | `REPORT_R94_FIN_FACTORS_HARNESS.md` |
| R95–R96 | backend 全量 | 1 failed / 5952 passed / 14 skipped（干净 env）；发现 PYTHONPATH 陷阱（带 PYTHONPATH 会 15 failed） | `ROUND_R95.md` / `ROUND_R96.md` |
| R97 | 行序回归 + raw 回补 | 17/17 `keys==yearly True` | `ROUND_R97.md` |
| R98 | adj date null 根因 | 74→0 | `ROUND_R98.md` |
| R99 | 2 列全空因子回填 | `uf_idio20` / `uf_gith_resmom_6m` 有值 | `ROUND_R99.md` |
| R101 | 2026 重建丢 6 列 | 恢复 552 列 | `ROUND_R101.md` |
| R102 | 判据复测 + D18 排查 | 29/3/0/0 | 本轮回复 |
| R103 | 1-A 验证失败 → B；21 项验收包；PEAD 预注册 | `ACCEPTANCE_PACKAGE_R103.md` | 同左 |
| R104 | PEAD | 3/3 未过门槛 | `REPORT_R104_PEAD.md` |
| R105 | daily_basic 3 候选 | 0/3；`turnover_rate_f` 三段强负 | `REPORT_R105_DB_FIELDS.md` |
| R106 | 低换手取反 harness | 无 alpha（OOS Calmar −0.29） | `REPORT_R106_TURNOVER_INV.md` |
| R107 | backend 全量复测 | 1 failed / 5952 passed / 14 skipped | 本轮回复 |
| R108 | freshness 5/9 → 9/9 | check5 阈值绑定 registry | 本轮回复 |
| R109 | post-pipeline 一键修复 | `r109_post_pipeline_fix.sh` | 本轮回复 |
| R110 | verify 重跑 | 211 PASS / 0 FAIL | 本轮回复 |
| **R111** | **㉖ 按新口径临时 PASS_WITH_GAPS**（behind≠0 未合入未演练） | **判据 29/3 → 28/4** | 本轮回复 |
| **R112** | 复合分标准化：rank vs 缩尾 z-score | z3 Calmar **1.21** / z1_99 **1.27** vs 基线 1.33；MDD 略好（−5.86/−5.71 vs −6.02）→ 未过门槛 | `REPORT_R112_NORM.md` |
| R113 | 基线复测 | 28/4/0/0；verify 211/0 | 本轮回复 |
| **R114** | **wiki 五类**（主题页→五类映射 + `_index.md` 五类计数表） | 教训 1 / 失败案例 130 / 有效因子与数据源 5 / 数据源特性 9 / 决策记录 47 | 本轮回复 |
| **R115** | backend 全量 | **2 failed / 5951 passed / 14 skipped**（新增 1 条日期敏感偶发） | 本轮回复 |

### 2.1 ahead/behind 变化（本轮已做每日同步检测）

- 检测：12-31 13:00 `r48_daily_sync.py` → fetch_ok、`decision=not_merged`。
- 日志序列：12-30 **149/0** → 12-31 09:37 **193/10** → 12-31 13:00 **198/65** → 现 **218/65**。
- 变化原因：behind 0→65 = 上游 main 新推 65 个 commit（`da4588d3`→`32d4624d`→`84bce699`）；ahead 149→218 = 本轮新增 69 个本地 commit。
- 65 个上游 commit：日期 2026-12-04 → 2026-12-31；141 文件 +12532/−1098；模块 backend 76 / frontend 44 / packages 12 / docs 7；破坏性候选 3 条；**契约测试未做、适配演练未做**（not_merged）。
- **㉖ 口径（按你 12-31 的规则）**：㉖ 判「双路径都演练」→ behind≠0 且未合入未演练 → **临时 PASS_WITH_GAPS**（R111 落地；behind 归零即回 PASS）。

## 3. 现状数字（实测）

| 项 | 值 |
|---|---|
| HEAD / 工作区 | `fe94fa2b` / 干净 |
| TSP | v0.5.4 `/health` ok |
| 32 项判据 | **28 PASS / 4 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL** |
| `bin/verify` | 211 PASS / 0 FAIL / 0 SKIPED（R113） |
| pytest | 1664 passed / 4 skipped |
| backend 全量（干净 env） | **2 failed / 5951 passed / 14 skipped**（R115） |
| 因子 / 面板 / eval | 768 / 552 / 2304 |
| 字段字典 | 24 表 / 1411 字段 |
| 数据 | 契约 PASS；freshness 9/9 |
| ahead / behind | 218 / 65 |
| PR | **#1 OPEN**（`fe94fa2b`）；CI **NA**（用户裁定）；review 无 |
| 模型名 | Flash = **DeepSeek Flash 1214**；Pro = **deepseek v4.0 pro** |
| 委派 / Pro 复核 | **0% / 0%**（本轮无委派；理由：依赖本地 harness 上下文，无可独立拆分子任务） |
| wiki | 188 源 md；**五类已实现**（R114） |

### 3.1 backend 2 failed 逐条

| # | 测试 | 原因 | 本轮引入 | 阻塞 | 连续未修 |
|---|---|---|---|---|---|
| 1 | `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root` | 本地 tmp 权限（既有） | 否 | 不阻塞 | 10+ 轮 |
| 2 | `tests/test_integrity_symbol_repair.py::test_targeted_repair_passes_defect_symbols_and_selfheals` | 日期敏感：系统日期跨到 2027-01-01 → `_recent_trading_day_before` 落到 2026-12-31、离线 tmp 缺该分区 → PipelineStageError | **否**（单跑/整文件均通过） | 不阻塞 | 0（首次） |

### 3.2 skipped 6 → 4

- 已修 2：`test_properties_core.py:20`（装 hypothesis 暴露真 bug）、`test_r42_sw.py:79`（重建 manifest）
- 遗留 4：`test_integration_mcp.py:227` / `:253`（日期漂移）、`test_r13_invariants.py:172`（缺 ext 分区）、`test_r54_core_regression.py:95`（未声明偶发集）

### 3.3 工厂三循环 / 搜索预算 / wiki 五类

| 项 | 本轮 |
|---|---|
| 日循环 | **未执行**（用户 2026-12-30 裁定不接 cron）；下轮计划：保持手动 `r82_factory.py daily` |
| 周循环 / 月循环 | 未触发（同上） |
| 搜索预算 | 本季已用 **0** / 上限 **2500**（历史 `r82_search_log.jsonl` 300 条、`failures` 99 条） |
| wiki 五类 | 教训 1 ｜失败案例 130 ｜有效因子与数据源 5 ｜数据源特性 9 ｜决策记录 47（188 源 md；主题页归属，跨页会重复计） |

### 3.4 21 项验收包

见 `ACCEPTANCE_PACKAGE_R103.md`（19 项「有」、1 项「无」= 委派、1 项「有」但注明在线误报率未测）。
本轮无新候选策略 → **沿用 R84 的候选表**；搜索/多重比较同样沿用 R77d/R52。

## 4. 关键结论

1. **因子层 IC 正 ≠ 策略层有效**（R94、R106）。
2. **标准化方法**（R112）：缩尾 z-score 不提高 Calmar（1.21/1.27 vs 1.33），但 MDD 略好。
3. **backend 测试必须干净 env**（`env -u PYTHONPATH -u PYTHONHOME`）。
4. **每日复发 4 件事**已有幂等一键脚本 `r109_post_pipeline_fix.sh`。
5. 1-A（把 6 列登记进 `data/user_data/custom_factors/`）验证失败：TSP 引擎无 `pe_ttm` 等输入列，`materialize_scoring_columns` 静默跳过 → 转 B。

## 5. 需要你决定

| # | 事项 | 选项 |
|---|---|---|
| **A** | **10× 下一步**（本轮未重测；R86 上限仍为最近有效上界） | ① 你指定新方向（现有数据源内）｜② 放开「可改 TSP 后端」｜③ 记录「当前已试路径未达标」（不写不可达） |
| **B** | **GAP-D17 / D18 根治**（是否允许改 TSP 后端） | ① 允许改 ｜② 保持 2-B（管道后手动跑 `r109_post_pipeline_fix.sh`）｜③ 记为已知局限 |
| **C** | **㉘ 在线误报率**（warn/crit 仅 3 条 < 30） | ① 等自然样本（已跨 10+ 轮）｜② 标已知局限｜③ 手动跑门控脚本攒事件 |
| **D** | **6 列登记残留**（`data/user_data/custom_factors/` 6 个 json 已证明无用） | ① 删｜② 留着 |
| **E** | **PR #1**（OPEN，`fe94fa2b`） | ① 保持 OPEN｜② 合并｜③ 关闭 |
| **F** | **wiki 五类**是否要精细化（当前一页归一类） | ① 加 `category:` front-matter 重算｜② 保持现状 |
| **G** | **behind=65 怎么处理**（上游 65 个 commit 未合入） | ① 继续不合并（维持 ㉖ 临时 GAPS）｜② 安排一次合入演练｜③ 等上游稳定 |

## 6. 未闭合缺口

- **P0**：无
- **P1**：㉘（等样本）；㉖（临时，behind=65）；GAP-D17 / D18（上游）
- **P2**：GAP-D14 / E7（已修）

## 7. 复现命令

```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify            # 211 PASS / 0 FAIL
../backend/.venv/bin/python -m pytest tests -q               # 1664 passed / 4 skipped
../backend/.venv/bin/python scripts/r32_acceptance_check.py  # 28/4/0/0
bash scripts/r109_post_pipeline_fix.sh                       # 管道后一键修复
cd ../backend && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python -m pytest tests -q   # backend 全量 2/5951/14
```
