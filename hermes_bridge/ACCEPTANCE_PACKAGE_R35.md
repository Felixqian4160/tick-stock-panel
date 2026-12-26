# 本轮验收包（R35）— 12 项强制产物

> 分支 `feature/r28-build-optimize`　回滚点 `ac752d9f`（R30）/ tag `baseline-r28-20261225`
> 前序 commit：`84c8d555`（R34 外部数据）→ `3eb07336`（分钟数据不可用）→ **`cb5460b8`**（R35 估值路线）
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`
> **跨轮引用**：凡引用前轮的数字均逐条标注「引用轮次 + 是否重跑」。

---

## 1. 验收判据脚本

| 项 | 值 |
|---|---|
| 脚本 | `hermes_bridge/scripts/r32_acceptance_check.py`（已入库） |
| 复现 | `TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py` |
| 退出码 | `0` = 全部通过；非 `0` = 有项不达标 |
| 当前结果 | **13/13 项通过**（本轮新增 ⑬ R35 估值结果 + 自更正留痕） |

本轮新增判据 ⑬ 的判定项：10 条结果 / `n_trials==10` / DSR max < 0.95 /
OOS Calmar max < 13.30 / **权重生效=True**（H01 与 H02 不再同值）/
**自更正留痕=True**（PREREG §9 存在）。13/13 输出尾巴：
```
PASS ⑫ R34 外部数据结果  10 条 / n_trials=10 / DSR max=0.194 / OOS Calmar max=1.562（达标线 13.30）
PASS ⑬ R35 估值数据结果  10 条 / n_trials=10 / DSR max=0.206 / OOS Calmar max=1.417（达标线 13.30）/ 权重生效=True / 自更正留痕=True
```

## 2. 基线 / 候选指标表

| 项 | 基线 C00 | 最优候选 R34·H03 | 最优候选 R35·H06 |
|---|---|---|---|
| 回测范围 | OOS 2025-01-01 ~ 2026-12-11（5 offset 均值） | 同 | 同 |
| 年化收益 | **7.93%** | **6.23%** | **7.97%** |
| Sharpe | **0.949** | **0.923** | **0.971** |
| Calmar | **1.330** | **1.562** | **1.417** |
| 最大回撤 | **−6.02%** | **−3.99%** | **−5.66%** |
| 运行时间 | R35 实验 **9.56 s**（本轮实测） | — | — |
| 峰值内存 | **3.49 GB**（3,660,072 KB，本轮实测） | — | — |
| 核心生产 LOC | **135,535**（未变；本轮只加研究脚本，不动 `backend/app`） | — | — |
| 测试覆盖 | **1330 passed / 4 skipped**（本轮实测） | — | — |
| 因子库因子数 | **762**（in_panel 544，引用 R33；本轮未动因子库） | — | — |
| 每条策略因子数 | **25**（baseline top-25 |IC| ICW，同 R29） | 同（沿用 baseline 权重结构） | 同 |
| 复现命令 | 见 §3 末尾 | — | — |

> 说明：R35 为单变量腿合成（0.5/0.5 或 0.75/0.25），不是重新选因子 → 因子数不变 = 25。
> 核心 LOC 本轮未重测（未改 `backend/app`），引用 R33 的 135,535。

## 3. 策略候选表（本轮 20 条：R34×10 + R35×10）

口径：OOS 2025-01-01~2026-12-11；IS 2020-01-01~2024-12-31；5 offset 均值；成本 0.0014 往返；
hold 20；m_pos 50（H08 R34 为 30）；纯多头无杠杆。**本轮全部重跑**（无跨轮引用）。

### R34 外部数据路线（基本面 PIT / universe_pit / mainline / PEAD）

| 候选 | IS Calmar | OOS CAGR | OOS MDD | OOS Calmar | p | BH | DSR |
|---|---:|---:|---:|---:|---:|:--:|---:|
| H01_quality_50 | 0.183 | 5.19% | −5.68% | 0.924 | 0.061 | ✗ | 0.119 |
| H02_quality_25 | 0.184 | 7.41% | −5.88% | 1.265 | 0.381 | ✗ | 0.180 |
| H03_value_leg | 0.181 | 6.23% | −3.99% | **1.562** | 0.422 | ✗ | 0.190 |
| H04_growth_leg | 0.173 | 6.90% | −5.68% | 1.217 | 0.290 | ✗ | 0.175 |
| H05_safety_leg | 0.175 | 6.54% | −6.00% | 1.091 | 0.150 | ✗ | 0.152 |
| H06_mainline_gate | −0.044 | 3.45% | −4.82% | 0.721 | 0.329 | ✗ | 0.122 |
| H07_pit_universe | 0.196 | 7.93% | −6.02% | 1.330 | 1.000 | ✗ | 0.194 |
| H08_pead | −0.146 | 2.40% | −5.91% | 0.500 | 0.241 | ✗ | 0.053 |
| H09_pure_financial | −0.092 | 2.10% | −5.07% | 0.427 | 0.106 | ✗ | 0.049 |
| H10_three_legs | 0.199 | 3.80% | −4.96% | 0.761 | 0.040 | ✗ | 0.085 |

### R35 估值数据路线（Tushare daily_basic）

| 候选 | IS Calmar | OOS CAGR | OOS MDD | OOS Calmar | p | BH | DSR |
|---|---:|---:|---:|---:|---:|:--:|---:|
| H01_val_50 | 0.191 | 5.26% | −4.52% | 1.165 | 0.248 | ✗ | 0.145 |
| H02_val_25 | 0.196 | 7.94% | −5.68% | 1.410 | 0.981 | ✗ | 0.206 |
| H03_div_50 | 0.197 | 6.77% | −5.47% | 1.233 | 0.460 | ✗ | 0.188 |
| H04_valdiv_50 | 0.198 | 6.10% | −4.68% | 1.300 | 0.388 | ✗ | 0.183 |
| H05_lturn_50 | 0.190 | 6.82% | −5.16% | 1.324 | 0.508 | ✗ | 0.201 |
| H06_size_50 | 0.193 | 7.97% | −5.66% | **1.417** | 0.975 | ✗ | 0.203 |
| H07_pure_val | −0.060 | −1.96% | −5.97% | −0.327 | 0.054 | ✗ | 0.001 |
| H08_val_gate | 0.280 | 5.85% | −5.32% | 1.115 | 0.152 | ✗ | 0.143 |
| H09_three_val_div | 0.197 | 4.36% | −4.41% | 0.991 | 0.267 | ✗ | 0.129 |
| H10_three_val_lturn | 0.188 | 4.08% | −5.04% | 0.811 | 0.215 | ✗ | 0.113 |

**多重比较校正**：R34：原始 p≤0.05 1 条（H10 0.040）→ BH-FDR(q=0.10) **0 条**；
R35：原始 p≤0.05 **0 条** → BH **0 条**；两轮 DSR(n_trials=10) 最高 0.194 / 0.206，**全部 < 0.95**。

复现：
```bash
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r34_external_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r35_valuation_lab.py
# 数据抓取（系统 python 有 tushare SDK）
/usr/bin/python3.14 hermes_bridge/scripts/r35_fetch_daily_basic.py
# 产物：out/r34_external_results.json / out/r35_valuation_results.json
```

## 4. 回撤硬约束对照表（基线 MDD vs 候选 MDD + 拒绝记录）

基线 OOS MDD = **−6.02%**。

| 组 | 满足 MDD ≥ −6.02% | 明细 |
|---|---:|---|
| R34 十假设 | **10 / 10** | 全部不劣于基线；最好 H03 −3.99% |
| R35 十假设 | **10 / 10** | 全部不劣于基线；最好 H09 −4.41% |

**拒绝记录**：本轮无一条因「MDD 劣化」被拒（20 条全过 MDD 硬约束）；
但 **0 条达到 Calmar ≥ 13.30**（最高 1.562），且 **0 条 BH-FDR 显著 / 0 条 DSR ≥ 0.95**
→ 「MDD 不劣化 + 显著优于基线 + 达 10×」**0 条**。
帕累托：R34·H03（Calmar 1.562, MDD −3.99%）是 20 条里 Calmar 最高；但 CAGR 6.23% < 基线 7.93%，
不是对基线的帕累托改进（拿收益换回撤）；且 p=0.422 完全不显著。

## 5. 非 ok 分布表

本轮重算 `out/factor_eval_v1.parquet`（2286 行 = 762 因子 × 3 窗口）：

| status | 行数 | 原因 | 是否入阻塞清单 |
|---|---:|---|:--:|
| `ok` | 1629 | 有面板列、可算 | — |
| `not_in_panel` | 654 | 因子定义 `in_panel=false`（无对应面板列） | 是 |
| `mapped_column_missing` | 3 | 映射列 `quote_ts` 面板不存在（全空死列） | 是 |

## 6. 非有限 IC 因子清单（本轮重算）

`status=ok` 且 `ic_mean` 非有限：**15 条 = 5 因子 × 3 窗口**（`n_dates=0`，整列空）：

`uf_alph_alpha026_v2`、`uf_gith_resmom_6m`、`uf_idio20`、`uf_zb_dmi_pdi_adx`、`uf_zb_dmi_pdi_adxr`

处理结论：保留定义不删；标记「不可评估（n_dates=0）」；阈值统计一律先 `isfinite` 过滤。

## 7. 权威口径声明

| 口径 | 状态 | 用途 |
|---|---|---|
| **`eval_v1`**（`tsp.factor_eval.v1` rev 1.1） | **权威 AUTHORITATIVE** | 一切字典 / 策略研发 / 跨轮对比引用它 |
| 旧 `oos` | **deprecated**（保留不删） | holdout_2026 仅 22 采样日 vs eval_v1 236 交易日；无 status / 无 NW / 无分组收益 |

禁止混用；字典已标注（`FACTOR_DICTIONARY.md` 生成器侧改，重跑整链后一致）。

## 8. bug → 测试映射表（本轮新增 3 条 + 既有）

| 本轮新确认 bug | 测试 | 复现命令 |
|---|---|---|
| `blend()` 在 baseline score 为 NaN 处回退取新腿 → 宇宙 41→1249（R34/R35 首版数字失真） | `test_r34_external.py::test_blend_must_not_expand_universe`、`test_blend_weight_must_matter`；`test_r35_valuation.py::test_blend_does_not_expand_universe`、`test_blend_weights_must_matter` | `pytest hermes_bridge/tests/test_r34_external.py hermes_bridge/tests/test_r35_valuation.py -q` |
| `pead_signal()` 依赖 `polars.unique()` 输出顺序 → H08 在 2.63/2.45/2.30% 漂移 | `test_r34_external.py::test_pead_signal_is_deterministic` | 同上 |
| 估值方向语义（EP=1/PE：低 PE → 高分） | `test_r35_valuation.py::test_ep_sign_is_low_valuation_high_score` | 同上 |

既有（引用 R32/R33，未改）：`test_r31_eval.py` 8 条 + `test_r30_causal.py` 2 条 +
`test_r32_pit.py` 12 条（含 `test_audit_report_has_no_clock_field`、`test_pair_grid_runs_missing_control_is_bad`）。

## 9. 数据正确性指标（基线定义 + 本轮结果）

基线定义（`R22_INVARIANTS_AND_BASELINES.md` §3）：M1 单位自洽率（0<t≤100%）、
M2 面板一致率（factor_values↔enriched，rel err<1e-9）、M3 因子注册成功率。

**本轮新增数据的度量**（daily_basic，本轮实测）：

| 指标 | 值 |
|---|---|
| 抓取行数 | **9,189,893** 行（8 年）/ 20 列 / 376 MB，失败 0 次 |
| 对齐到 1927×1337 网格后有效格 | 2,383,998（占 92.5%） |
| `val` 覆盖 | 92.5% 　`div` 72.07% 　`lturn` 92.53% 　`size` 92.53% |
| `pe_ttm` 空值 | 27.0%（主要是亏损）；`dv_ttm` 空 29.5%（无分红） |
| 财务 asof 因果对拍 | 通过（`000001.SZ` 2025-04-01~10 逐日 roe 与手工 asof 完全相等） |

**M1/M2 本轮未重测** —— 原因：本轮未动面板与单位公式；上一轮（R33）实测 2025 M1=1.0/M2=1.0、
2026 M1=0.999999/M2=1.0（546 列）。**M3 本轮未度量** —— 未重跑注册链。

## 10. 数字自更正留痕（累计 9 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 1 | 旧评估实现「约需 6 小时」 | 约 40 分钟 | 未实测估算 |
| 2 | holdout \|ls_t\|>2 有 23 个 | 18 个 | polars NaN>2 为真 |
| 3 | 阻塞清单 197 条有实证 | 213 条 | 探针用错分区 |
| 4 | train 交易日 1215 | 1212 | 手写未核对 |
| 5 | PIT 每次 116,640 行 | 58,295~174,951 | 随分界日变化 |
| 6 | 审计报告含「生成时间」 | 已删 | 时钟字段致 sha256 不稳 |
| 7 | R29「满足 MDD 的 7 条」 | 6 条 | 未逐条复核 json |
| **8** | **R34/R35 首版 H01–H05、H09、H10（假数字；H01/H02 同值）** | **修正后见 §3** | **`blend()` 扩宇宙 41→1249（违反 §7 宇宙一致性）** |
| **9** | **R34 H08 = 2.63% → 2.45%** | **2.40%（两次一致）** | **`polars.unique()` 输出顺序不稳定** |

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 目标 | 现状 | 原因 / 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|
| **样本外收益 10×**（目标不变） | **未达标**：最高 OOS Calmar 1.562（R34·H03），需 ≥13.30 | 纯价量已证伪（R29/R30）→ R34 外部数据 10 条 + R35 估值 10 条全否证；BH 显著 0 条，DSR 最高 0.206 | 目标不降级；是**路径已证伪**不是目标冲突 | **已确认可用未试**：`express` 业绩快报（Tushare 免费档，已探明有数据）→ 新预注册；另类数据需采购；**分钟级已确认不可用**（用户 2026-12-26「没有分钟数据」） |
| MDD 不劣 + 显著优于基线 | 0 条（20 候选全过 MDD，但 0 条显著、0 条达 Calmar 目标） | DSR 全 < 0.95 | 同上 | 同上（新路径须新预注册 + 同标准校正） |
| 核心 LOC ≤ 1/2 | 未达（135,535 vs 135,536） | 与「不删测试/文档/可读性」冲突 | 优先级倒数第二 | 行为等价接口化重构 |
| 端到端耗时 ≤ 10% | 未达（R35 实验 9.56 s / 3.49 GB，属真机实测） | 基线无 OOM → 非强制场景 | 低优先级 | 仅 OOM 触发时做 |

## 12. 覆盖局限声明（未验证项清单）

| 项 | 状态 |
|---|---|
| R34 PIT 层 2 扰动 | 覆盖 109 列 × 6 组合（沿用 R32）；其余 653 列未验证 |
| R35 daily_basic 的 PIT 口径 | 按「交易日收盘后可得」使用，**未做 Fama-MacBeth 类复盘**；已声明 |
| `daily_basic` 其余字段（volume_ratio / ps / turnover_rate / free_share 等） | 未进入本轮 10 条假设（未用尽） |
| `express`（业绩快报） | 已探明可拉（1 行样本），**未预注册、未使用** |
| `forecast`（业绩预告） | 试 3 组参数均 0 行 → 疑无权限，**未验证/阻塞** |
| 分钟级 / depth5 | **已确认不可用**（0 分区 + 探针 ✗；用户确认无分钟数据） |
| 另类数据 | 未采购、未验证 |
| 行业中性化 | `instruments` 无行业列 → 数据缺失，未验证 |
| M1/M2/M3（面板） | 本轮未重测（见 §9 原因） |
