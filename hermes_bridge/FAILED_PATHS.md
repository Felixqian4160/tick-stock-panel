# FAILED_PATHS.md —— 搜索空间耗尽图（截至 R119，2027-01-01）

> 用途：10× 目标不可达时，按 goal §4「须给上限 / 证据 / 失败路径 / 帕累托 / 新扩展路线」提供失败路径总表。
> 口径：C00 harness（rank 百分位、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）
> 基线 C00：**CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330**
> 目标 10×：**Calmar 13.297 / CAGR 80.06% / Sharpe 9.71 / MDD 不劣于 −6.02%**

## 1. 命中数

| 轮次范围 | 候选数 | 命中 10× | 最高 OOS Calmar |
|---|---:|---:|---:|
| 历史 120 条（R77 前） | 120 | 0 | — |
| R78–R89 | 8 轮 | 0 | 1.42（V2a，不显著） |
| R90–R119 | 7 轮 | 0 | 1.08（mid_quan_go_gapma） |
| **合计** | — | **0** | **1.42**（vs 目标 13.297） |

## 2. 失败路径（按类型）

### 2.1 结构性假设（R78，4 条）

| 假设 | OOS Calmar |
|---|---:|
| H1 最小方差组合 | 0.44 |
| H2 随机化选股 | 0.78 |
| H3 排名跳变（Δ20 日百分位） | 0.86 |
| H4 日历时钟暴露（月末 3 日满仓） | 0.65（CAGR 9.91% 但 MDD −15.34% 破约束） |

### 2.2 双模式 / 组合构造

| 轮次 | 假设 | 结果 |
|---|---|---|
| R79 | 双模式（趋势 / 修复） | D3 CAGR 23.54% 但 **MDD −23.25% 破约束** |
| R81 | 价值 vs ICW 组合 | V2a 1.42（t=−0.02 不显著）；其余显著为负 |

### 2.3 因子 / 数据源（R80–R119）

| 轮次 | 数据/因子 | 结果 |
|---|---|---|
| R80 | 价值/红利 4 因子（uf_val_*）入面板 | IC 正，但**单因子不是策略** |
| R87 | 跨资产 ETF 动量（6 只） | 最好 OOS Calmar 0.569 / MDD −25% |
| R88 | 主线龙头（mainline_history） | 超额 −0.69% / −1.00%，t<0.6，胜率 34% |
| R89 | 涨停板情绪（regime_history） | 闸门 0.75 / 0.92 vs C00 1.561 |
| R91–R94 | 财务 3 因子（ocf_ratio 过 IC 门槛）→ 写面板 | harness OOS Calmar **−0.31 / 0.09** |
| R104 | PEAD（业绩预告） | 3/3 未过 IC 门槛 |
| R105 | daily_basic 3 候选 | 0/3（turnover_rate_f 三段强负） |
| R106 | 低换手取反 | harness OOS Calmar **−0.29** |
| R112 | 复合分标准化（缩尾 z-score） | z3 1.21 / z1_99 1.27（< 1.33） |
| R117 | factor_values_mid 99 个 mid_* 因子 | 7/99 过 IC 门槛（BH 0 拒绝）；harness 最高 **1.08** |
| R119 | 低 beta（−uf_acad_r_beta） | OOS **−2.32%** / Calmar −0.31 |

### 2.4 已证伪的工程/方法路径（不重试）

- 显式 regime 切换与择时（滞后、追噪声）
- 因子选择 top_k 调参（样本内 +22.16pp → 样本外 −3.26pp）
- IC 加权投票变体（max / exp / signed IR 破坏校准）
- 个股层风控（止损/止盈/移动止损全伤害收益）
- 缠论 10 变体全 negative（高 ratio 是前视 88%）
- 扩池（CSI1000 −1.12%/MDD −54.6%；创业板科创板 −4.08pp）
- 尾部指数闸（2018–2026 反而伤害）
- LightGBM 二分类 / LambdaRank（样本外 lift < 1）

## 3. 结构性约束（不是努力不足）

- **纯多头 + MDD ≤15% + 年化 20% 结构冲突**：即使完美预知未来指数，全周期 MDD 仍 −22.9%
- **10× 的 Sharpe 门槛 9.71**，实测 max 1.390 → 差 7.0×
- 5 offset 无偏预期 vs 单相位：单相位数字不可信（冠军 26.15% → 5 offset 21.69%）

## 4. 尚未试的扩展路线（需用户/数据）

| 方向 | 状态 |
|---|---|
| 分钟级数据 | 本机 0 分区（Tushare 需 Pro+ 权限） |
| 另类数据 | 用户裁定不采购 |
| 行业中性化 | 缺行业 PIT 列（out_date 全 null） |
| 合法做空 / 对冲 | 用户无期货账户；纯多头约束 |
| 跨资产 | R87 已试失败（ETF 动量） |

## 5. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r117_mid_factor_scan.py
../backend/.venv/bin/python scripts/r119_low_beta.py
../backend/.venv/bin/python scripts/r112_eval.py --score _score_icw_w20_z3.npy
```
