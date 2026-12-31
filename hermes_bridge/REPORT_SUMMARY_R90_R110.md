# 阶段总结 R90–R110（2026-12-31）· 含 8 项补充

> 分支 `feature/r28-build-optimize` ｜ HEAD `eaf0c0e3` ｜ PR #1 **OPEN**
> 上游：ahead **213** / behind **65**（origin/main `84bce699`）
> 上一版总结：`REPORT_SUMMARY_R77_R89.md`（HEAD `213fa623`）
> 模型：**Flash = DeepSeek Flash 1214** ｜ **Pro = deepseek v4.0 pro**

---

## 1. 前因：R76f 基线 → R89（这一段的起点）

- 基线 R76f（HEAD `3b205c38`）：32 项判据 24 PASS / 8 PASS_WITH_GAPS / 0 FAIL；因子 762 定义 / 546 列；verify 211/0；pytest 1637/6。
- **R77**：把 8 条 `PASS_WITH_GAPS` 修了 5 条 → **29 PASS / 3 GAPS**：
  - ⑨ PIT（`f0aafffd`）、㉚ 单一基线（`0dfde434`）、㉖ 每日同步（`f7e2d458`）、㉙ 数据源台账（`0b3f9e5d`）、㉕ 闭环模拟 ST 排除（`3b749160`）
  - 剩 3 条：⑦ / ⑦b（默认口径不跑 backend 全量）、㉘（在线误报率，需观察窗口）
  - skipped 6 → 4；backend 全量 1 failed / 5952 passed / 14 skipped
- **R78–R89**：研究轮次全部 0 命中（结构性 4 条 / 双模式 / 价值 4 因子 / 组合 / 工厂 / 情绪 / 跨资产 ETF / 主线龙头 / 涨停板情绪）
- **10× 目标：本轮未重测** —— `REPORT_R86_TENX_REACHABILITY.md` 的上限证据仍为最近有效上界
  （需 CAGR 80.06% / Sharpe 9.71；实测 Sharpe max 1.390，差 7.0×；120 条候选命中 0）。
  **新增失败路径（PEAD / daily_basic / 低换手）不改变 R86 推导**：三条都止步于因子层或 harness 单因子层
  （IC 无稳定正号 / harness OOS Calmar −0.31~−0.29 < 基线 1.33），没有任何一条进入高 Calmar 候选区间；
  R86 的上限由「120 条候选的 Sharpe 分布 × MDD 约束」推出，新增失败只扩大候选池、结论不变。

## 2. 经过：R90–R110（含「曾报告」出处列）

