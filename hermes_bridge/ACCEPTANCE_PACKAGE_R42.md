# 验收包 R42 — 方向 D：行业粗粒度（195 → 申万一级 31）

- 预注册：`hermes_bridge/PREREG_SW_R42.md`，**单独 commit `686609f4`（跑实验前冻结）**
- 实验：`hermes_bridge/scripts/r42_swlab.py` → `hermes_bridge/out/r42_sw_results.json`
- 数据抓取：`hermes_bridge/scripts/r42_fetch_sw.py`（可重现）
- 协议：IS 2020-01-01~2024-12-31；OOS 2025-01-01~2026-12-11；offsets [0,1,2,3,4]；
  hold 20；m_pos 50；cost_roundtrip 0.0014；纯多头无杠杆
- 本轮参照：**C20 = R41·H01**（u0 + 规模中性，13.14% / −6.35% / Calmar 2.0744）

## 1. 验收判据脚本

`hermes_bridge/scripts/r32_acceptance_check.py`，**本轮扩到 20 项（①–⑳）**，非零退出即失败。

⑳ 新增六重闸：
1. `n_trials == 10` 且 `len(results) == 10`
2. `DSR max < 0.95`（不得把未校正的显著性写成显著）
3. `OOS Calmar max < 13.30`（不得把未达标写成达标）
4. 三对照齐备（C00 / C20 / C21）+ 成本三档（x1/x2/x4）+ 换手 + 候选诊断
5. `data.n_industry == 31`（SW L1 粒度）
6. `data.pit_limitation` 含 `out_date`（PIT 局限必须披露）
7. C20 有效性闸 `|C20 − 2.074| < 0.30`、C21 有效性闸 `|C21| < 0.30`（防止对照空转）

⑩ 扩为 **9 个验收包**（R33/R35/R36/R37/R38/R39/R40/R41/R42）。

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 回测范围 | IS 2020-01-01~2024-12-31；OOS 2025-01-01~2026-12-11 |
| 基线 C00 OOS | CAGR **7.93%** / MDD **−6.0210%** / Calmar **1.3297** / 最差 offset 1.0210 |
| 参照 C20（R41·H01）OOS | CAGR 13.14% / MDD −6.35% / Calmar **2.0744** / 最差 offset 1.9146 |
| 本轮最佳（H06_ind_gate） | CAGR 12.48% / MDD −6.34% / Calmar 1.974 |
| 本轮最佳 MDD（H05_hold40） | MDD **−4.36%** / Calmar 1.579 |
| **过 MDD 硬约束的最高 Calmar（H01）** | CAGR 8.12% / MDD **−4.65%** / Calmar **1.744** |
| 运行时间 | lab **实测 7.14 s**（`/usr/bin/time -v`）；`r42_fetch_sw.py` 约 20 s（31 次 API） |
| 峰值内存 | lab **实测 838,184 KB ≈ 819 MB** |
| 核心生产 LOC | 135,535（本轮未改生产代码） |
| 测试 | **1402 passed / 4 skipped**（R41 基线）+ R42 新增 **10 passed / 1 skipped** |
| 因子库因子数 | **762**（registry）/ 544（in_panel）——**本轮未删任何因子定义** |
| 每条策略因子数 | **25**（K=25，与 C00/C20 完全一致，未变） |
| 复现命令 | 见 §11 末 |

## 3. 策略候选表（本轮 10 条，全部重跑；R34–R41 引用前轮）

OOS 区间均为 2025-01-01~2026-12-11，5 offset 均值。N=10，BH-FDR q=0.10，DSR n_trials=10。

