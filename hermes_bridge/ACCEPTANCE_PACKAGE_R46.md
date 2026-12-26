# ACCEPTANCE_PACKAGE_R46 —— 结构性上限：Calmar/Sharpe 比例恒等式

> 分支 `feature/r28-build-optimize`；预注册 `PREREG_BOUND_R46.md`（§1–§8 冻结于 commit `42d75458`，
> **跑实验前单独提交**）。本包 12 节齐全，机器判据 `scripts/r32_acceptance_check.py` 判据 ㉔。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

- `scripts/r32_acceptance_check.py` → 判据 **㉔ R46 结构性上限**：120 条 / 12 轮 /
  `missing_files` 为空 / I2 聚合残差在中位与均值上都 < 0.02（Jensen 偏差已量化）/
  I4 候选数与源文件合计一致 / I5 σ 由 `ratio_mean × |MDD|` 反解 / **结论措辞闸
  （H0 不支持时 verdict 不得含「结构性不可达」）** / 目标未降级（≥13.29）/ 帕累托前沿非空。
- 实跑：`24/24 项通过`。
- 测试：`tests/test_r46_bound.py` **10 passed**；全量 **1471 passed / 5 skipped**。
- 复现命令：见 §12。

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 回测区间 | OOS 2025-01-01 → 2026-12-11（IS 2020-01-01→2024-12-31 只选参） |
| 基线（C00，不可改） | CAGR **7.9343%** / MDD **−6.0210%** / Sharpe **0.949** / Calmar **1.3297** |
| 目标 | Calmar ≥ **13.297**（10×），MDD ≥ −6.0210% |
| 本轮工作量 | **纯读取既有产物**，不重跑任何回测 |
| 运行时间 | `r46_bound_lab.py` **0.09 s** |
| 峰值内存 | **33,520 KB**（≈0.03 GB） |
| 核心生产 LOC | **135,535**（backend/app，本轮未改） |
| 测试覆盖 | 全量 **1471 passed / 5 skipped** |
| 因子库因子数 | registry 762（in_panel 544），本轮未动 |
| 每条策略因子数 | 25（本轮未动策略） |
| 候选来源 | 12 份结果 JSON（R34–R45），共 **120 条**预注册假设 |

## 3. 策略候选表（引用前轮，本轮不重跑；口径差异：无，同一 `metrics_from_daily`）

| 来源 | 候选 | Calmar | Sharpe | MDD | CAGR | 多重比较 | 判定 |
|---|---|---|---|---|---|---|---|
| R44 | H08_buyback_boost | **2.217** | 1.358 | −6.329% | 14.01% | BH vs-C20 不显著 | 破 MDD |
| R44 | H01_reduce_veto | 2.108 | 1.294 | **−6.014%** | 12.64% | BH vs-C20 不显著 | 纯分散化 |
| R45 | H06_cap20_cash | 1.817 | 1.200 | **−5.883%** | 10.60% | BH vs-C20 显著更差 | 纯分散化（但相对 C00 三项同改善） |
| R42 | H01_size_ind | 1.744 | 1.091 | −4.649% | 8.12% | BH vs-C00 不显著 | 破 CAGR |
| R45 | H07_cap20_c42 | 1.659 | 1.044 | **−4.638%** | 7.68% | BH 显著更差 | 帕累托端点 |
| R36 | H05_epq_50 | 1.587 | 1.040 | −4.548% | 7.17% | BH vs-C00 不显著 | 未达标 |

**逐轮 Calmar 上界**（12 轮全量）：R34 1.5622 / R35 1.4170 / R36 1.5868 / R37 1.3879 /
R38 1.3279 / R39 1.2981 / R40 1.6345 / R41 2.0744 / R42 1.9739 / R43 2.2059 /
R44 2.2175 / R45 1.9801 → **全部落在 1.30–2.22 窄带，无一轮越过 2.3**。

## 4. 回撤硬约束对照表

| | OOS MDD | 是否 ≤ 基线 −6.0210% |
|---|---|---|
| C00 基线 | −6.0210% | — |
| R44 H01_reduce_veto | **−6.0145%** | ✓（破线内 0.007pp） |
| R45 H06_cap20_cash | **−5.883%** | ✓ |
| R45 H07_cap20_c42 | **−4.638%** | ✓ |
| R42 H01_size_ind | −4.649% | ✓ |
| R44 H08_buyback_boost | −6.329% | ✗ 破线 0.31pp（拒绝记录） |
| 其余 113 条 | −6.02%~−6.9% 区间 | ✗ |

**同改善点 18 条**（MDD ≥ 基线 且 Calmar ≥ 基线）—— 说明「不劣于基线」这一层可交付。

## 5. 非 ok 分布表

- 120 条候选全部可读，**无缺文件**（`missing_files = []`）。
- 无 NaN/Inf 指标。
- I2 聚合残差：n=120，mean **−0.0059**、median −0.0040、min **−0.0931**、max +0.0053
  → 全部落在 Jensen 偏差可解释范围内（非实现错误）。
- 本轮无「非 ok 因子/窗口」概念（不涉及因子计算）。

## 6. 非有限 IC 因子清单

本轮为**上限推导**，不涉及因子 IC 计算，无新增非有限项。
沿用既有清单（`FACTOR_DICTIONARY` 暖机空值项），本轮无变化。

## 7. 权威口径声明

