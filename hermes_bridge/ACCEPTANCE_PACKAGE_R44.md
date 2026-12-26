# ACCEPTANCE_PACKAGE_R44 —— 公告事件化（方向 B）

> 分支 `feature/r28-build-optimize`；预注册 `PREREG_NOTICE_R44.md`（冻结于 commit `6f8f0e6d` 之前，
> 跑实验前单独提交）。本包 12 节齐全，机器判据 `scripts/r32_acceptance_check.py` 判据 ㉒。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

- `scripts/r32_acceptance_check.py` → 判据 **㉒ R44 公告事件结果**：10 条 / n_trials=10 /
  DSR<0.95 / OOS Calmar<13.30 / **四对照（C00+C20+C42+C22 空事件）** / 成本三档 /
  换手 / 诊断 / **I6 空事件对照** / **I2 公告日期列** / **主判据 = vs-C20** /
  **MDD 硬约束通过 = 恰好 [H01_reduce_veto]** / 公告行 ≥ 500k。
- 实跑：`22/22 项通过`（判据 ①–㉒）。
- 测试：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests -q`
  → **1448 passed / 9 skipped**（R44 新增 `tests/test_r44_notice.py` 12 条）。
- 复现命令：见 §12。

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 回测区间 | OOS 2025-01-01 → 2026-12-11（IS 2020-01-01→2024-12-31 只选参） |
| 基线（C00，不可改） | CAGR **7.9343%** / MDD **−6.0210%** / Sharpe 0.949 / Calmar **1.3297** |
| 上轮参照（C20 = R41·H01） | CAGR 13.1431% / MDD −6.3483%（**破线 0.33pp**）/ Sharpe 1.305 / Calmar 2.0744 |
| 本轮最好 Calmar | **H08_buyback_boost 2.217**（14.01% / −6.33%，MDD 仍破线） |
| 本轮通过 MDD 硬约束 | **H01_reduce_veto**：CAGR 12.6398% / MDD **−6.0145%** / Sharpe 1.2941 / Calmar **2.1078** |
| 运行时间 | `r44_notice_lab.py` **8.06 s**（含 10 条 × 3 档成本） |
| 峰值内存 | `r44_notice_lab.py` **957,268 KB**（≈0.92 GB） |
| 核心生产 LOC | **135,535**（backend/app，本轮未改） |
| 测试覆盖 | 全量 1448 passed / 9 skipped |
| 因子库因子数 | registry 762（in_panel 544），本轮未动 |
| 每条策略因子数 | 25（本轮未动策略） |
| 数据 | 公告 **1,092,235 行 / 1,927 交易日 / 8 个年度文件 / 502 种 ntype** |

## 3. 策略候选表（本轮 10 条全部重跑；R34–R43 引用前轮）

| ID | CAGR | MDD | Calmar | Sharpe | 最差 off | 换手 | C×4 | ΔC20 | vs-C20 p | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| **H01_reduce_veto** | 12.64% | **−6.01%** | **2.108** | 1.294 | 1.7991 | 31.1% | 1.029 | +0.033 | 0.5050 | 0.350 |
| H02_increase_boost | 12.97% | −6.22% | 2.090 | 1.296 | 1.9171 | 25.3% | 1.030 | +0.016 | 0.3383 | 0.351 |
| H03_pledge_veto | 12.92% | −6.69% | 1.935 | 1.212 | 1.7929 | 28.2% | 0.985 | −0.140 | 0.6892 | 0.343 |
| H04_inquiry_veto | 13.21% | −6.35% | 2.086 | 1.307 | 1.9338 | 25.7% | 1.071 | +0.011 | 0.1610 | 0.358 |
| H05_punish_veto | 13.10% | −6.44% | 2.036 | 1.259 | 1.8492 | 28.3% | 1.020 | −0.038 | 0.9502 | 0.357 |
| H06_report_pos_boost | 12.94% | −6.48% | 2.003 | 1.245 | 1.8431 | 25.0% | 1.011 | −0.072 | 0.1587 | 0.346 |
| H07_report_neg_veto | 13.15% | −6.35% | 2.076 | 1.307 | 1.9163 | 25.0% | 1.062 | +0.001 | 0.6557 | 0.355 |
| **H08_buyback_boost** | **14.01%** | −6.33% | **2.217** | 1.358 | 1.9715 | 25.5% | **1.239** | **+0.143** | 0.1345 | **0.400** |
| H09_contract_boost | 13.10% | −6.42% | 2.047 | 1.270 | 1.8558 | 26.1% | 1.028 | −0.028 | 0.9108 | 0.354 |
| H10_neg_union_veto | 11.98% | −6.52% | 1.836 | 1.184 | 1.6437 | 36.4% | 0.904 | −0.239 | 0.3960 | 0.342 |

多重比较：n_trials=10；**BH q=0.10 vs-C20 → 0/10**；vs-C00 → 10/10（**共享基础分假象，仅参考**）；
DSR max **0.400**（H08）。**样本外区间**：2025-01-01→2026-12-11，锁定未动。

## 4. 回撤硬约束对照表

| | OOS MDD | 是否 ≤ 基线 −6.0210% |
|---|---|---|
| C00 基线 | −6.0210% | — |
| C20 | −6.3483% | ✗ 破线 0.33pp |
| **H01_reduce_veto** | **−6.0145%** | **✓ 通过（十三轮首次）** |
| H08_buyback_boost | −6.33% | ✗ 破线 0.31pp（拒绝记录） |
| H02/H04/H05/H06/H07/H09 | −6.22~−6.48% | ✗ 全部拒绝 |

**逐 offset 核验（H01 vs C20）**：MDD **5/5 全部改善**（−0.10~−0.55pp）；
但 CAGR 4/5 offset 下降；Calmar 4/5 改善（offset 0 从 1.950 掉到 1.799）。
均值：CAGR **−0.503pp**、MDD **+0.334pp**、Calmar **+0.033**。
按预注册 §5 帕累托判定：CAGR 下降 0.503pp > 0.5pp 阈值 → **判「非帕累托改进（纯分散化）」**。

## 5. 非 ok 分布表

- 全部 10 条假设均正常产出（无 NaN/Inf 指标、无崩溃）。
- 成本闸未过（C×4 < 1.0）：H03（0.985）、H10（0.904）→ 记为「成本不稳健」。
  H01（1.029）、H08（1.239）过。
- 无候选池塌缩：候选/日 **536~564**（均 ≥ 50 闸门）。
- 候选池闸：全部通过。

## 6. 非有限 IC 因子清单

本轮为**事件腿实验**，不新增也**不修改**任何因子的 IC 定义。
沿用既有清单（`FACTOR_DICTIONARY` 的 `uf_acad_p_m24` 等暖机导致的空值，属已登记项，本轮无变化）。

## 7. 权威口径声明

- 本轮的**唯一主判据 = vs-C20（基础分）配对检验 + BH q=0.10**；
  vs-C00 标为 `reference_only`（R43 §8.3 已证其为共享基础分假象）。
- 基线 C00（OOS CAGR 7.9343% / MDD −6.0210% / Calmar 1.3297）**未改**。
- 10× 目标（OOS Calmar ≥ 13.30）：**未达**（最高 H08 = 2.217）。未降低目标。
- 旧口径「均价指数 15.08%」已废弃；本包所有数字均为 **close 逐标的、5-offset 均值、含成本 0.0014 往返**。

## 8. bug → 测试映射表（本轮新增 12 条）

| bug / 不变量 | 测试 | 复现命令 |
|---|---|---|
| window_any lag=1 不得含当日 | `test_window_any_lag_one_excludes_same_day` | `pytest tests/test_r44_notice.py` |
| veto 必须置 NaN（不得写 0） | `test_veto_is_nan` | 同上 |
| 无事件必须逐位等于基础分 | `test_no_event_bitwise_equal` | 同上 |
| boost 跳过 NaN | `test_boost_skips_nan` | 同上 |
| ntype 组互斥且冻结 | `test_ntype_groups_are_disjoint_and_frozen` | 同上 |
| ntype 必须精确匹配（非子串） | `test_ntype_strings_are_exact_not_substring` | 同上 |
| 关键词双向互斥 | `test_keywords_bidirectional_disjoint` | 同上 |
| 结果 JSON 结构 | `test_r44_results_structure` | 同上 |
| **I6 空事件对照 == C20** | `test_r44_empty_control_equals_c20` | 同上 |
| **主判据是 vs-C20** | `test_r44_primary_criterion_is_vs_c20` | 同上 |
| 目标未达（不得写成达标） | `test_r44_target_not_met` | 同上 |
| 预注册含必需章节 | `test_prereg_has_sections` | 同上 |

**本轮修掉的脚本 bug**：`r44_notice_lab.py` 的 `controls.C20.diag` 误用 `diag_of(c20)`
（`c20` 已被结果字典覆盖，应传 `c20_score`）→ `TypeError`；首跑写完 10 条假设后崩在写 JSON 处，
修复后重跑同样结果。fetch 侧 2 个 bug：`COLS_KEEP` 已含 `url` 又拼 `+["url"]` → pyarrow
`Duplicate column names`；以及无断点导致进程被杀后白跑 17 分钟 → 加 `_partial/` 每 50 日落盘。

## 9. 数据正确性指标

| 指标 | 值 |
|---|---|
| 公告总行数 | **1,092,235**（8 个年度文件，2019–2026） |
| 交易日覆盖 | **1,927 / 1,927 = 100%** |
| 抓取失败 / 空日 | 失败 0 / 空日 0 |
| 公告类型数 | **502 种 ntype** |
| I2：notice_date == query_date | 2021 年 147,324/147,324 完全一致 |
| 事件覆盖率 | reduce 0.424% / increase 0.133% / pledge 0.723% / inquiry 0.168% / punish 0.174% / report_pos 0.054% / report_neg 0.009% / buyback 0.711% / contract 0.465% / neg_all 1.465% |
| 窗口命中（lag1,W20） | reduce 6.94% / increase 2.24% / pledge 10.02% / inquiry 2.54% / punish 3.39% / report_pos 1.08% / report_neg 0.18% / buyback 10.31% / contract 8.12% / neg_all 19.9% |
| 数据源 | akshare 1.19.3 `stock_notice_report(symbol='全部', date=)`，免费、全历史、不采购 |

## 10. 数字自更正留痕（累计 23 处，本轮新增 2 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 22 | （v1 集中度诊断）total_contrib = **+0.0104**、49 正 1 负 | **−0.324 / 59 负 4 正**（总跌幅前 5 只占 24.3%） | 用「等权 + 无暴露 + 只累加 5 日」重算，未复刻 simulate 的 `acc/cnt` cohort 平均；已改为逐行镜像，并加 `recon_check_ok` 闸（重建 −6.348401% 逐位对上） |
| 23 | R43 归因区间日期 **2025-09-02 → 09-05** | **2025-09-01 → 09-04** | `nav` 前置 1.0 使 `nav[i] ↔ rp[i-1]` 错开一位；已修 `peak_date = d_all[pk-1]` |

（注：#21 那条「MDD 由系统性 beta 主导」已于 R43 更正为 beta 26.1% / 个股 74%。）

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **OOS 10× Calmar ≥ 13.30** | 最高 **2.217**（H08），差 11.08 | 事件腿只做风险微调（换手 25–31%），不制造 alpha | 主判据 vs-C20 0/10 通过，DSR max 0.400 | **不应把回撤硬约束换掉来追 Calmar** | 需要**新的正交 alpha 源**（当前数据层内已试：基本面/超跌/行业均值/成本三档/事件化 全部零增量） |
| **Calmar 不劣于 C20 的同时过 MDD 硬约束** | H01 过 MDD 硬约束，但 Calmar 仅 +0.033 | 减持否决是纯分散化（CAGR −0.503pp 换 MDD +0.334pp） | 5/5 offset MDD 改善、CAGR 4/5 下降 | 当前帕累托前沿：C20(2.074/−6.35%) vs H01(2.108/−6.0145%)，无一直配 | **行业权重上限**（诊断显示电子占 3 天回撤 38.7%，但「行业权重上限」从未测过；R42 只测了行业等权 demean） |
| **美元结算双基准一致性** | vs-C00 10/10 与 vs-C20 0/10 反转 | 共享基础分假象（R43 已定位） | `correction.n_sig_bh_vs_c00=10` vs `n_sig_bh_vs_c20=0` | 已按纪律只采信 vs-C20 | 保持现状：以后只有 vs 基础分能作为有效性判据 |

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：公告文本内容（只用了 `ntype` 分类，未做文本情绪/关键词深浅）。
- **未验证**：公告事件窗口 W=20 / lag=1 之外的其他窗口（预注册冻结，未扫）。
- **未验证**：事件「程度」（减持比例、金额大小）的连续度量（只做了二值 veto/boost）。
- **未验证**：行业权重上限（下一步唯一未测路径，见 §11）。
- **未验证**：2026 年之外的样本；本包 OOS = 2025-01-01→2026-12-11 单段。
- **覆盖局限**：事件覆盖极稀疏（report_neg 0.009%、report_pos 0.054%），
  H06/H07 的低命中率限制其统计功效 → 只能判「未验证（功效不足）」，**不能判「无效」**。
- `akshare 1.19.3` 仅在 `/usr/bin/python3.14` 可用（backend/.venv 无）。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel
/usr/bin/python3.14 hermes_bridge/scripts/r44_fetch_notice.py --all      # 已跑完，1,092,235 行
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r44_notice_lab.py   # 8.06 s
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r44_notice.py -q
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py   # 22/22
```
