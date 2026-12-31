# 阶段总结 R90–R110（2026-12-31）

> 分支 `feature/r28-build-optimize` ｜ HEAD `a970fa84` ｜ PR #1 **OPEN**
> 上游：ahead **213** / behind **65**（origin/main `84bce699`）
> 上一版总结：`REPORT_SUMMARY_R77_R89.md`（HEAD `213fa623`）

---

## 1. 前因：R76f 基线 → R89（这一段的起点）

- 基线 R76f（HEAD `3b205c38`）：32 项判据 24 PASS / 8 PASS_WITH_GAPS / 0 FAIL；因子 762 定义 / 546 列；verify 211/0；pytest 1637/6。
- **R77**：把 8 条 `PASS_WITH_GAPS` 修了 5 条 → **29 PASS / 3 GAPS**：
  - ⑨ PIT（`f0aafffd`）、㉚ 单一基线（`0dfde434`）、㉖ 每日同步（`f7e2d458`）、㉙ 数据源台账（`0b3f9e5d`）、㉕ 闭环模拟 ST 排除（`3b749160`）
  - 剩 3 条：⑦ / ⑦b（默认口径不跑 backend 全量）、㉘（在线误报率，需观察窗口）
  - skipped 6 → 4；backend 全量 1 failed / 5952 passed / 14 skipped
- **R78–R89**：研究轮次全部 0 命中（结构性 4 条 / 双模式 / 价值 4 因子 / 组合 / 工厂 / 情绪 / 跨资产 ETF / 主线龙头 / 涨停板情绪）
- **10× 目标**：未达。R86 给出上限证据（需 CAGR 80.06% / Sharpe 9.71；实测 Sharpe max 1.390，差 7.0×；120 条候选命中 0）

## 2. 经过：R90–R110（本轮阶段）

| 轮次 | 做了什么 | 结果 |
|---|---|---|
| **R90 Step0–3** | 只读盘点（数据源 / Tushare 能力 / 翻译层 / 缺口登记） | 7 份交付：`STEP0_DELTA_NOTES`、`DATA_SOURCE_INVENTORY`、`TUSHARE_CAPABILITY_MATRIX`、`TSP_TRANSLATION_CONTRACT`、`FIELD_MAPPING.csv`（1409 行）、`GAP_REGISTER`（36 条）、`STEP0_3_SUMMARY` |
| **R90 Step3.5** | 审计确认 + GAP-E1 复核 + D2 口径 + D1 草案 | `STEP3_5_AUDIT`、`ONLINE_FALSE_POSITIVE_CRITERIA`、`PREREG_D1_TRANSLATION_DRAFT`；verify 211/0、pytest 1664/4 |
| **R91** | D1 选项 A 第 1 批：财务 3 因子三窗口 eval | `uf_fin_ocf_ratio` **过门槛**；`uf_fin_accrual` 三段同号但为负；`uf_fin_roa` 不过 |
| **R92** | 第 2 批：4 因子 | 0/4 过门槛 |
| **R93** | 2 因子写入面板（用户「接受」） | 面板 550→**552**、registry 766→**768**、eval 2298→**2304**、字段 1409→**1411** |
| **R94** | 新因子 C00 harness 策略层验证 | **无 alpha**（OOS Calmar −0.31 / 0.09 vs 基线 1.33） |
| **R95–R96** | 基线 + **backend 全量** | 发现 **PYTHONPATH 陷阱**：带 PYTHONPATH 15 failed（numpy 2.5.5 vs 锁 2.4.6 → RUNTIME_MISMATCH）；干净 env **1 failed / 5952 passed / 14 skipped** |
| **R97** | 修 R93 引入的**行序回归** + 回补 raw 12 天 | 17/17 `keys==yearly True`；raw 12-30 close 与 kline_daily 逐位一致 |
| **R98** | **adj_factor date 列为 null 根因** | `_align_adj_factor_frame` 丢 `date`/`adj_factor` 列 → 回填 date 74→0；freshness 7/9→8/9 |
| **R99** | 两列全空因子（`uf_idio20`/`uf_gith_resmom_6m`）回填 | 全空→有值（192,456 / 183,660） |
| **R100** | backend 全量复测 | 1 failed / 5952 passed / 14 skipped |
| **R101** | **2026 面板被重建丢 6 列**（GAP-D18）→ 恢复 | 552 列恢复；契约 PASS；verify 211/0 |
| **R102** | 判据复测 + D18 触发者排查 | 29/3/0/0；触发者未定位（已排除管道阶段/API/backend 引用/scheduled_daily/日志） |
| **R103** | 1-A 验证失败 → **转 B**；21 项验收包；PEAD 预注册 | 见 §3；`ACCEPTANCE_PACKAGE_R103.md`、`PREREG_R104_PEAD.md` |
| **R104** | PEAD 三窗口 IC | **3/3 未过门槛**（符号翻转 / 三段负） |
| **R105** | daily_basic 3 候选 | 0/3 过门槛；`turnover_rate_f` 三段强负（−0.081/−0.058/−0.137） |
| **R106** | 低换手取反版 C00 harness | **无 alpha**（OOS Calmar −0.29） |
| **R107** | 重建后 backend 全量复测 | **1 failed / 5952 passed / 14 skipped**（无回归） |
| **R108** | freshness 5/9 → 9/9 | raw 补 12-31、adj date null 28→0、行序恢复、check5 阈值绑定 registry |
| **R109** | post-pipeline 一键修复脚本 | `r109_post_pipeline_fix.sh`（幂等） |
| **R110** | `bin/verify` 重跑 | **211 PASS / 0 FAIL / 0 SKIPED** |