| ID | CAGR | MDD | Calmar | 最差 off | 换手/期 | C×1 | C×2 | C×4 | p | DSR | BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H01_size_ind | 8.12% | −4.65% | 1.744 | 1.592 | 25.0% | 1.744 | 1.156 | 0.290 | 0.952 | 0.254 | ✗ |
| H02_size_ind_rank | 8.12% | −4.65% | 1.744 | 1.592 | 25.0% | 1.744 | 1.156 | 0.290 | 0.952 | 0.254 | ✗ |
| H03_ind_only | 4.98% | −8.06% | 0.617 | 0.550 | 32.0% | 0.617 | 0.328 | −0.059 | 0.396 | 0.089 | ✗ |
| H04_size_ind_vol | 0.27% | −5.32% | 0.057 | −0.117 | 33.3% | 0.057 | −0.224 | −0.467 | 0.053 | 0.019 | ✗ |
| H05_size_ind_hold40 | 6.84% | −4.36% | 1.579 | 1.337 | 31.3% | 1.579 | 1.295 | 0.731 | 0.585 | 0.189 | ✗ |
| H06_ind_gate | 12.48% | −6.34% | 1.974 | 1.816 | 26.6% | 1.974 | 1.648 | 0.936 | **0.046** | **0.333** | ✗ |
| H07_size_ind_g5 | 8.13% | −4.65% | 1.746 | 1.568 | 24.9% | 1.746 | 1.157 | 0.290 | 0.949 | 0.255 | ✗ |
| H08_u150_ind | 5.87% | −4.47% | 1.327 | 1.081 | 21.8% | 1.327 | 0.768 | 0.053 | 0.214 | 0.155 | ✗ |
| H09_size_ind_half | 9.40% | −10.21% | 0.921 | 0.859 | 33.1% | 0.921 | 0.715 | 0.324 | 0.749 | 0.143 | ✗ |
| H10_size_ind_indmom | 3.02% | −5.89% | 0.540 | 0.425 | 76.8% | 0.540 | 0.179 | −0.259 | 0.202 | 0.078 | ✗ |

**多重比较**：原始 p≤0.05 **1 条**（H06 p=0.046）；**BH-FDR q=0.10 通过 0 条**；DSR max **0.333 < 0.95**。
→ **无一条统计显著**，不得声称「已证实有效」。

**前轮引用（未重跑）**：R34 best 1.562 / R35 best 1.417 / R36 best 1.587 / R37 best 1.388 /
R38 best 1.328 / R39 best 1.298 / R40 best 1.635（破 MDD）/ R41 best 2.074（破 MDD）。
口径差异：R34–R40 用 u150 宇宙（候选 43/日），R41/R42 用 u0（候选 564/日）→ **不可跨轮直接比 Calmar**。

## 4. 回撤硬约束对照表

基线 C00 MDD = **−6.0210%**（硬约束：候选 MDD 不得更差）。

| ID | MDD | 判定 | 拒绝记录 |
|---|---|---|---|
| H01_size_ind | −4.65% | **通过**（优于基线 1.37pp） | 未拒绝；但 p=0.952 不显著、C×4=0.290 不过成本闸 |
| H02_size_ind_rank | −4.65% | 通过 | 与 H01 完全等价（rank 单调），冗余 |
| H03_ind_only | −8.06% | **拒绝** | 破 MDD 2.04pp |
| H04_size_ind_vol | −5.32% | 通过 | 但 CAGR 0.27% → Calmar 0.057，无意义 |
| H05_size_ind_hold40 | −4.36% | 通过 | Calmar 1.579 < C20 2.074 |
| H06_ind_gate | −6.34% | **拒绝** | 破 MDD 0.32pp（虽 Calmar 1.974 最高） |
| H07_size_ind_g5 | −4.65% | 通过 | ≈H01（min_group 不 binding） |
| H08_u150_ind | −4.47% | 通过 | 但候选仅 20/日（u150 宇宙再次塌缩） |
| H09_size_ind_half | −10.21% | **拒绝** | 破 MDD 4.19pp |
| H10_size_ind_indmom | −5.89% | 通过 | 但换手 76.8%/期、Calmar 0.540 |
| **C20（R41·H01，参照）** | −6.35% | **拒绝** | 破 MDD 0.33pp → R41 已按此拒绝交付 |

**通过 7/10，拒绝 3/10。** 但「通过 MDD」≠「达标」：达标需 Calmar ≥ 13.30，**0/10 通过**。

## 5. 非 ok 分布表

| 项 | 非 ok 数 | 原因 | 是否入阻塞清单 |
|---|---|---|---|
| 假设（未达 Calmar 13.30） | **10/10** | 合法路径连续九轮未破 2.1 | 是（记为「当前已试路径未达标」） |
| 假设（成本闸 ×4 < 1.0） | **10/10** | 成本模型按每次调仓全额收费，与 25%/期 换手脱钩 | 是（下一轮新增换手加权成本模型） |
| 假设（统计显著） | **10/10** | 300 天 OOS 上 0.3~0.5 Calmar 差不可检 | 是 |
| SW L1 覆盖 | 9/1337 只无标签 | 新股/退市未在 SW 分类内 | 否（85.67% 覆盖已披露） |

## 6. 非有限 IC 因子清单

**本轮未度量 + 原因**：R42 只做**打分变换与组合回测**，未重算因子 IC。
因子层 IC 口径权威仍为 `out/factor_eval_v1.parquet`（R30 产出，未改动）。
R42 未新增因子、未删除因子 → **不存在非有限 IC 因子增量**。

## 7. 权威口径声明

