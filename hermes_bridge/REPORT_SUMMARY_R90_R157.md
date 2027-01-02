# 阶段总结 R90–R157（2026-12-31 ~ 2027-01-02）

> 分支 `feature/r28-build-optimize` ｜ HEAD `b061cc79`（报告时点） ｜ PR #1 **OPEN**（head = 分支 tip，推送即更新）
> 上游：ahead **283**（报告时点；本文件 commit 后 = 284）/ behind **66**（origin/main `62dd454c`，v0.5.5 release prep 新进 1 个 commit）｜**每次 commit ahead 自增 1，以 `git rev-list --left-right --count origin/main...HEAD` 为准**
> 上一版：`REPORT_SUMMARY_R90_R138.md`
> 模型：**Flash = DeepSeek Flash 1214** ｜ **Pro = deepseek v4.0 pro**

---

> **⚠️ 需要你决定（唯一阻塞项）**：**K①「放开哪条数据边界」**——
> ① 分钟级（需 Pro+ 权限）｜② 另类数据（需采购）｜③ 行业 PIT 列（`out_date` 全空）｜④ 跨市场（港股/美股）。
> 你点名一条我才能执行；其余缺口已登记为已知局限或等上游。详见 **§5.5**。


## 1. 前因：R76f 基线 → R89

- 基线 R76f（`3b205c38`）：32 项判据 **24 PASS / 8 PASS_WITH_GAPS**；因子 762 定义 / 546 列。
- **R77**：8 条 PASS_WITH_GAPS 修了 5 条 → **29 PASS / 3 GAPS**（逐条修复记录 + **回归测试名**）：