| 轮次 | 做了什么 | 结果 | 曾报告出处 |
|---|---|---|---|
| **R90 Step0–3** | 只读盘点（数据源 / Tushare 能力 / 翻译层 / 缺口登记） | 7 份交付：`STEP0_DELTA_NOTES`、`DATA_SOURCE_INVENTORY`、`TUSHARE_CAPABILITY_MATRIX`、`TSP_TRANSLATION_CONTRACT`、`FIELD_MAPPING.csv`（1409 行）、`GAP_REGISTER`（36 条）、`STEP0_3_SUMMARY` | `STEP0_3_SUMMARY.md` |
| **R90 Step3.5** | 审计确认 + GAP-E1 复核 + D2 口径 + D1 草案 | `STEP3_5_AUDIT`、`ONLINE_FALSE_POSITIVE_CRITERIA`、`PREREG_D1_TRANSLATION_DRAFT`；verify 211/0、pytest 1664/4 | 同左三份 |
| **R91** | D1 选项 A 第 1 批：财务 3 因子三窗口 eval | `uf_fin_ocf_ratio` **过门槛**；`uf_fin_accrual` 三段同号但为负；`uf_fin_roa` 不过 | `REPORT_R91_D1_FIN_FACTORS.md` |
| **R92** | 第 2 批：4 因子 | 0/4 过门槛 | `REPORT_R92_D1_FIN_BATCH2.md` |
| **R93** | 2 因子写入面板（用户「接受」） | 面板 550→**552**、registry 766→**768**、eval 2298→**2304**、字段 1409→**1411** | `REPORT_R93_FIN_FACTORS_ADDED.md` |
| **R94** | 新因子 C00 harness 策略层验证 | **无 alpha**（OOS Calmar −0.31 / 0.09 vs 基线 1.33） | `REPORT_R94_FIN_FACTORS_HARNESS.md` |
| **R95–R96** | 基线 + **backend 全量** | 发现 **PYTHONPATH 陷阱**：带 PYTHONPATH 15 failed（numpy 2.5.5 vs 锁 2.4.6 → RUNTIME_MISMATCH）；干净 env **1 failed / 5952 passed / 14 skipped** | `ROUND_R95.md`、`ROUND_R96.md` |
| **R97** | 修 R93 引入的**行序回归** + 回补 raw 12 天 | 17/17 `keys==yearly True`；raw 12-30 close 与 kline_daily 逐位一致 | `ROUND_R97.md` |
| **R98** | **adj_factor date 列为 null 根因** | `_align_adj_factor_frame` 丢 `date`/`adj_factor` 列 → 回填 date 74→0；freshness 7/9→8/9 | `ROUND_R98.md` |
| **R99** | 两列全空因子（`uf_idio20`/`uf_gith_resmom_6m`）回填 | 全空→有值（192,456 / 183,660） | `ROUND_R99.md` |
| **R100** | backend 全量复测 | 1 failed / 5952 passed / 14 skipped | `ROUND_R100`（R96 段复测） |
| **R101** | **2026 面板被重建丢 6 列**（GAP-D18）→ 恢复 | 552 列恢复；契约 PASS；verify 211/0 | `ROUND_R101.md` |
| **R102** | 判据复测 + D18 触发者排查 | 29/3/0/0；触发者未定位（已排除管道阶段/API/backend 引用/scheduled_daily/日志） | `ROUND_R102`（本轮回复） |
| **R103** | 1-A 验证失败 → **转 B**；21 项验收包；PEAD 预注册 | `ACCEPTANCE_PACKAGE_R103.md`、`PREREG_R104_PEAD.md` | 同左 + 本轮回复 |
| **R104** | PEAD 三窗口 IC | **3/3 未过门槛**（符号翻转 / 三段负） | `REPORT_R104_PEAD.md` |
| **R105** | daily_basic 3 候选 | 0/3 过门槛；`turnover_rate_f` 三段强负（−0.081/−0.058/−0.137） | `REPORT_R105_DB_FIELDS.md` |
| **R106** | 低换手取反版 C00 harness | **无 alpha**（OOS Calmar −0.29） | `REPORT_R106_TURNOVER_INV.md` |
| **R107** | 重建后 backend 全量复测 | **1 failed / 5952 passed / 14 skipped**（无回归） | 本轮回复（`/tmp/r107_backend.log`） |
| **R108** | freshness 5/9 → 9/9 | raw 补 12-31、adj date null 28→0、行序恢复、check5 阈值绑定 registry | 本轮回复（`682d16a7`） |
| **R109** | post-pipeline 一键修复脚本 | `r109_post_pipeline_fix.sh`（幂等） | 本轮回复（`a970fa84`） |
| **R110** | `bin/verify` 重跑 | **211 PASS / 0 FAIL / 0 SKIPED** | 本轮回复 |

### 2.1 behind 65 处置（本轮做没做每日同步检测）

**本轮做了**：12-31 13:00 运行 `scripts/r48_daily_sync.py` → `fetch_ok=True`、`decision=not_merged`
（记录 `out/r48_sync_latest.json`；日志 `out/r48_sync_log.jsonl`）。