| 口径 | 权威 | 状态 |
|---|---|---|
| 因子 IC / Rank IC | `out/factor_eval_v1.parquet` | **权威**，本轮未变 |
| 因子值面板 | `data/factor_values/*.parquet`（617 列） | **权威** |
| **规模（市值）序列** | **`factor_values.log_float_mv`**（覆盖 59.75%） | **权威**；`r35_daily_basic.total_mv`（92.53%）**仅作交叉对照，不得用于阈值** |
| 行业分类（本轮） | **Tushare SW2021 L1**（31 类，`data/research/r42_sw_l1`） | **本轮权威**；R40 的东财 195 细分口径**不作废**，保留为「细分口径」，但 R42 起策略研发**引用 SW L1** |
| 分数矩阵 u150 | `out/_score_icw_w20.npy`（覆盖 3.94%） | C00 基线专用，**不得覆盖** |
| 分数矩阵 u0 | `out/_score_icw_w20_u0.npy`（覆盖 39.58%） | R41/R42 用，**不得覆盖** |

**并存口径处理**：东财 195 与 SW L1 31 并存 → 已明确「R42 起引用 SW L1」，
195 口径保留为历史证据（R40 已交付），**不废弃、不混用**。

## 8. bug → 测试映射表（本轮新增 10 条）

| # | bug / 不变量 | 测试名 | 复现 |
|---|---|---|---|
| 1 | in_date 前视（行业标签不得早于进入日） | `test_sw_industry_label_starts_after_in_date` | `pytest tests/test_r42_sw.py::test_sw_industry_label_starts_after_in_date` |
| 2 | SW L1 必须是 31 类（不是 195） | `test_sw_l1_has_31_industries` | 同上 `::test_sw_l1_has_31_industries` |
| 3 | PIT 局限必须披露（out_date 无退出历史） | `test_sw_l1_manifest_discloses_pit_limitation` | `::test_sw_l1_manifest_discloses_pit_limitation` |
| 4 | H02 ≡ H01（rank 单调不改变选择） | `test_h02_equals_h01_under_monotone_rank` | `::test_h02_equals_h01_under_monotone_rank` |
| 5 | 行业动量不得前视 | `test_sw_momentum_has_no_lookahead` | `::test_sw_momentum_has_no_lookahead` |
| 6 | 空行业组应为 NaN | `test_sw_momentum_empty_groups_nan` | `::test_sw_momentum_empty_groups_nan` |
| 7 | 结果结构完整（10 条 + 3 对照 + 成本三档） | `test_r42_results_structure` | `::test_r42_results_structure` |
| 8 | 未达 10× 不得写成达标 | `test_r42_target_not_met` | `::test_r42_target_not_met` |
| 9 | 基线 C00 仍是 u150（不得被 u0 覆盖） | `test_r42_baseline_still_u150` | `::test_r42_baseline_still_u150` |
| 10 | 成本闸 0/10 必须如实报告 | `test_cost_gate_all_fail_and_reported` | `::test_cost_gate_all_fail_and_reported` |

**本轮修的真 bug（1 处，工程级）**：
`r41_fullu_lab.diag_of` 原为 `main()` 内嵌套函数，**不可被下游 import** → R42 首次调用即 `ImportError`。
已提到模块级（`r41_fullu_lab.py` 新增模块级 `diag_of`），并保留原行为（`score_coverage_pct` /
`cand_per_day_median` / `days_below_m_pos` / `n_days` 四个字段完全一致）。
R41 结果未受影响（其调用点在 `main()` 内，行为等价）。

## 9. 数据正确性指标

| 指标 | 基线定义 | 本轮结果 |
|---|---|---|
| SW L1 行业数 | 申万 2021 一级 | **31** |
| SW L1 成员行数 | `index_member_all(l1_code=)` 全量 | **5,896 行** |
| 缓存标的覆盖 | 1,337 只（`_cache_symbols.npy`） | **1,328 只（85.67%）**；9 只无标签 |
| `in_date` 范围 | 进入行业日 | 1990-12-19 → 2026-11-25；838/1328 在 2019-01-02 前已在册 |
| `out_date` 非空 | 退出行业日 | **0 行**（无退出历史 → 已披露为 PIT 局限） |
| 组大小（中位） | 每日每行业成员数 | 2021-01-21 **28**；2023-02-17 **37**；2025-03-13 **37** |
| 组大小（≥3 的组数） | 可检验的行业数 | 2021 **30/31**；2023 **30/31**；2025 **31/31** |
| 规模序列覆盖 | `log_float_mv` | 59.75%（与 R41 一致，未变） |