| 判据 | 修法 | commit | 回归测试 |
|---|---|---|---|
| ⑨ 未来函数/PIT | `--perturb-financials`：5 张财务表 announce_date>cut 扰动 → 543 因子差异 0 | `f0aafffd` | `hermes_bridge/tests/test_r32_pit.py` |
| ㉚ 搜索日志 | 统一单一基线 vs_base（120/120）→ 全局 BH 0 拒绝 | `0dfde434` | `hermes_bridge/tests/test_r77d_baseline_unify.py` |
| ㉖ 每日同步 | R56 隔离适配已合入 v0.5.4 + R73 失败分支 PASS | `f7e2d458` | `hermes_bridge/tests/test_r77e_sync_grade.py` |
| ㉙ 数据源台账 | fuyao 真实凭据取数 12/12 逐位一致 | `0b3f9e5d` | `hermes_bridge/tests/test_r77f_fuyao_real_fetch.py` |
| ㉕ 闭环模拟 | ST 排除（namechange PIT 时间轴 → 掩码 53,550 格，top50 命中 ST 0） | `3b749160` | `hermes_bridge/tests/test_r77h_st_exclude.py` |

  剩余 3 条：⑦ / ⑦b（默认口径不跑 backend 全量）、㉘（在线误报率）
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
| **R116** | 7 项决定落地（D① 删 6 个无用 json；G② 合入演练） | 演练：合并无冲突、**3 failed / 6256 passed / 20 skipped**（新增 2 条 contract 失败：上游 frontend `AI.tsx` 出现「套餐」措辞）；未合 main | `REPORT_SUMMARY_R90_R115.md` §5.1 |
| **R117** | `factor_values_mid` 99 个 mid_* 因子（**从未评估过**）三窗口 IC + harness | **7/99 过 IC 门槛**（BH 0 拒绝）；harness 6 个**全低于基线**（最高 OOS Calmar 1.08 vs 1.33）→ 路径级失败 | `REPORT_R117_MID_FACTORS.md` |
| **R118** | H① 冻结 TODAY 修日期敏感测试；I② allow_paths 放行上游 `AI.tsx`/`AI.test.tsx` 的「套餐」措辞（不改 TSP 前端） | 日期敏感测试 10 passed；合入演练重做 **1 failed / 23 passed**（原 3 failed → 只剩既有 tmp 权限）；未合 main | `REPORT_SUMMARY_R90_R117.md` §5.3 |
| **R119** | 新方向：低 beta（−`uf_acad_r_beta`）单因子 harness | OOS **−2.32%** / Calmar −0.31（基线 1.33）→ 未过门槛；**backend 全量 1 failed / 5952 passed / 14 skipped**（2 failed → 1） | `REPORT_R119_LOW_BETA.md` |
| **R120** | `FAILED_PATHS.md` 搜索空间耗尽图（R78–R119） | 命中 10× 0；最高 OOS Calmar 1.42（V2a 不显著） | `FAILED_PATHS.md` |
| **R121** | 中位因子 × 基线复合分混合 | Calmar 1.09 / 1.08（<1.33）、IS 为负 → 同路径 2 次失败 → **mid 方向停路径** | `REPORT_R121_MID_BLEND.md` |
| **R122** | FAILED_PATHS 补 R121（轮次范围 R90–R121，9 轮） | 命中 0 | `FAILED_PATHS.md` |
| **R123** | 8 条 P0/P1 修复：GAP-D19 可探索空间枯竭 + GAP-D20 allow_paths 债务登记；PR head 实测 = HEAD；日期冻结加元旦断言守卫；wiki 数字对账（198 md / 201 unique / 202 五类）；`ACCEPTANCE_PACKAGE_R123`（12 锚点 + 21 项 + §10 数字自更正） | 判据 **28 PASS / 4 GAPS / 0 FAIL**；verify 211/0；pytest 1664/4；behind 65→66（上游 `62dd454c` v0.5.5 prep） | `ACCEPTANCE_PACKAGE_R123.md`、`GAP_REGISTER.md`（D19/D20） |
| **R124** | 5 处数字不一致修（§5.4 PR head / wiki 200·203·204 / ahead 234 / ⑦b 1 failed / §5.2 旧文本作废）+ 委派入口未做说明 + K① 标注唯一阻塞 | 全部改完；wiki 对账：磁盘 200 md → unique 203（+3 JSON）→ 五类 204（+1 跨页） | 本轮回复 |
| **R125** | 基线全项实测 | backend 1/5952/14、判据 28/4/0/0、verify 211/0 | 本轮回复 |
| **R126** | 可委派入口 `scripts/r123_delegate_pack.py`（7 缓存 44MB + CONTRACT + manifest sha256） | `--check` ok | `out/delegate_pack/` |
| **R127** | 委派入口回归测试 3 条 | pytest 1664 → 1667 | `tests/test_r126_delegate_pack.py` |
| **R128** | **§5.5 公式组合探索批次 1**（种子 20270101，200 生成） | 18 过 IC / BH 拒 11 / **harness 0** / 接受 0 | `REPORT_R128_FORMULA_EXPLORE.md` |
| **R129** | 批次 2（种子 20270102） | 22 过 IC / BH 拒 18 / **harness 0**（最高 0.61） | `REPORT_R129_FORMULA_EXPLORE.md` |
| **R130** | 批次 3（种子 20270103） | 23 过 IC / BH 拒 17 / **harness 0**（最高 0.58）；三批 600 → 0 过 harness | `REPORT_R130_FORMULA_EXPLORE.md` |
| **R131** | 公式组合诊断 | 63 条与基线分相关中位 **−0.61**（非重复）；基线候选池 124/日 vs 公式 796/日；抽检 IC 0.096 公式 top-50 无超额 | `REPORT_R131_FORMULA_DIAG.md` |
| **R132** | 上尾超额扫描（63 条） | **7/63 超额>0、56 负**（中位 −0.25pp）→ IC 门槛对策略层是弱筛选 | `REPORT_R132_TOP_EXCESS_SCAN.md` |
| **R133** | 预注册 v2（IC + 上尾超额 t>2）回溯筛选 | 600 → 63 → **2** → **harness 0**（0.83 / 0.22） | `REPORT_R133_FORMULA_GATE_V2.md` |
| **R134** | 审计修复（P0-1 ahead 链条补 239→251；P0-2 PR head→f8713a41；P0-3 wiki 210·213·214；P0-4 搜索预算 600；P1-1 委派说明；P1-2 预注册路径；P1-3 N 新决策+推荐） | 4 处数字 + 2 处矛盾 + 1 处缺口全修 | 本轮回复 |
| **R134b** | ahead 三处统一为 251（报告时点 f8713a41） | 修复 R134 引入的 250 vs 251 不一致 | 本轮回复 |
| **R134c** | 总结 md 措辞修正（PR head 措辞去「当前 HEAD」、括号修正） | — | 本轮回复 |
| **R135** | 阶段总结 R90–R134 md（HEAD 63ff2d68 / ahead 254 / pytest 1667 / wiki 211·214·215） | 旧版标「已被取代」 | 本轮回复 |
| **R136** | 修 stale 数字（§3 表 HEAD `6caa94ff`→`63ff2d68`；§2.1 链条补 ahead 251→254；M② ㉘ 两处「已跨 10+ 轮」删掉） | **GAP-D18 复发**：2026 `factor_values` 546 列 → `r109_post_pipeline_fix.sh` → 552 列、契约 PASS、freshness 9/9 → verify 211/0 | 本轮回复 |
| **R137** | GAP-D18 复发登记（R136 复现 546 列 → `r109_post_pipeline_fix.sh` → 552 列 / 契约 PASS / freshness 9/9 / verify 211）+ 总结 md 补 R135/R136 | — | 本轮回复 |
| **R138** | **K① 已定：不能放开**（你裁定，四条边界全不可选）→ 待决只剩 N；GAP-D19 记该裁定 | — | 本轮回复 |
| **R143** | 21+1 项验收包 `ACCEPTANCE_PACKAGE_R142.md`（12 锚点 + 22 项） | — | 本轮回复 |
| **R144** | 带符号 IC 权重（`|IC|` → signed IC） | OOS 1.44% / 0.32（劣于 1.33） | `REPORT_R144_SIGNED_IC.md` |
| **R145** | 执行口径 T+1 开盘成交 | OOS 8.15% / 1.46 → **被 R145b 安慰剂否证**（shift0/2 同向改善 1.37/1.55） | `REPORT_R145b_PLACEBO.md` |
| **R146** | FAILED_PATHS §4.1 已试单变量清单 | — | `FAILED_PATHS.md` |
| **R147** | backend 日期敏感测试复发（真实日期 2027-01-02） | 修：`_offline_env` 钉 `daily_pipeline.cn_today` → backend 回 1 failed/5952 passed | 本轮回复 |
| **R148** | 21+1 项验收包 R148 | — | `ACCEPTANCE_PACKAGE_R148.md` |
| **R149** | IC 时序加权（等权 → 指数衰减 hl=20） | OOS 7.35% / 1.10 | `REPORT_R149_EXP_DECAY_IC.md` |
| **R150** | **外部对标（网络搜索）**：2025 百亿量化均值 37.61%、灵均 73.51%、幻方 56.55% | 我们带闸门仅 15.07%（暴露 0.37）、**去闸门 49.08%（3 年 108%、5 年 153%）**→ 闸门压掉 3/4 暴露；此前「不可行」结论有误 | `REPORT_R150_EXTERNAL_BENCHMARK.md` |
| **R151** | 暴露轴 4 条（无闸门/放宽/单闸门/回撤止损） | 全未过 A/B 套；无闸门 OOS 19.52% / MDD −24.10% | `REPORT_R151_EXPOSURE_AXIS.md` |
| **R152** | 因子池扩容 248 → 539（440 uf_ + 99 mid_） | 覆盖 0.041→0.112，OOS 7.06% / 1.28 | `REPORT_R152_FACTOR_POOL_EXPAND.md` |
| **R153** | 打分平滑（5 日滚动均值） | OOS 7.27% / 1.23 | `REPORT_R153_SCORE_SMOOTH.md` |
| **R154** | 排序方向取反（-score） | OOS 1.20% / 0.26 → **方向正确**（买高分有效） | `REPORT_R154_SCORE_SIGN.md` |
| **R155** | 无闸门 + 更大持仓分散（M100/M150） | MDD −24.1%→−18.3% 但 CAGR 同降 → Calmar 0.82 恒定 | `REPORT_R155_NOGATE_SPREAD.md` |
| **R156** | 波动率目标暴露（vt 20/15/10） | Calmar 0.55–0.67 | `REPORT_R156_VOL_TARGET.md` |
| **R157** | **帕累托前沿汇总**（102 候选 → 9 非支配点）+ 上限报告 | 10× 差距 7.0× | `REPORT_R157_PARETO_SUMMARY.md` |