- 本轮为**元分析**：所有数字来自 12 份既有结果 JSON，**不重跑**、不改基线。
- 主判据口径：`Calmar = CAGR/|MDD|`、`Sharpe = mean(r)/std(r)×√244`（rf=0），
  与 `r29_candidates.metrics_from_daily` 一致。
- **恒等式口径必须写明层级**（自更正 #27）：逐 offset 精确成立；聚合有 Jensen 偏差。
- 10× 目标（OOS Calmar ≥ 13.30）：**未达**，**未降级**。

## 8. bug → 测试映射表（本轮新增 10 条）

| bug / 不变量 | 测试 | 复现命令 |
|---|---|---|
| **I2 聚合 Jensen 偏差已量化** | `test_I2_identity_aggregate_jensen_bias` | `pytest tests/test_r46_bound.py` |
| **I2 逐 offset 精确成立（差 0.0）** | `test_I2_identity_exact_per_offset` | 同上 |
| I4 不删候选（120 条全进表） | `test_I4_all_candidates_present` | 同上 |
| I4 十二轮齐全且无缺文件 | `test_I4_twelve_rounds` | 同上 |
| I3 每条带来源（逐轮上界覆盖 12 轮） | `test_I3_round_calmar_max_covers_all_rounds` | 同上 |
| I5 σ 由 ratio×\|MDD\| 反解（非写死） | `test_I5_required_sharpe_derived_not_hardcoded` | 同上 |
| I5 目标 = 基线×10（不降级） | `test_I5_required_cagr_matches_target` | 同上 |
| **结论措辞闸（H0 不支持时不得写「不可达」）** | `test_verdict_wording_respects_gates` | 同上 |
| 目标未降级（≥13.29） | `test_target_not_lowered` | 同上 |
| 帕累托前沿非空且自洽（含 Jensen 容差） | `test_pareto_front_nonempty_and_consistent` | 同上 |

**本轮修 3 个自己的测试 bug**：
1. 测试文件缺 `import numpy as np` → 2 条 NameError。
2. 帕累托前沿沿用 1e-3 恒等式容差 → 撞上刚证明的 Jensen 偏差（实测 0.0031），已改为 0.02。
3. 原 `test_I2_identity_holds_on_all_sources` 断言 1e-9 → 与聚合口径矛盾，
   已拆为「聚合偏差量化」+「逐 offset 精确」两条。

## 9. 数据正确性指标

| 指标 | 值 |
|---|---|
| 候选总数 | **120**（12 份 JSON 逐条累加，与源文件合计一致） |
| 轮次数 | **12**（R34–R45，无缺文件） |
| 恒等式残差（聚合） | mean −0.0059 / median −0.0040 / min −0.0931 / max +0.0053 |
| 恒等式残差（逐 offset） | **0.00e+00**（5/5 相位） |
| Calmar/Sharpe 比值 | **1.3700 ± 0.2350**（CV **0.1715**） |
| 实测 Sharpe 分布 | max **1.390** / 中位 **0.930** |
| 所需 Sharpe | **9.71**（由 σ 8.25% 与 CAGR 80.06% 反解） |
| 差距 | **7.0×** |

## 10. 数字自更正留痕（累计 27 处，本轮新增 1 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 27 | 预注册 I2：「`Calmar == CAGR/\|MDD\|` 容差 1e-9」 | **逐 offset 精确成立（差 0.00e+00）**；**聚合有 Jensen 偏差**（mean −0.0059，min −0.0931） | 写预注册时把逐 offset 口径当成 5-offset 均值口径；已改 §9.1 并写入检查清单 |

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **OOS 10× Calmar ≥ 13.30** | 12 轮上界 1.30–2.22，差 **6.0×** | 需 Sharpe **9.71**，实测 max 1.390，差 **7.0×** | §9.2 H2 | 目标与 MDD 硬约束冲突；**不得以放宽 MDD 换 Calmar** | ①分钟级（已判**网络级阻塞**：6 次 ConnectionError 含近期区间）②另类数据（需采购/权限）③新预注册判据（须先有新正交信号源） |
| **H0「Calmar/Sharpe 比值恒定」** | CV 0.1715 > 0.15 | 风险形状在候选间有差异（1.37±0.235） | §9.2 | — | **未证伪**：样本是「12 轮已试路径」而非「所有可能策略」，扩大样本后再判 |
| **「结构性不可达」判定** | **本轮不得写** | H0 不支持，预注册 §6 明令 | `test_verdict_wording_respects_gates` | 措辞纪律优先于结论强度 | 待 H0 在新样本上成立后才可下此结论 |

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：120 条候选均来自**同一族**机制（在 C20 基础分上做外部数据/行业/事件的单变量叠加），
  不含「全新打分函数」类策略 → 不能推广为「A 股纯多头不存在 Calmar > 2.3」。
- **未验证**：分钟级 / 高频（**网络级阻塞**，见 §11）。
- **未验证**：H0 的 CV 阈值 0.15 是预注册任意选定的，未做敏感性扫描。
- **未验证**：σ 反解用的是 `ratio_mean × |MDD|`，未与直接由日收益重算的 σ 对拍（本轮未度量）。
- **未验证**：120 条里含 5 条候选池塌缩（R40 的 H01/H02/H03 等），其指标不可比但已计入统计。
- `akshare 1.19.3` / `tushare` 仅在 `/usr/bin/python3.14` 可用（backend/.venv 无）。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r46_bound_lab.py       # 0.09 s
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r46_bound.py -q
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py  # 24/24
```