## 10. 数字自更正留痕（累计 19 处，本轮新增 1 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| **19** | **「R42·H01 是九轮以来首次三项同时优于基线」** | **不是首次**：R40·H08_size_neutral 已达成（7.99% / −5.66% / 1.421，p=0.946、DSR 0.204）；R42·H01（8.12% / −4.65% / 1.744）是**该形态的更强实例，不是首次** | **结论先行、未先回读 R40 的 `out/r40_neutral_results.json` 就下断言** |

前 18 处见 `ACCEPTANCE_PACKAGE_R41.md` §10。

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 项 | 现状 | 原因 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|
| **OOS Calmar ≥ 13.30（10×）** | 本轮最高 **1.974**（H06）；过 MDD 的最高 **1.744**（H01） | 合法路径连续九轮未破 2.1 | **目标冲突而非未努力**：纯多头 + MDD 不劣化 → Calmar 上限被波动率结构锁死 | ① 换手加权成本模型（释放被高估 4× 的成本）；② 延长 OOS（2027 数据累积）；③ 正交 alpha 源（B 文本情绪 / C 稀疏腿事件化）；④ 分钟级（需 Pro+ 权限，当前 0 分区） |
| 统计显著 | BH 0 / DSR 0.333 | 300 天 OOS 上 0.3~0.5 Calmar 差不可检 | 样本量不足，非方法失效 | 更长 OOS + 换手加权成本 + 多市场状态分段 |
| 成本闸（C×4 ≥ 1.0） | **0/10**（最高 H06 0.936） | `simulate()` 每次调仓按完整往返收费，与 25%/期 换手脱钩 → 基础已高估 ~4×，×4 = 高估 ~16× | 口径问题，非策略问题 | 下一轮预注册**换手加权成本模型**（新判据，不改既有 ×4 闸） |
| H02/H07 与 H01 冗余 | — | rank 单调变换；min_group=5 不 binding | 多重比较口径偏保守（BH 用 10 条 > 有效独立数） | 下一轮先做**有效假设数**复核再定 N |
| H08 候选仅 20/日 | — | u150 宇宙 + 行业 demean 双重收缩 | 已在 R41 定性（u150 塌缩） | 不再用 u150 做行业实验 |

**帕累托前沿（OOS 均值，本轮定位）**：
- **C00**：Calmar 1.330 / MDD **−6.0210%**（基线，MDD✓）
- **R42·H01**：Calmar **1.744** / MDD **−4.65%**（MDD✓，过约束的最高 Calmar）
- **R41·H01（C20）**：Calmar **2.074** / MDD −6.35%（MDD✗）

三者互不支配。**按「回撤不劣化 > 可证实收益」的优先级，R42·H01 是本轮唯一可作为「过约束基线」的候选，
但统计不显著、成本闸不过 → 仍不构成交付。**

## 12. 覆盖局限声明（未验证项清单）

1. **SW L1 无退出历史（未验证）**：`out_date` 全空 → 转行业股票的旧行业区间无标签。
   这是**保守**方向（不产生前视），但**会低估早期覆盖**。**不得声称「完整 PIT 行业历史」。**
2. **9 只标的无 SW L1 标签（未验证）**：1,337 中 1,328 只有标签，9 只（0.67%）在任何行业中性化中恒为 NaN。
3. **只覆盖 SW2021 分类（未验证）**：SW2014 / 中信 / 证监会口径未测，结论不可外推到其他分类体系。
4. **只覆盖 2020-2026（未验证）**：2019 及之前未回测，早期市场结构差异未检验。
5. **分钟级/另类数据未覆盖（未验证）**：本机分钟库 0 分区（需 Pro+ 权限）；R38/R39 的
   稀疏腿覆盖率 0.32%~2.21%，事件化口径（方向 C）未做。
6. **成本模型未含换手加权（未验证）**：×4 闸是压力测试，不代表真实成本；真实成本估计未做。
7. **行业中性化的其他实现未测（未验证）**：H01 只测了 demean；`zscore`（R40 H02）在 SW L1 粒度下
   **未重跑**（本轮用 H02 = 行业内 rank 替代）。

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
# 1) 数据（需系统 python，含 tushare）
/usr/bin/python3.14 scripts/r42_fetch_sw.py
# 2) 全宇宙分数（R41 已产出，如需重建）
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/build_score.py \
  --window 20 --k 25 --l 120 --universe 0 --out _score_icw_w20_u0.npy
# 3) 实验
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r42_swlab.py
# 4) 测试
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r42_sw.py -q
# 5) 验收（20 项）
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```