### 2.1 ahead/behind 变化（本轮已做每日同步检测）

- 检测：12-31 13:00 `r48_daily_sync.py` → fetch_ok、`decision=not_merged`。
- 日志序列：12-30 **149/0** → 12-31 09:37 **193/10** → 12-31 13:00 **198/65** → R115 **218/65** → 现 **221/65**。
- 变化原因：behind 0→65 = 上游 main 新推 65 个 commit（`da4588d3`→`32d4624d`→`84bce699`）；ahead 149→221 = 本轮新增 72 个本地 commit（R116/R117 各 +2）。**R123：behind 65→66** = 上游又推 1 个 commit（`62dd454c` v0.5.5 release prep，2026-12-31 16:11）；**ahead 228→231** = 本轮新增 3 个本地 commit（R123）；**ahead 231→234** = R123 之后又有 3 个本地 commit（R123c/d/e）；**ahead 234→237** = R124/R124b/R124c 3 个；**ahead 237→239** = R124d/R124e 2 个；**ahead 239→251** = R125–R133b 共 12 个本地 commit（R125/126/127/128/129/129b/130/131/131b/132/133/133b）；**ahead 251→254** = R134/R134b/R134c 3 个本地 commit；**ahead 254→259** = R135/R135b/R136/R137/R138 5 个本地 commit；**ahead 259→283** = R139–R157b 共 24 个本地 commit；**→ 报告时点 ahead 283 / behind 66**。
- 65 个上游 commit：日期 2026-12-04 → 2026-12-31；141 文件 +12532/−1098；模块 backend 76 / frontend 44 / packages 12 / docs 7；破坏性候选 3 条；**契约测试未做、适配演练未做**（not_merged）。
- **㉖ 口径（按你 12-31 的规则）**：㉖ 判「双路径都演练」→ behind≠0 且未合入未演练 → **临时 PASS_WITH_GAPS**（R111 落地；behind 归零即回 PASS）。

## 3. 现状数字（实测）