## 3. 现状数字（实测）

| 项 | 值 |
|---|---|
| HEAD | `a970fa84`（工作区干净） |
| 32 项判据 | **29 PASS / 3 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL** |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED** |
| pytest（hermes_bridge） | **1664 passed / 4 skipped** |
| backend 全量（干净 env） | **1 failed / 5952 passed / 14 skipped** |
| 因子定义 / 面板列 / eval | **768 / 552 / 2304** |
| 字段字典 | 24 表 / **1411 字段** |
| 数据契约 | **PASS**；freshness **9/9** |
| TSP | v0.5.4 `/health` ok |
| PR / CI / review | **OPEN** / CI **NA**（用户裁定）/ review 无 |
| ahead / behind | **213 / 65** |

## 4. 关键结论 / 教训

1. **因子层 IC 正 ≠ 策略层有效**：R94 财务因子、R106 低换手在 harness 都无 alpha。
2. **环境陷阱**：backend 测试必须 `env -u PYTHONPATH -u PYTHONHOME`（否则 numpy 版本错 → 15 failed 假失败）。
3. **每日复发 4 件事**（已有一键脚本 `r109_post_pipeline_fix.sh`）：
   - `kline_daily_raw` 停更（GAP-D14）
   - `adj_factor` 新行 `date` null（GAP-D17，上游 `_align_adj_factor_frame` 丢列）
   - 2026 重建清 6 列（GAP-D18）
   - `unique()` 不保序（行序）
4. **1-A 登记验证失败**：6 列登记进 `data/user_data/custom_factors/` 后重建仍 546 列——TSP 因子引擎没有 `pe_ttm`/`ps_ttm`/`dv_ratio`/`net_operating_cash_flow`/`revenue`/`net_income`/`total_assets`，`materialize_scoring_columns` 静默跳过。

## 5. 需要你决定的事

| # | 事项 | 选项 |
|---|---|---|
| **A** | **10× 目标下一步**（R86 上限证据：需 Sharpe 9.71，实测 max 1.390；新方向 PEAD / daily_basic / 低换手 均已在策略层失败） | ① 你指定新方向（我在现有数据源内预注册）｜② 放开「可改 TSP 后端」以做结构性改动｜③ 接受「当前已试路径未达标」并记录（不写不可达） |
| **B** | **GAP-D17 / D18 根治**：是否允许改 TSP 后端（`_align_adj_factor_frame` 丢 date 列；重建清列） | ① 允许改后端（1 行 + 注册逻辑）｜② 保持 2-B：不改后端，管道后手动跑 `r109_post_pipeline_fix.sh`｜③ 记为已知局限 |
| **C** | **㉘ 在线误报率**（现 warn/crit 3 条，门槛 30 条） | ① 继续等自然样本（已跨 10+ 轮未处理）｜② 标为已知局限｜③ 手动跑门控脚本攒事件 |
| **D** | **是否把 6 列登记残留清掉**（`data/user_data/custom_factors/` 里 6 个 json 已证明无用） | ① 删｜② 留着 |
| **E** | **PR #1**（OPEN，head `a970fa84`） | ① 保持 OPEN｜② 合并｜③ 关闭 |

## 6. 未闭合缺口（GAP_REGISTER）

- **P0**：无
- **P1**：㉘ 在线误报率（等样本）；GAP-D17 / D18（上游）；GAP-D18 持久化
- **P2**：GAP-D14（已修）、GAP-E7（已修，阈值绑定 registry）、其余 30+ 条为覆盖/无权限类（记录在 `GAP_REGISTER.md`）

## 7. 复现命令

```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify            # 211 PASS / 0 FAIL
../backend/.venv/bin/python -m pytest tests -q               # 1664 passed / 4 skipped
../backend/.venv/bin/python scripts/r32_acceptance_check.py  # 29/3/0/0
bash scripts/r109_post_pipeline_fix.sh                       # 管道后一键修复
cd ../backend && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python -m pytest tests -q   # backend 全量
```