| 项 | 内容 |
|---|---|
| 65 个上游 commit | 日期 **2026-12-04 → 2026-12-31**；head `84bce699`；141 文件 **+12532 / −1098** |
| 影响模块（文件数） | backend 76 / frontend 44 / packages 12 / docs 7 / README 1 / 操作说明书 1 |
| 影响评估（脚本分类） | 前端 44、后端测试 33、后端其它 25、打包依赖 12、回测引擎 8、文档 7、API 契约 4、策略引擎 3、扩展层 1、调度/管道 1、模拟盘引擎 1 |
| 破坏性候选（3） | `34d4de05` fix(dividend): enriched 读路径按标准 18 列补 null；`25ccd3ad` enriched 标准 schema 15 → 18 列并入存储列；`backend/tests/test_parquet_schema_compat.py` |
| 契约测试 | **未做**（not_merged，不合入；契约测试只在合入时跑） |
| 变更适配演练 | **未做**（本轮未合入，无适配对象） |
| ahead/behind 变化 | 日志：12-30 **149/0**（up `da4588d3`）→ 12-31 09:37 **193/10**（`32d4624d`）→ 12-31 13:00 **198/65**（`84bce699`）→ 现 **213/65** |

**变化原因**：behind 0→65 = 上游 main 新推 65 个 commit（`da4588d3` → `32d4624d` → `84bce699`）；
ahead 149→213 = 本轮新增 64 个本地 commit（R95–R110 的提交 + 本轮 12-31 的 15 个）。

> 注：你提到的 **133/0** 在 `out/r48_sync_log.jsonl` 里没有记录（最近一条 behind=0 是 12-30 的 149/0）。
> 若 133/0 来自别处请指出；我按日志如实记为 149/0 → 193/10 → 198/65 → 213/65。

## 3. 现状数字（实测）

| 项 | 值 |
|---|---|
| HEAD | `eaf0c0e3`（工作区干净） |
| 32 项判据 | **29 PASS / 3 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL** |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED** |
| pytest（hermes_bridge） | **1664 passed / 4 skipped** |
| backend 全量（干净 env） | **1 failed / 5952 passed / 14 skipped** |
| 因子定义 / 面板列 / eval | **768 / 552 / 2304** |
| 字段字典 | 24 表 / **1411 字段** |
| 数据契约 / freshness | **PASS** / **9/9** |
| TSP | v0.5.4 `/health` ok |
| **PR** | **#1 OPEN**（head `eaf0c0e3`）；**CI = NA**（用户裁定）；**review = 无** |
| **ahead / behind** | **213 / 65**（变化原因见 §2.1） |
| **模型名** | Flash = **DeepSeek Flash 1214**；Pro = **deepseek v4.0 pro** |
| **委派覆盖率** | **0%**（本轮无委派；理由：数据修复/登记/文档依赖本地 harness 上下文，无可独立拆分子任务） |
| **Pro 复核覆盖率** | **0%**（无委派 → 无复核；主代理自检） |

### 3.5 自动策略工厂三循环（本轮状态）

| 循环 | 本轮 | 说明 |
|---|---|---|
| 日循环 | **未执行** | 原因：用户 2026-12-30 裁定「不需要这种循环」→ cron 不接；下轮计划：保持手动 `r82_factory.py daily` |
| 周循环 | **未触发** | 同上（观察池无新增） |
| 月循环 | **未触发** | 同上 |
| 搜索预算 | 本季已用 **0**（本轮）/ 上限 **2500**；历史：`out/r82_search_log.jsonl` 300 条、`out/r82_daily_failures.jsonl` 99 条（最后日期 2026-12-11） | — |
| wiki | 总 **186** 源 md（`wiki/_wiki_meta.json`，**不是 171**）；13 主题页；本轮新增 md **35** 个（`50490b8f..HEAD` 的 `hermes_bridge/*.md`）；**五类（教训/失败/有效/数据源特性/决策）未按类分列** → 见 §3.6 | — |

### 3.6 wiki 主题页源 md 数（替代「五类」口径）

| 主题页 | 源 md | | 主题页 | 源 md |
|---|---:|---|---|---:|
| experiments | 124 | | architecture | 4 |
| invariants-and-caliber | 21 | | factor-recon | 4 |
| audits | 16 | | stop-and-plan | 4 |
| data-field-dictionary | 5 | | cleanup-and-version | 3 |
| strategy | 5 | | delegation | 2 |
| factor-dictionary | 1 | | pitfalls | 1 |

> goal 的五类（教训/失败案例/有效因子与数据源/数据源特性/决策记录）**尚未实现为分类**；
> 若需要，可加 `category:` front-matter 并重算。