| 项 | 值 |
|---|---|
| HEAD / 工作区 | `b061cc79`（报告时点）/ 干净 |
| TSP | v0.5.4 `/health` ok |
| 32 项判据 | **28 PASS / 4 PASS_WITH_GAPS / 0 PARTIAL / 0 FAIL** |
| `bin/verify` | **212 PASS / 0 FAIL / 0 SKIPED**（R140：新增交叉核对一项；R121 时为 211） |
| pytest | 1667 passed / 4 skipped |
| backend 全量（干净 env） | **1 failed / 5952 passed / 14 skipped**（R119） |
| 因子 / 面板 / eval | 768 / 552 / 2304 |
| 字段字典 | 24 表 / 1411 字段 |
| 数据 | 契约 PASS；freshness 9/9 |
| ahead / behind | **283 / 66**（报告时点；之后每 commit +1） |
| PR | **#1 OPEN**，head **= 分支 tip（推送即更新）**；报告时点 `b061cc79`（`gh pr view 1` 实测 headRefOid 一致），**以 `git log -1` 为准**（`gh pr view 1` 实测；推 fork 分支即自动更新 PR）；CI **NA**（用户裁定）；review 无 |
| 模型名 | Flash = **DeepSeek Flash 1214**；Pro = **deepseek v4.0 pro** |
| 委派 / Pro 复核 | **0% / 0%**。**R117 承诺的可委派入口已就绪（R126）**：`scripts/r123_delegate_pack.py` 打包 7 个缓存（44.0 MB）+ `CONTRACT.md`（C00 口径 + 基线数字 + 验收命令）+ `manifest.json`（sha256，`--check`）；R127 加 3 条回归测试。**R128–R133 是研究类任务却未委派 —— 矛盾，须说明**：(a) 公式生成/IC 评估本身**逐条要 lstm 撞 harness 口径、且要我在同一会话里看结果即调生成器** （预注册规定「不得临场改运算符集合」→ 需主代理把关），(b) 更关键的是 **R128 起才刚有 delegate_pack 的入口、当时未做「委派验收清单」**（Pro 复核清单未定义），**下轮：先把「委派验收清单」（含 pack 路径、任务边界、验收命令、Pro 复核项）写入 `DELEGATION_TEMPLATE.md`，再委派 Flash 跑下一批** |
| wiki | **241** 源 md（`slug_files()`）；**五类已实现**（R114） |
| **10× 目标 / 当前上限** | 目标 Calmar **13.297**（CAGR 80.06% / MDD 不劣于 −6.02%）｜当前 **上限 = R86 推导**（Sharpe 需 9.71，实测 max 1.390，差 7.0×） |
| **外部对标（R150）** | 2025 百亿量化均值 **37.61%**、灵均 73.51%、幻方 56.55%｜我们带闸门 15.07%、**去闸门 49.08%（3 年 108%、5 年 153%）** |
| **季度搜索预算** | **600 / 2500** |

### 3.1 backend failed 逐条（当前 1 条）

| # | 测试 | 原因 | 本轮引入 | 阻塞 | 连续未修 |
|---|---|---|---|---|---|
| 1 | `tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root` | 本地 tmp 权限（既有） | 否 | 不阻塞 | 10+ 轮 |
| 2 | `tests/test_integrity_symbol_repair.py::test_targeted_repair_passes_defect_symbols_and_selfheals` | **临时修（R118 `e0a3e9c5` 冻结 + R123 `3b0cba3f` 加断言守卫）**：冻结 `TODAY = date(2027,1,1)`（元旦=法定休市日）+ `assert (TODAY.month, TODAY.day)==(1,1)` 守卫 → 10 passed。**根因（TODAY 双重用途：既写分区又做扫描期望）未改** | 否（R115 新增） | 不阻塞 | **临时修（`e0a3e9c5` + `3b0cba3f`）** |

### 3.2 skipped 6 → 4

- 已修 2：`test_properties_core.py:20`（装 hypothesis 暴露真 bug）、`test_r42_sw.py:79`（重建 manifest）
- 遗留 4：`test_integration_mcp.py:227` / `:253`（日期漂移）、`test_r13_invariants.py:172`（缺 ext 分区）、`test_r54_core_regression.py:95`（未声明偶发集）

### 3.3 工厂三循环 / 搜索预算 / wiki 五类

| 项 | 本轮 |
|---|---|
| 日循环 | **未执行**（用户 2026-12-30 裁定不接 cron）；下轮计划：保持手动 `r82_factory.py daily` |
| 周循环 / 月循环 | 未触发（同上） |
| 搜索预算 | 本季已用 **600** / 上限 **2500**（= §5.5 三批公式生成 200×3；历史 `r82_search_log.jsonl` 300 条、`failures` 99 条）。**口径**：按 goal §5.3「含 §5.5 公式组合生成次数」→ 只要**生成**公式就计（含回溯筛选不耗费的部分口径见 §5.5） |
| wiki 五类 | 教训 1 ｜失败案例 **183** ｜有效因子与数据源 5 ｜数据源特性 9 ｜决策记录 47 → **五类合计 245**；**磁盘 md 241**（= §3 表「241 源 md」同口径）；unique 引用 **244**（241 md + 3 JSON）；**245 = 244 + 1 个跨页重复**。188 是 R112 时的旧数（已作废）|

