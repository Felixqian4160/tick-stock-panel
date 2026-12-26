# 本轮验收包（R36）— 12 项强制产物

> 分支 `feature/r28-build-optimize`　回滚点 `ac752d9f`（R30）/ tag `baseline-r28-20261225`
> 本轮 commit：`c5d1d9b6`（R35 验收包）→ **`a30e52ca`**（R36 业绩快报路线）
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`
> **跨轮引用**：引用前轮的数字逐条标注「引用轮次 + 是否重跑」。

---

## 1. 验收判据脚本

| 项 | 值 |
|---|---|
| 脚本 | `hermes_bridge/scripts/r32_acceptance_check.py`（入库） |
| 复现 | `TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py` |
| 退出码 | `0` = 全过；非 `0` = 有项不达标 |
| 当前结果 | **14/14 项通过**（本轮新增 ⑭ R36 业绩快报结果） |
| 本轮新增判据 ⑭ | 10 条结果 / `n_trials==10` / DSR max < 0.95 / OOS Calmar max < 13.30 |

## 2. 基线 / 候选指标表

| 项 | 基线 C00 | 本轮最优候选 R36·H05 |
|---|---|---|
| 回测范围 | OOS 2025-01-01 ~ 2026-12-11（5 offset 均值） | 同 |
| 年化收益 | **7.93%** | **7.17%** |
| Sharpe | **0.949** | **0.966** |
| Calmar | **1.330** | **1.587** |
| 最大回撤 | **−6.02%** | **−4.55%** |
| 运行时间 | R36 实验 **6.08 s**（本轮实测） | — |
| 峰值内存 | **1.33 GB**（1,395,600 KB，本轮实测） | — |
| 核心生产 LOC | **135,535**（未变；本轮只加研究脚本） | — |
| 测试覆盖 | **1336 passed / 4 skipped**（本轮实测） | — |
| 因子库因子数 | **762**（in_panel 544；本轮未动因子库） | — |
| 每条策略因子数 | **25**（baseline top-25 |IC| ICW，同 R29） | 同（单变量腿合成，非重选因子） |
| 复现命令 | 见 §3 末尾 | — |

## 3. 策略候选表（本轮 10 条；R34/R35 各 10 条引用前轮，未重跑）

口径：OOS 2025-01-01~2026-12-11；IS 2020-01-01~2024-12-31；5 offset 均值；成本 0.0014 往返；
hold 20；m_pos 50（H06/H07 为 30）；纯多头无杠杆。

### R36 业绩快报路线（**本轮重跑**）

| 候选 | IS Calmar | OOS CAGR | OOS MDD | OOS Calmar | p | BH | DSR |
|---|---:|---:|---:|---:|---:|:--:|---:|
| H01_expq_50 | 0.175 | 7.01% | −5.52% | 1.269 | 0.352 | ✗ | 0.181 |
| H02_expq_25 | 0.172 | 7.42% | −5.78% | 1.282 | 0.252 | ✗ | 0.179 |
| H03_roe_50 | 0.174 | 7.21% | −5.41% | 1.333 | 0.466 | ✗ | 0.189 |
| H04_niyoy_50 | 0.168 | 6.84% | −5.69% | 1.202 | 0.233 | ✗ | 0.173 |
| H05_epq_50 | 0.176 | 7.17% | −4.55% | **1.587** | 0.575 | ✗ | 0.204 |
| H06_drift_niyoy | −0.017 | −1.49% | −5.69% | −0.264 | 0.040 | ✗ | 0.004 |
| H07_drift_roe | −0.029 | −1.17% | −5.57% | −0.193 | 0.050 | ✗ | 0.005 |
| H08_pure_expq | −0.119 | 2.08% | −3.84% | 0.544 | 0.138 | ✗ | 0.060 |
| H09_three_roe_yoy | 0.168 | 6.35% | −5.25% | 1.205 | 0.215 | ✗ | 0.162 |
| H10_accel_50 | 0.186 | 6.90% | −5.56% | 1.243 | 0.172 | ✗ | 0.168 |

**多重比较**：原始 p≤0.05 1 条（H06 0.040）→ BH-FDR(q=0.10) **0 条**；
DSR(n_trials=10) 最高 **0.204** → 全部 < 0.95。

### R34 / R35（引用前轮，**本轮未重跑**）

- R34（基本面 PIT / universe_pit / mainline / PEAD）：10 条，最高 Calmar **1.562**（H03 价值腿），
  BH 显著 0，DSR max 0.194 —— 见 `PREREG_EXTERNAL_DATA_R34.md` §8、`out/r34_external_results.json`
- R35（估值 daily_basic）：10 条，最高 Calmar **1.417**（H06 小市值腿），BH 显著 0，DSR max 0.206
  —— 见 `PREREG_VALUATION_R35.md` §8、`out/r35_valuation_results.json`
- 口径差异：无（三条路线共用同一基线 C00、同一 OOS 区间、同一成本与 offset）

复现：
```bash
# R36
/usr/bin/python3.14 hermes_bridge/scripts/r36_fetch_express.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r36_express_lab.py
# R34 / R35（前轮，需各自数据已就绪）
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r34_external_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r35_valuation_lab.py
```

## 4. 回撤硬约束对照表（基线 MDD vs 候选 MDD + 拒绝记录）

基线 OOS MDD = **−6.02%**。

| 组 | 满足 MDD ≥ −6.02% | 明细 |
|---|---:|---|
| R36 十假设 | **10 / 10** | 最好 H08 −3.84%、H05 −4.55% |
| R34 十假设（引用前轮） | 10 / 10 | 最好 H03 −3.99% |
| R35 十假设（引用前轮） | 10 / 10 | 最好 H09 −4.41% |

**拒绝记录**：本轮 **0 条**因 MDD 劣化被拒；但 **0 条**达到 Calmar ≥ 13.30、
**0 条** BH-FDR 显著、**0 条** DSR ≥ 0.95 → 合格策略 **0 条**。
帕累托：R36·H05（Calmar 1.587 / MDD −4.55% / CAGR 7.17%）是三轮 30 条里 Calmar 最高，
但 CAGR 仍低于基线 7.93%（拿收益换回撤），且 p=0.575 完全不显著 —— 不构成对基线的改进。

## 5. 非 ok 分布表（本轮重算）

`out/factor_eval_v1.parquet`（2286 行 = 762 因子 × 3 窗口）：

| status | 行数 | 原因 | 入阻塞清单 |
|---|---:|---|:--:|
| `ok` | 1629 | 有面板列、可算 | — |
| `not_in_panel` | 654 | 因子定义 `in_panel=false` | 是 |
| `mapped_column_missing` | 3 | 映射列 `quote_ts` 面板不存在 | 是 |

## 6. 非有限 IC 因子清单（本轮重算）

`status=ok` 且 `ic_mean` 非有限：**15 条 = 5 因子 × 3 窗口**（`n_dates=0`）：
`uf_alph_alpha026_v2`、`uf_gith_resmom_6m`、`uf_idio20`、`uf_zb_dmi_pdi_adx`、`uf_zb_dmi_pdi_adxr`
处理：保留定义；标「不可评估（n_dates=0）」；阈值统计先 `isfinite` 过滤。

## 7. 权威口径声明

| 口径 | 状态 | 用途 |
|---|---|---|
| **`eval_v1`**（`tsp.factor_eval.v1` rev 1.1） | **权威 AUTHORITATIVE** | 字典 / 策略研发 / 跨轮对比一律引用 |
| 旧 `oos` | **deprecated**（保留不删） | holdout 仅 22 采样日；无 status/NW/分组收益 |

R34/R35/R36 三条外部数据路线的业绩口径彼此一致（同一 C00 基线、同 OOS 区间、同成本），
**不存在混用**。

## 8. bug → 测试映射表（本轮新增 6 条；累计）

| bug / 不变量 | 测试 | 复现命令 |
|---|---|---|
| 快报只能 ann_date 当天及之后可用（不可提前到 end_date） | `test_r36_express.py::test_event_mat_starts_on_ann_date_and_persists`、`test_event_window_does_not_leak_before_ann_date` | `pytest hermes_bridge/tests/test_r36_express.py -q` |
| H06/H07 是 **20 日窗口**而非 asof 持续 | `test_event_window_mat_only_window_days_valid` | 同上 |
| `yoy_net_profit` = 去年同期净利润（非百分比） | `test_ni_yoy_semantics_last_year_net_profit_not_percent` | 同上 |
| R36 结果结构与「未达 10×」 | `test_r36_results_shape_and_target_not_met` | 同上 |
| R36 预注册结构冻结 | `test_r36_prereg_sections_frozen_structure` | 同上 |
| （前轮）`blend` 扩宇宙 / 权重失效 | `test_r34_external.py::test_blend_must_not_expand_universe` 等 4 条 | `pytest hermes_bridge/tests/test_r34_external.py hermes_bridge/tests/test_r35_valuation.py -q` |
| （前轮）PEAD 非确定性 | `test_r34_external.py::test_pead_signal_is_deterministic` | 同上 |

## 9. 数据正确性指标（基线定义 + 本轮结果）

基线定义（`R22_INVARIANTS_AND_BASELINES.md` §3）：M1 单位自洽率、M2 面板一致率、M3 注册成功率。

**本轮新增数据（express）的度量**：

| 指标 | 值 |
|---|---|
| 抓取行数 | **14,222**（36 期；`ni_yoy` 非空 12,754） |
| 分页修正 | 20181231 2000→2052；20191231 2000→2096（接口单次上限 2000，已用 `offset` 补齐） |
| 网格覆盖 | roe 59.91% / ni_yoy 58.57% / eps 60.12% / accel 39.38%（1927×1337） |
| 口径核实 | `yoy_net_profit` = 去年同期修正后净利润（002051.SZ 2024：n_income 3.6065e8 / yoy 3.6052e8） |
| 因果性 | `event_mat` / `event_window_mat` 均从 ann_date 起生效（测试锁定，不可提前） |

**M1/M2 本轮未重测** —— 原因：本轮未动面板与单位公式；上轮 R33 实测 2025 M1=1.0/M2=1.0、
2026 M1=0.999999/M2=1.0（546 列）。**M3 本轮未度量** —— 未重跑注册链。

## 10. 数字自更正留痕（累计 9 处，本轮无新增）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 1 | 评估「约需 6 小时」 | 约 40 分钟 | 未实测估算 |
| 2 | holdout \|ls_t\|>2 有 23 个 | 18 个 | polars NaN>2 为真 |
| 3 | 阻塞清单 197 条有实证 | 213 条 | 探针用错分区 |
| 4 | train 交易日 1215 | 1212 | 手写未核对 |
| 5 | PIT 每次 116,640 行 | 58,295~174,951 | 随分界日变化 |
| 6 | 审计报告含「生成时间」 | 已删 | 时钟字段致 sha256 不稳 |
| 7 | R29「满足 MDD 的 7 条」 | 6 条 | 未逐条复核 json |
| 8 | R34/R35 首版 H01–H05/H09/H10（假数字，H01/H02 同值） | 见各预注册 §8 | `blend()` 扩宇宙 41→1249 |
| 9 | R34 H08 2.63% → 2.45% | 2.40% | `polars.unique()` 顺序不稳 |

**本轮（R36）无数字更正**：首版即最终；H06/H07 在**运行前**已按 §3 改为 20 日事件窗口矩阵。

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 目标 | 现状 | 原因 / 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|
| **样本外收益 10×**（目标不变） | **未达标**：三轮 30 条最高 Calmar 1.587（R36·H05），需 ≥13.30 | 纯价量（R29/R30）+ 基本面 PIT（R34）+ 估值（R35）+ 业绩快报（R36）全部否证；BH 显著 0；DSR 最高 0.206 | 目标不降级；是**路径逐条证伪**，非目标冲突 | **未试且已知可得**：另类数据（未采购）、分析师一致预期（未采购）、`forecast`（3 组参数 0 行，疑无权限）；**已确认不可用**：分钟级 |
| MDD 不劣 + 显著优于基线 | 0 条（30 条全过 MDD，0 条显著） | DSR 全 < 0.95 | 同上 | 新路径须新预注册 + 同标准校正 |
| 核心 LOC ≤ 1/2 | 未达（135,535 vs 135,536） | 与「不删测试/文档/可读性」冲突 | 优先级倒数第二 | 行为等价接口化重构 |
| 端到端耗时 ≤ 10% | 未达（R36 6.08 s / 1.33 GB，真机实测） | 基线无 OOM → 非强制场景 | 低优先级 | 仅 OOM 触发时做 |

**帕累托前沿（三轮 30 条）**：Calmar 最高 R36·H05（1.587 / MDD −4.55% / CAGR 7.17%）；
MDD 最低 R36·H08（−3.84% / CAGR 2.08% / Calmar 0.544）；两者都不优于基线（7.93% / 1.330）
→ **前沿上没有任何一点同时超过基线 Calmar 与 CAGR**，即本轮不存在帕累托改进。

## 12. 覆盖局限声明（未验证项清单）

| 项 | 状态 |
|---|---|
| `express` 的 `perf_summary`/`update_flag` 语义 | 未使用、未验证 |
| `express` 修正（update_flag）历史版本 | 只保留每个 (symbol, end_date, ann_date) 一条 → 修正过程未建模 |
| R34 PIT 层 2 扰动 | 覆盖 109 列 × 6 组合（沿用 R32）；其余列未验证 |
| `daily_basic` 未进假设的字段（volume_ratio / ps / free_share 等） | 未验证 |
| `forecast`（业绩预告） | 3 组参数均 0 行 → **未验证/阻塞**（疑无权限） |
| 分钟级 / depth5 | **已确认不可用**（0 分区 + 探针 ✗；用户确认无分钟数据） |
| 另类数据 / 分析师一致预期 | 未采购、未验证 |
| 行业中性化 | `instruments` 无行业列 → 数据缺失，未验证 |
| M1/M2/M3（面板） | 本轮未重测（见 §9 原因） |