## 4. 关键结论 / 教训

1. **因子层 IC 正 ≠ 策略层有效**：R94 财务因子、R106 低换手在 harness 都无 alpha。
2. **环境陷阱**：backend 测试必须 `env -u PYTHONPATH -u PYTHONHOME`（否则 numpy 版本错 → 15 failed 假失败）。
3. **每日复发 4 件事**（已有一键脚本 `r109_post_pipeline_fix.sh`）：
   - `kline_daily_raw` 停更（GAP-D14）
   - `adj_factor` 新行 `date` null（GAP-D17，上游 `_align_adj_factor_frame` 丢列）
   - 2026 重建清 6 列（GAP-D18）
   - `unique()` 不保序（行序）
4. **1-A 登记验证失败**：6 列登记进 `data/user_data/custom_factors/` 后重建仍 546 列——TSP 因子引擎没有 `pe_ttm`/`ps_ttm`/`dv_ratio`/`net_operating_cash_flow`/`revenue`/`net_income`/`total_assets`，`materialize_scoring_columns` 静默跳过。

### 4.1 21 项验收包逐项（有/无/不适用 + 产物路径）

| # | 项 | 有/无/不适用 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | 有 | `scripts/r32_acceptance_check.py`；`out/r83_acceptance.json`（29/3/0/0） |
| 2 | 指标表 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §2；`out/r46_bound_results.json` |
| 3 | ≥10 候选策略表 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §3（工厂观察池 20 条） |
| 4 | MDD 对照及拒绝记录 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §4 |
| 5 | 非 OK 分布 | 有 | backend 1/5952/14（§4.2）；pytest 1664/4 |
| 6 | 非有限 IC | 有 | `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN） |
| 7 | 权威字典口径 | 有 | `registry/factor_definitions.json`（768）/ `registry/field_definitions.json`（24 表 1411 字段） |
| 8 | Bug→测试映射 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §8 |
| 9 | 数据正确性 | 有 | `scripts/verify_panel_freshness.py` **9/9**；`data_structure_contract --check` **PASS** |
| 10 | 数字自更正 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §10 |
| 11 | 未达标/帕累托/扩展 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §11；`REPORT_R86_TENX_REACHABILITY.md` |
| 12 | 未验证及 gap | 有 | `ACCEPTANCE_PACKAGE_R84.md` §12；`GAP_REGISTER.md` |
| 13 | TSP 前端及 8 视图 | 有 | `out/r76_panel_evidence.json`（all_ok True） |
| 14 | 每日同步双路径 | 有 | `out/r48_sync_latest.json`（§2.1） |
| 15 | 闭环模拟及时间锁 | 有 | `out/r47_paper_loop_v2.json` |
| 16 | 实时监控 | 有（在线误报率未测） | cron `4b156a58f18f`；㉘ 见 §4.4 |
| 17 | Hermes 数据源 | 有 | `out/r77f_fuyao_real_fetch.json`（12/12 逐位一致） |
| 18 | 搜索及多重比较 | 有 | `out/r52_search_log.json`（统一基线 vs_base 120/120，BH 0 拒绝） |
| 19 | Flash/Pro 委派记录 | **无**（未委派，理由见 §3） | — |
| 20 | 用户裁定及替代门禁 | 有 | CI NA（用户裁定）；只推 fork；PR #1 OPEN |
| 21 | PASS_WITH_GAPS 处理进度 | 有 | 见 §4.4 |

### 4.2 backend 1 failed 逐条登记

| 项 | 内容 |
|---|---|
| 测试名 | `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root` |
| 原因 | 本地 tmp 权限（CI 通过） |
| 是否本轮引入 | **否**（既有；R70 基线同一条） |
| 修复计划 | 无（既有环境问题，非本轮引入） |
| 是否阻塞停止条件 | **不阻塞** |
| 连续未修 | **连续 10+ 轮未修**（R77 起一直如实登记） |
| 本轮实测 | 干净 env **1 failed / 5952 passed / 14 skipped**（R107，14:38） |

### 4.3 skipped 6 → 4（新旧分离）

**已修 2 条**：

| 测试 | 修法 | commit | 验证 |
|---|---|---|---|
| `tests/test_properties_core.py:20` | 装 hypothesis → 暴露真 bug `test_09_no_writes_into_hermes_home`（SCRATCH 写 ~/.hermes 已改） | R77 轮（见 `REPORT_R77_BASELINE_GAP_AUDIT.md` §4） | 11 条属性测试实跑 |
| `tests/test_r42_sw.py:79` | 重建 `data/research/r42_sw_l1/_manifest.json`（rows 5896 / 31 行业） | 同上 | 11 passed |

**遗留 4 条**（上轮遗留，本轮未新增）：

| 测试 | 原因 |
|---|---|
| `tests/test_integration_mcp.py:227` | 实盘信号随日期漂移（2026-12-16 的信号已过期） |
| `tests/test_integration_mcp.py:253` | 同上（去重验证） |
| `tests/test_r13_invariants.py:172` | 缺 ext 分区（`hb_r7_score_i19fix` 已 R27 归档） |
| `tests/test_r54_core_regression.py:95` | 本轮基线未声明已知偶发集 |

### 4.4 PASS_WITH_GAPS 处理进度（3 条）

| 判据 | 本轮动作 | 状态 |
|---|---|---|
| ⑦ 核心功能未破坏 | 默认口径不跑 backend 全量（`HB_BACKEND_TESTS=1` 时判 PASS） | 未修；本轮无变化 |
| ⑦b TSP 核心回归 | 同上；本轮实测 1 failed / 5952 passed / 14 skipped，新增回归 0 | 未修；本轮无变化 |
| ㉘ R50 监控门控在线误报率 | 口径已写死（`ONLINE_FALSE_POSITIVE_CRITERIA.md`）；warn/crit 仅 3 条 < 30 | **未修；已跨 10+ 轮未处理** |

（8→3 的 5 条已修记录：⑨ `f0aafffd` ㉚ `0dfde434` ㉖ `f7e2d458` ㉙ `0b3f9e5d` ㉕ `3b749160`）

## 5. 需要你决定的事

| # | 事项 | 选项 |
|---|---|---|
| **A** | **10× 目标下一步**（**本轮未重测**，R86 上限证据仍为最近有效上界） | ① 你指定新方向（现有数据源内预注册）｜② 放开「可改 TSP 后端」｜③ 记录「当前已试路径未达标」（不写不可达） |
| **B** | **GAP-D17 / D18 根治**：是否允许改 TSP 后端 | ① 允许改后端 ｜② 保持 2-B：管道后手动跑 `r109_post_pipeline_fix.sh` ｜③ 记为已知局限 |
| **C** | **㉘ 在线误报率**（warn/crit 仅 3 条，门槛 30） | ① 等自然样本（已跨 10+ 轮未处理）｜② 标为已知局限｜③ 手动跑门控脚本攒事件 |
| **D** | **6 列登记残留**（`data/user_data/custom_factors/` 6 个 json 已证明无用） | ① 删｜② 留着 |
| **E** | **PR #1**（OPEN，head `eaf0c0e3`） | ① 保持 OPEN｜② 合并｜③ 关闭 |
| **F** | **wiki 是否按 goal 五类分列** | ① 加 `category:` 并重算 ｜② 保持 12 主题页 |

## 6. 未闭合缺口（`GAP_REGISTER.md`）

- **P0**：无
- **P1**：㉘ 在线误报率（等样本）；GAP-D17 / D18（上游，2-B 裁定）
- **P2**：GAP-D14（已修）、GAP-E7（已修，阈值绑定 registry）、其余 30+ 条为覆盖/无权限类

## 7. 复现命令

```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify            # 211 PASS / 0 FAIL
../backend/.venv/bin/python -m pytest tests -q               # 1664 passed / 4 skipped
../backend/.venv/bin/python scripts/r32_acceptance_check.py  # 29/3/0/0
bash scripts/r109_post_pipeline_fix.sh                       # 管道后一键修复
cd ../backend && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python -m pytest tests -q   # backend 全量
```