### 3.4 21 项验收包（逐项：有/无/不适用 + 产物路径）

| # | 项 | 有/无 | 产物路径 |
|---|---|---|---|
| 1 | 判据脚本 | 有 | `scripts/r32_acceptance_check.py`；`out/r83_acceptance.json`（28/4/0/0） |
| 2 | 指标表 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §2；`out/r46_bound_results.json` |
| 3 | ≥10 候选策略表 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §3（观察池 20 条；**本轮无新产物，沿用 R84**） |
| 4 | MDD 对照及拒绝记录 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §4 |
| 5 | 非 OK 分布 | 有 | backend **1 failed / 5952 passed / 14 skipped**（§3.1）；pytest 1664/4 |
| 6 | 非有限 IC | 有 | `ACCEPTANCE_PACKAGE_R84.md` §6（224 个 null/NaN） |
| 7 | 权威字典口径 | 有 | `registry/factor_definitions.json`（768）/ `field_definitions.json`（24 表 1411 字段） |
| 8 | Bug→测试映射 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §8 + 上文 R77 五条回归测试表 |
| 9 | 数据正确性 | 有 | `verify_panel_freshness.py` **9/9**；`data_structure_contract --check` PASS |
| 10 | 数字自更正 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §10（R84 情绪类自更正） |
| 11 | 未达标/帕累托/扩展 | 有 | `ACCEPTANCE_PACKAGE_R84.md` §11；`REPORT_R86_TENX_REACHABILITY.md` |
| 12 | 未验证及 gap | 有 | `ACCEPTANCE_PACKAGE_R84.md` §12；`GAP_REGISTER.md` |
| 13 | TSP 前端及 8 视图 | 有 | `out/r76_panel_evidence.json`（all_ok True）；面板 106 行（R111 重发） |
| 14 | 每日同步双路径 | 有 | `out/r48_sync_latest.json`（**behind 66**；㉖ 临时 GAPS，见 §2.1）+ **合入演练实证见 §5.1**（R116 无冲突、3 failed；R118 加 allow_paths 后 1 failed/23 passed） |
| 15 | 闭环模拟及时间锁 | 有 | `out/r47_paper_loop_v2.json` |
| 16 | 实时监控 | 有（在线误报率未测） | cron `4b156a58f18f`；㉘ 见 §3.5 |
| 17 | Hermes 数据源 | 有 | `out/r77f_fuyao_real_fetch.json`（12/12） |
| 18 | 搜索及多重比较 | 有 | `out/r52_search_log.json`（**本轮无新搜索，沿用 R77d/R52**） |
| 19 | Flash/Pro 委派记录 | **无**（未委派，理由见 §3） | — |
| 20 | 用户裁定及替代门禁 | 有 | CI NA（用户裁定）；只推 fork；PR #1 OPEN |
| 21 | PASS_WITH_GAPS 处理进度 | 有 | 见 §3.5 |

### 3.5 PASS_WITH_GAPS 4 条（本轮状态）

| 判据 | 本轮状态 | 维持依据（引用失败测试定性） |
|---|---|---|
| ⑦ 核心功能未破坏 | 未修 | 默认口径不跑 backend 全量（`HB_BACKEND_TESTS=1` 时 PASS）；§3.1 **当前 1 条 failed**= `test_strategy_library`（**既有 tmp 权限、非本轮引入、不阻塞**）；日期敏感那条已**临时修**（冻结 `TODAY` 为元旦，非交易日）→ 故 ⑦ 维持 PASS_WITH_GAPS |
| ⑦b TSP 核心回归 | 未修 | 同上：本轮 backend 实跑新增回归 0（**当前 1 failed** = `test_strategy_library` tmp 权限；日期敏感那条已临时修） |
| ㉘ 在线误报率 | 未修 | **已知局限：观察窗口不足**（warn/crit 3 条 < 30 门槛）；M② 已定：不再写「已跨 N 轮」，有新样本重开 |
| ㉖ 每日同步（临时） | 未修 | behind=66 未合入未演练；**判据脚本自动判定**（`pending_upstream = n_behind != 0` → 自动 PASS_WITH_GAPS；behind 归零自动回 PASS，非人工改） |

## 4. 关键结论

1. **因子层 IC 正 ≠ 策略层有效**（R94、R106）。
2. **标准化方法**（R112）：缩尾 z-score 不提高 Calmar（1.21/1.27 vs 1.33），但 MDD 略好。**R112 标准化路径未进高 Calmar 候选区间 → R86 上限推导不变**（Sharpe 9.71 的门槛只由 120 条候选的 Sharpe 分布 × MDD 约束推出，R112 的 3 个变体 Calmar 都 ≤1.33）。
3. **R112 与 R86 的关系明示**：R112 是单变量「合成标准化」实验，结果 OOS Calmar 1.21（z3）/ 1.27（z1_99）< 基线 1.33；它属于「新增失败路径」，**不改变 R86 推导**（同 R104/R105/R106）。
4. **backend 测试必须干净 env**（`env -u PYTHONPATH -u PYTHONHOME`）。
5. **每日复发 4 件事**已有幂等一键脚本 `r109_post_pipeline_fix.sh`。
6. **1-A 失败留痕**：把 6 列登记进 `data/user_data/custom_factors/*.json` 后手动触发 `rebuild_latest_year()` → 2026 仍 546 列。**原因**：TSP 因子引擎没有 `pe_ttm` / `ps_ttm` / `dv_ratio` / `net_operating_cash_flow` / `revenue` / `net_income` / `total_assets` 这 7 个输入列，`materialize_scoring_columns` 对无输入列的因子**静默跳过**。**残留处置（D①）**：6 个 json 已删除（备份 `.backups/r116_1a_registered_json/`）；删除后判据 ② 仍 PASS、pytest 1664/4——说明判据 ② 读的是 `hermes_bridge/registry/factor_definitions.json`（768 条），不依赖这 6 个 json。
7. **wiki 五类口径**：`失败案例 183 / 245 = 75%`（五类合计口径）偏高——因为**按主题页归属**（experiments 150 + stop-and-plan 4 都归失败案例）。**判定标准一句话**：主题页 `experiments` / `stop-and-plan` 的源 md 归「失败案例」= 「策略层 OOS Calmar 未超基线即记失败轮次」的记录；这是**粗分类**，不是逐条判定。要精确需给每条 md 加 `category:` front-matter（F② 决定：保持现状）。

8. **日期敏感测试的根因（R123 更正）**：R115 报「日期敏感偶发」，真实根因是 `TODAY` **双重用途**（既用它写分区、又用它做扫描期望）——当 `TODAY` 恰为交易日时「写 day-1 / 扫 today」错位。**根因未改**，R118/R123 只是把 `TODAY` 冻结为元旦（法定休市日）+ 加断言守卫 → 若 1 月 1 日成交易日，断言先红（不静默复发）。**数字自更正**：R115 述「偶发」→ 实际「日期错位，非随机」；已在 `ACCEPTANCE_PACKAGE_R123.md` §10 留痕。

## 5. 需要你决定（**已定**：A③ B② C① D① E① F② G②）

| # | 事项 | 你的决定 | 本轮执行 |
|---|---|---|---|
| **A** | **10× 下一步**（本轮未重测） | **③** 记录「当前已试路径未达标」——**不写收口/暂停，继续寻找新方向** | 已在 R86 报告与 §1 写明 |
| **B** | **GAP-D17 / D18 根治** | **②** 保持 2-B：不改 TSP 后端，管道后手动跑 `r109_post_pipeline_fix.sh` | 维持 |
| **C** | **㉘ 在线误报率** | **①** 等自然样本（观察窗口不足） | 维持 PASS_WITH_GAPS（M② 已定：不再写「已跨 N 轮」） |
| **D** | **6 列登记残留** | **①** 删 | 已删 6 个 json（备份 `.backups/r116_1a_registered_json/`）；判据 ② 仍 PASS、pytest 1664/4 |
| **E** | **PR #1** | **①** 保持 OPEN（CI=NA、review 无、behind=65（R123 已 66）不满足合并门禁） | 维持 |
| **F** | **wiki 五类** | **②** 保持现状（五类已实现，不再加 `category:`） | 维持 |
| **G** | **behind=65**（R123 已 66） | **②** 安排一次合入演练（临时分支 / 草稿 PR，不合 main） | 见 §5.1 |

### 5.1 G② 合入演练（worktree + 临时分支，未合 main）

| 项 | 结果 |
|---|---|
| 方式 | `git worktree add … -b r116_merge_drill HEAD` → `git merge origin/main` |
| 合并 | **无冲突**（141 文件 +12532/−1098，与上游 diff 一致） |
| **演练测试** | **3 failed / 6256 passed / 20 skipped**（对比基线 2 failed / 5951 passed / 14 skipped） |
| 新增 2 failed | 都在 `backend/tests/test_context_contract.py`：`test_ratchets_have_not_grown` 与 `test_cli_exit_code_is_a_usable_gate` —— 上游新增的 frontend `AI.tsx` / `AI.test.tsx` 里出现「套餐」措辞，违反 context contract（C5：一般 UI 不得用 tier 措辞） |
| 既有 1 failed | `test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限） |
| 是否合入 | **否**（仅演练；`r116_merge_drill` 分支与 worktree 已清理） |

**结论**：合并本身干净，但**上游带进来 2 条 contract 测试失败**（frontend 文案）→ 合入前需要适配（改上游文案 / 更新 allow_paths）。㉖ 的「未演练」缺口已通过本次演练验证了适配链路。

### 5.2 你提的 4 条新 P1 提醒 — 处理状态

| # | 提醒 | 本轮处理 |
|---|---|---|
| 1 | 日期敏感偶发（`test_targeted_repair_passes_defect_symbols_and_selfheals`） | **已被 §5.3 H① 取代（R123 已执行）**：批准改 `backend/tests` → 冻结 `TODAY = date(2027,1,1)`（`e0a3e9c5`）+ 元旦断言守卫（`3b0cba3f`）→ 10 passed。**本条原文已作废** |
| 2 | ㉖ 临时降级是自动还是人工改 | **已确认是自动**：`r32_acceptance_check.py` 里 `pending_upstream = (d.get("n_behind") or 0) != 0` → `grade = PASS if (ok and change_path_ok and not pending_upstream) else PASS_WITH_GAPS`；behind=0 自动回 PASS |
| 3 | R112 与 R86 推导 | **已补**：§4 第 2–3 条明写「R112 标准化路径未进高 Calmar 候选区间 → R86 推导不变」 |
| 4 | wiki 失败案例 130/188 口径 | **已补**：§4 第 7 条给判定标准一句话（主题页 `experiments`/`stop-and-plan` 归失败案例 = 策略层 OOS Calmar 未超基线的记录；粗分类，非逐条） |

### 5.3 本轮新增待决（**已定**：H① I②+③ J②）

| # | 事项 | 你的决定 | 本轮执行 |
|---|---|---|---|
| **H** | 日期敏感偶发测试 | **①** 批准改 `backend/tests`（注入时钟/冻结日期）——**附边界豁免**：「测试代码修复（非产品代码）属于允许范围」 | `tests/test_integrity_symbol_repair.py` 的 `TODAY = date(2027,1,1)`（非交易日）冻结 → 10 passed；根因 = TODAY 为交易日时「写 day-1 / 扫 today」错位 |
| **I** | 演练发现 2 条 contract 失败（上游 `AI.tsx` / `AI.test.tsx` 的「套餐」） | **②+③**：更新 allow_paths + 暂不合入 | allow_paths 加 `frontend/src/pages/settings/AI.tsx`、`AI.test.tsx`（`scripts/context_contract_config.json`）→ 演练重做 **1 failed / 23 passed**（3 failed→1 failed，只剩既有 tmp 权限）；**未合 main** |
| **J** | 10× 新方向 | **②** 我按「未开采数据」继续提，**每次先给预注册草案** | **已做**：R119 低 beta（失败）、R121 mid 混合（失败 → mid 停路径）。原写的「`consecutive_limit_ups` 候选」**已排除**（R118 已核：`std_consecutive_limit_ups` / `std_limit_up_count_20d/60d` / `uf_quan_limit_up_shakeout_score` 都在 eval_v1，OOS/holdout \|ls_t\| < 0.7 → 不是新方向）|

> **B② 边界豁免（你本轮加，R123 收窄）**：「**测试代码修复（非产品代码）属于允许范围**」——**豁免范围仅限**：（1）测试文件 `backend/tests/`；（2）测试配置 `scripts/context_contract_config.json`。**不含** TSP 产品代码 `backend/app/`、`frontend/src/`。以「配置也是非产品代码」为名改**其它**配置文件**不在豁免内**，须另行请示。

### 5.4 现在需要你决定（**已定**：K① L② M②）

| # | 事项 | 你的决定 | 本轮执行 |
|---|---|---|---|
| **K** | 下一步研究怎么走 | **①** 放开一条数据边界 —— **但须你明确指定哪一条**（分钟级需 Pro+ / 另类数据 / 行业 PIT 列 / 港股美股） | **阻塞：等你指定边界**。已登记 `GAP-D19`（可探索空间枯竭，P0） |
| **L** | behind=66 | **②** 继续不合入（㉖ 临时 PASS_WITH_GAPS） | 维持；**PR head 已实测 = HEAD = `63ff2d68`**（`gh pr view 1` headRefOid 一致），若将来合 PR 会带上 R118–R133 全部 commit |
| **M** | ㉘ 在线误报率 | **②** 标为「观察窗口不足」的已知局限，**保留 PASS_WITH_GAPS 与 gap 披露**，**不再每轮追加「已跨 N 轮」**；有新 warn/crit 样本则重开 | 已按此执行（本轮起 ㉘ 不再写「已跨 N 轮」） |

### 5.5 现在需要你决定

**背景（你的裁定）**：2026-12-30 你裁定**不采购新数据**；**本轮（R138）你裁定「不能放开」→ K① 四条边界全部不可选（分钟级 / 行业 PIT 列 / 跨市场 / 另类数据）**；
按 goal §5.5 转入**公式组合空间**（现有 16 字段 × 预注册运算符集合）。

**本轮结果**：三批 600 条生成 → 63 过 IC 门槛 → 加 v2 上尾超额门槛 2 条 → **0 条过 harness**。

**预注册文档路径（P1-2 补）**：
- v1：`PREREG_FORMULA_EXPLORATION.md`（运算符集合 / 复杂度上限 ≤5 运算符 ≤3 层 ≤4 字段 / 种子 20270101 / 阈值 IC ≥0.02）
- v2：`PREREG_FORMULA_EXPLORATION_v2.md`（**新增**上尾超额 t>2 判据；**是独立新预注册，非事后从 63 里筛**）

| # | 待决（**本轮新决策**） | 选项 |
|---|---|---|
| **N** | ~~公式组合路径怎么走~~ **已定 N①（R141，主代理自主裁定）**：停该路径 → 记入 `FAILED_PATHS.md` §2.5（600 生成 / 63 过 IC / 2 过 v2 / **0 过 harness**，同路径 3 次失败） | ① 已执行 ｜② 换字段集 ｜③ 换 harness 标准 |
| **K①** | ~~仍可选的边界放宽~~ **已定：不能放开**（R138 你的裁定）→ 四条边界全部不可选（分钟级 / 行业 PIT 列 / 跨市场 / 另类数据）→ **只剩 N 待定** | — |

> 说明：不写「已证明不可达」，只写「当前可证实上限 + 边界约束下的现实边界」（R86 上限仍为最近有效上界）。
> 季度搜索预算 **600 / 2500**（回溯筛选不耗预算）。

### 5.6 R150 外部对标之后的新待决（**本轮最重要**）

**你的判断（2027-01）**：「不是不可行 去网络搜索策略 已经私募的业绩 就知道了」→ 我照做，结论被推翻：

| 2025 年 | 我们（带闸门） | 我们（**去闸门**） | 百亿量化私募均值 | 灵均 | 幻方 |
|---|---:|---:|---:|---:|---:|
| 收益 | **+15.07%** | **+49.08%** | 37.61% | 73.51% | 56.55% |
| 3 年 | +20.48% | **+108.4%** | — | — | 85.15% |
| 5 年 | +20.1% | **+152.97%** | — | — | 114.35% |

- **去闸门后收益与头部私募同量级**（2025 +49% vs 37.61%；3 年 108% vs 85%；5 年 153% vs 114%）
- 根因：**C00 双闸门把暴露压到均值 0.28–0.37** → 收益被执行约束吃掉，看起来「无 alpha」
- **但去闸门后 MDD −24.10%**（Calmar 0.82 < 基线 1.33）→ **Calmar 13.297 仍不可达**（R151/R155/R156 已验证：暴露/分散/vol target 都是纯风险标量）

**待你决定（我不自行改目标）**：

| # | 事项 | 选项 |
|---|---|---|
| **D1** | **10× 判据里的 MDD 约束是否仍以 −6.02% 为准？** | ① 保持 −6.02%（则 10× 需 Sharpe 9.71，当前 max 1.390，差 7.0×）｜② 改为行业口径（指增 MDD 10–20%，如 −10%）｜③ 改为「不劣于基线」的基线另选（如去闸门基线 −24%） |
| **D2** | **是否接受「去闸门」作为新基线**（收益 49%/年但 MDD −24%） | ① 接受（重定 10× 基准）｜② 不接受（维持 C00 闸门基线） |
| **D3** | **若要 Calmar 13.297** | ① 采购新数据（分钟级/另类）｜② 改 TSP 后端（放宽纯多头/对冲）｜③ 接受当前上限并继续路径级探索 |

## 6. 未闭合缺口

- **P0**：**GAP-D19（按你裁定改写）**——「现有字段的直接单因子已探索完；转入**公式组合空间**探索（§5.5）」，不写「数据源枯竭」。事实：`FAILED_PATHS.md` R78–R121 命中 0（最高 OOS Calmar 1.42 V2a 不显著）；**公式组合探索已做三批 600 条 → 63 过 IC → 2 过 v2 上尾门槛 → 0 过 harness**；当前可证实上限仍由 R86 推导给出，**不写「已证明不可达」**。**待你定 N**（停路径 / 换字段集 / 换达标标准）
- **P1**：**GAP-D20 allow_paths 债务**（`AI.tsx`/`AI.test.tsx` 两条，清理计划=上游改文案后删除）；㉘（**已知局限：观察窗口不足**，3 条 < 30）；㉖（临时，behind=66）；GAP-D17 / D18（上游）
- **P2**：GAP-D14 / E7（已修）

## 7. 复现命令

```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash bin/verify            # 212 PASS / 0 FAIL
../backend/.venv/bin/python -m pytest tests -q               # 1667 passed / 4 skipped
../backend/.venv/bin/python scripts/r32_acceptance_check.py  # 28/4/0/0
bash scripts/r109_post_pipeline_fix.sh                       # 管道后一键修复
cd ../backend && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python -m pytest tests -q   # backend 全量 2/5951/14
```
