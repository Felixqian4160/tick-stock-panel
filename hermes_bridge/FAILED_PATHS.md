# FAILED_PATHS.md —— 搜索空间耗尽图（截至 R140，2027-01-01）

> 用途：10× 目标不可达时，按 goal §4「须给上限 / 证据 / 失败路径 / 帕累托 / 新扩展路线」提供失败路径总表。
> 口径：C00 harness（rank 百分位、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）
> 基线 C00：**CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330**
> 目标 10×：**Calmar 13.297 / CAGR 80.06% / Sharpe 9.71 / MDD 不劣于 −6.02%**

## 1. 命中数

| 轮次范围 | 候选数 | 命中 10× | 最高 OOS Calmar |
|---|---:|---:|---:|
| 历史 120 条（R77 前） | 120 | 0 | — |
| R78–R89 | 8 轮 | 0 | 1.42（V2a，不显著） |
| R90–R121 | 9 轮 | 0 | 1.08（mid_quan_go_gapma / R121 混合同值） |
| R128–R133 公式组合（600 生成 / 63 过 IC / 2 过 v2 上尾门槛） | 600 | 0 | 0.83（公式组合最高） |
| R142 打分覆盖（放宽全部因子非空 → 覆盖 43→44 几乎不变） | 1 | 0 | 1.31（vs 基线 1.33） |
| R144 带符号 IC 权重（|IC| → signed IC） | 1 | 0 | 0.32（vs 基线 1.33） |
| R145 执行口径（T+1 开盘）→ **安慰剂否证**（shift0/shift2 同向改善 1.37/1.55） | 1 | 0 | 1.46（被否证） |
| R149 IC 时序加权（等权 → 指数衰减 hl=20） | 1 | 0 | 1.10（vs 基线 1.33） |
| R151 暴露轴（无闸门/放宽/单闸门/回撤止损） | 4 | 0 | 0.82（无闸门最高 CAGR 19.52%） |
| R152 因子池扩容（248 → 539 = 440 uf_ + 99 mid_） | 1 | 0 | 1.28（vs 基线 1.33） |
| R153 打分平滑（5 日滚动均值） | 1 | 0 | 1.23（vs 基线 1.33） |
| R154 排序方向取反（-score） | 1 | 0 | 0.26（vs 基线 1.33）→ **方向正确（买高分有效）** |
| R155 无闸门 + 更大持仓分散（M100/M150） | 2 | 0 | 0.82（MDD 从 −24.1% 降到 −18.3%，但 CAGR 同降） |
| R156 波动率目标暴露（vt 20/15/10） | 3 | 0 | 0.67（calmar 0.55–0.67，纯风险标量） |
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

### 2.3 因子 / 数据源（R80–R121）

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
| R121 | mid 因子 × 基线复合分混合（0.5/0.5、0.7/0.3） | Calmar 1.09 / 1.08（<1.33），IS 为负 → 同路径 2 次失败 → **mid 方向停路径** |

### 2.4 已证伪的工程/方法路径（不重试）

- 显式 regime 切换与择时（滞后、追噪声）
- 因子选择 top_k 调参（样本内 +22.16pp → 样本外 −3.26pp）
- IC 加权投票变体（max / exp / signed IR 破坏校准）
- 个股层风控（止损/止盈/移动止损全伤害收益）
- 缠论 10 变体全 negative（高 ratio 是前视 88%）
- 扩池（CSI1000 −1.12%/MDD −54.6%；创业板科创板 −4.08pp）
- 尾部指数闸（2018–2026 反而伤害）
- LightGBM 二分类 / LambdaRank（样本外 lift < 1）


### 2.5 公式组合空间（§5.5，R128–R133 → **N① 停路径**）

| 项 | 值 |
|---|---:|
| 生成（三批，种子 20270101/02/03） | 600 |
| 过三窗口 IC 门槛 | 63 |
| 过 v2 上尾超额门槛（excess>0 且 t>2） | 2 |
| **过 harness（OOS Calmar > 1.33 且 MDD 不劣于 −6.02%）** | **0**（最高 0.83 / 0.22） |
| 接受 | 0 |
| 累计假阳性期望（0.05×600） | 30 |

- 预注册：`PREREG_FORMULA_EXPLORATION.md`（v1）+ `PREREG_FORMULA_EXPLORATION_v2.md`（新增上尾超额判据）
- 诊断（R131/R132）：63 条过 IC 门槛公式与 C00 基线分相关中位 **−0.61**（非重复）；基线候选池 124 只/日（2026）vs 公式 796 只/日；
  上尾超额仅 **7/63 为正**（中位 −0.25pp）→ **三窗口 IC 门槛对策略层是弱筛选**（IC 来自中/下段）
- **同路径 3 次失败 → N① 停路径**（R141，主代理自主裁定；接受硬上限未放宽、预算 600/2500）

### 2.6 当前边界下的诚实记录（N①）

> 当前所有合法路径已尝试，全部路径级失败；所有数据边界不可放宽；当前边界下 10× 可达上限 = R86 推导
> （Sharpe 需 9.71，实测 max 1.390，差 7.0×）；新突破须至少满足之一：采购新数据 / 改 TSP 后端 / 放宽纯多头约束。
> **继续在当前边界内做路径级探索，同时如实记录上限。**

- 不写「已证明绝对不可达」；不写「收口/暂停」
- K① 已定：不能放开（分钟级 / 行业 PIT 列 / 跨市场 / 另类数据四条边界全部不可选）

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

### 4.1 已试过、不得重复的边界内单变量（供后续复核用）

| 轴 | 已试 | 结论 |
|---|---|---|
| 候选池定义 | R41 FULLU 全宇宙 / u300 / u500 / u150 | IS 否决或劣于基线 |
| 打分权重符号 | R144 signed IC vs `|IC|` | 0.32（劣于 1.33） |
| 打分标准化 | R112 缩尾 z-score（z3/z1_99） | 1.21 / 1.27（劣） |
| 打分覆盖 | R142 放宽「全部因子非空」(≥50%) | 覆盖 43→44，1.31（劣） |
| 执行口径 | R145 T+1 开盘 + 安慰剂 shift0/shift2 | 三者同向改善 → 度量假象，否证 |
| K/L/w 参数 | R5 网格（K∈{10,15,25,40}、L 扫描、w20/60/120/250） | K25 L120 m50 hold20 最优 |
| 持有期 / m_pos / offset | R5–R8 扫描 | hold 20、m 50 为平台值 |
| 暴露闸门 | R6 阈值扫描 / 三档暴露形状 | IS 否决 |
| 因子池 | panel_w20 248 因子 / out/_score_* 各变体（ens4/eq_all/icw_small/ext/w120/L 变体） | 均不高过基线 |

## 5. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r117_mid_factor_scan.py
../backend/.venv/bin/python scripts/r119_low_beta.py
../backend/.venv/bin/python scripts/r112_eval.py --score _score_icw_w20_z3.npy
```

## 6. 策略工厂批次 1（gen_strategy batch1，2027-01-02）

| 候选 | 轴 / 参数 | IS CAGR / MDD / Calmar | OOS CAGR / MDD / Calmar / Sharpe | OOS 日复利 | 原因 |
|---|---|---|---|---|---|
| b1_gate_relax | exposure 闸门放宽：breadth 阶梯 (0.65, 0.20) → (0.55, 0.10)，mom60 阶梯不变 | 5.85% / −11.46% / 0.510 | 15.30% / −6.35% / 2.422 / 1.363 | 0.0588% | A 套失败：Calmar 2.422 > 1.33 但 MDD −6.35% 劣于 −6.02% 硬约束；B 套失败：日复利 0.0588% < 1%（差 17.0×）；BH-FDR q=0.10 n=4 不显著（vs 基线 p=0.0592 > 0.025）；三窗口 IC 门槛 pass（train +0.4168 / oos +0.2233 / holdout +0.2229） |
| b1_hold_5 | hold 20 → 5（m_pos=50 / mode=invvol / 双闸门阶梯不变） | −3.61% / −28.56% / −0.126 | 1.83% / −7.55% / 0.246 / 0.263 | 0.0075% | A 套失败：Calmar 0.246 < 1.33 且 MDD −7.55% 劣于 −6.02%；B 套失败：日复利 0.0075% < 1%（差 133.8×，250 日 1.019×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负）；BH-FDR q=0.10 n=107 显著但为**负向**（vs 基线 p=2.73e−08，DSR 0.001） |
| b1_hold_10 | hold 20 → 10（m_pos=50 / mode=invvol / 双闸门阶梯不变） | −0.19% / −18.18% / −0.010 | 5.76% / −5.56% / 1.036 / 0.730 | 0.0232% | A 套失败：Calmar 1.036 < 1.33（MDD −5.56% 虽优于 −6.02%，Calmar 不达标）；B 套失败：日复利 0.0232% < 1%（差 43.2×，250 日 1.060×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负；score 不变，与 b1_hold_5 同）；BH-FDR q=0.10 n=107 不显著（vs 基线 p=0.0157 > 0.000935） |
| b1_m_pos_100 | m_pos 50 → 100（hold=20 / mode=invvol / 双闸门阶梯不变） | 2.33% / −12.69% / 0.184 | 3.98% / −4.72% / 0.844 / 0.631 | 0.0161% | A 套失败：Calmar 0.844 < 1.33（MDD −4.72% 虽优于 −6.02%，Calmar 不达标）；B 套失败：日复利 0.0161% < 1%（差 62.0×，250 日 1.041×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负；score 不变，与 b1_hold_5 同）；BH-FDR q=0.10 n=107 不显著（vs 基线 p=0.0738 > 0.000935） |

> 复现：`../backend/.venv/bin/python scripts/b1_eval.py --axis gate --value 0.55,0.10 --n 4`（产物 `out/b1_gate_0.55_0.10.json`，out/ gitignored）。基线同 harness：OOS 7.93% / −6.02% / 1.330。
> 复现（本卡）：`../backend/.venv/bin/python scripts/b1_eval.py --axis hold --value 5 --n 107` → `out/b1_hold_5.json`；另有独立实现 `scripts/r160_batch1_2_hold5.py`（三窗口 IC 与 b1_eval 逐位一致：−0.04626 / −0.02630 / −0.09824）→ `out/r160_batch1_2_hold5.json`。
> **IC 度量修复（2026-01-02，本卡顺带修）**：`scripts/b1_eval.py::fwd_return` 把缺失收益写成 `x = np.where(ok, block, 1.0)`，缺值格乘进因子 1（而非 1+0），使混合缺值列的 fwd 被污染成常数 −1.0（实测 `fwd[500]` 全为 −1.0），rank IC 退化成常数 → 三窗口 IC 门槛**假通过**（train +0.4168 / holdout +0.2229 / ic_pos 99.4%）。已改为 `1.0 + block`。修复后 C00 基线分的真实三窗口 IC 为 train −0.0463 / oos −0.0263 / holdout −0.0982 → **pass=False**（三段全负）。上表 b1_gate_relax 行的 IC 数字为修复前产物，应按此更正为 pass=False（其 harness 指标不受影响）。
> 复现（b1_hold_10，本卡）：`../backend/.venv/bin/python scripts/b1_eval.py --axis hold --value 10 --n 107` → `out/b1_hold_10.json`（IS −0.19% / −18.18% / −0.010；OOS 5.76% / −5.56% / 1.036 / Sharpe 0.730；日复利 0.0232% 差 43.2×；IC 三段 −0.0463 / −0.0263 / −0.0982 → pass=False；vs 基线 p=0.0157，BH q=0.10 n=107 门槛 0.000935 → 不显著）。独立复核（polars/numpy 重算 fwd20 横截面 Spearman）与 b1_eval 逐位一致。

### 6.1a 批次2 卡1（breadth 0.55/0.15，b2_br_0.55_0.15）

| 候选 | 轴 / 参数 | IS CAGR / MDD / Calmar | OOS CAGR / MDD / Calmar / Sharpe | OOS 日复利 | 原因 |
|---|---|---|---|---|---|
| b2_br_0.55_0.15 | breadth 阶梯 (0.55, 0.15)，mom60 阶梯 (0.00, −0.10) 不变；其余同 C00 | 5.85% / −11.46% / 0.510 | 15.30% / −6.35% / 2.422 / 1.363 | 0.0588% | A 套失败：Calmar 2.422 > 1.33 但 MDD −6.35% 劣于 −6.02%（差 0.33pp）；B 套失败：日复利 0.0588% < 1%（差 17.0×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，score 同 C00，三段全负）；BH-FDR q=0.10 n=108 不显著（vs 基线 p=0.0592 > 0.000926）；**退化发现**：breadth 实测范围 [0.289, 0.780]，(0.10,0.20) 区间 0 天 → mid 取 0.05/0.10/0.15 在暴露矩阵上逐位相同，本候选与 b1_gate_relax (0.55,0.10) 逐位相等（exposure diff 0 天） |
| b2_br_0.50_0.10 | breadth 阶梯 (0.55, 0.10) → (0.50, 0.10)，mom60 阶梯不变（单变量） | 8.72% / −13.75% / 0.634 | 11.34% / −14.35% / 0.805 / 0.857 | 0.0444% | A 套失败：Calmar 0.805 < 1.33 且 MDD −14.35% 劣于 −6.02%；B 套失败：日复利 0.0444% < 1%（差 22.5×，250 日 1.117×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负）；BH-FDR q=0.10 n=111 不显著（vs 基线 p=0.5036 > 0.000901）；exposure_mean 0.459 |

> 复现（batch2-1，本卡）：`../backend/.venv/bin/python scripts/b1_eval.py --axis gate --value 0.55,0.15 --n 108` → `out/b1_gate_0.55_0.15.json`；另有直接 `run_candidate` 独立跑 `out/b2_br_0.55_0.15.json`（与 b1_gate_0.55_0.10.json 的 is/oos 四项指标逐位相等）。**预注册空间提示（供后续批次）**：breadth 阶梯的 mid 轴在 0.05–0.20 区间完全退化（该区间无任何交易日落入），有效自由度只有 hi（0.50 vs 0.55）；mom60 阶梯的阈值轴非退化（mom60 有负值）。
> 复现（batch2-2，本卡）：`../backend/.venv/bin/python scripts/b2_eval.py --axis breadth --value 0.50,0.10 --n 111` → `out/b2_breadth_0.50_0.10.json`（基线同 harness OOS 7.93% / −6.02% / 1.330；本候选 exposure_mean 0.459 vs b1_gate_relax 放宽后反而 MDD 恶化 −6.35%→−14.35%）。

### 6.1 策略工厂批次 2（gen_strategy batch2，2027-01-02）

| 候选 | 轴 / 参数 | IS CAGR / MDD / Calmar | OOS CAGR / MDD / Calmar / Sharpe | OOS 日复利 | 原因 |
|---|---|---|---|---|---|
| b2_br_0.55_0.05 | breadth 阶梯 (0.55, 0.10) → (0.55, 0.05)，mom60 阶梯不变 | 5.85% / −11.46% / 0.510 | 15.30% / −6.35% / 2.422 / 1.363 | 0.0588% | A 套失败：Calmar 2.422 > 1.33 但 MDD −6.35% 劣于 −6.02% 硬约束；B 套失败：日复利 0.0588% < 1%（差 17.00×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负）；BH-FDR q=0.10 n=111 不显著（vs 基线 p=0.0592 > 0.000901）；**退化点**：breadth 全期取值 [0.2888, 0.7801]，mid=0.05 与 0.10 从未被触发（差 0 交易日，exposure 逐位相同于 b1_gate_relax）→ 该点不构成新信息，breadth mid 轴在 (0.05, 0.10) 区间无分辨力 |
| b2_mom_-0.05_-0.10 | mom60 阶梯 (0.00, −0.10) → (−0.05, −0.10)，breadth 阶梯 (0.55, 0.10) 不变（单变量） | 5.82% / −11.60% / 0.501 | 15.30% / −6.35% / 2.422 / 1.363 | 0.0588% | A 套失败：Calmar 2.422 > 1.33 但 MDD −6.35% 劣于 −6.02%（差 0.33pp）；B 套失败：日复利 0.0588% < 1%（差 17.00×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，score 同 C00，三段全负）；BH-FDR q=0.10 n=111 不显著（vs 基线 p=0.0592 > 0.000901）；**几乎退化**：mom60 阶梯在 min(breadth, mom60) 下只改变 2 个交易日暴露（317 天 mom60 档位变化中 315 天 breadth 已钳在 0.3），exposure_mean 0.3977 vs b1_gate_relax 0.3970，OOS 指标逐位相等 |
| b2_mom_0.00_-0.05 | mom60 阶梯 (0.00, −0.10) → (0.00, −0.05)，breadth 阶梯 (0.55, 0.10) 不变（单变量，补充点） | 4.45% / −11.77% / 0.378 | 15.37% / −6.35% / 2.434 / 1.372 | 0.0591% | A 套失败：Calmar 2.434 > 1.33 但 MDD −6.35% 仍劣于 −6.02%；B 套失败：日复利 0.0591% < 1%（差 16.92×）；**三窗口 IC 门槛 pass=False**（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负）；BH-FDR q=0.10 n=111 不显著（vs 基线 p=0.0588 > 0.000901）；exposure_mean 0.358（vs 0.3970）；IS CAGR 4.45% 低于 b1_gate_relax 的 5.85% |

> 复现：`../backend/.venv/bin/python scripts/b2_eval.py --axis breadth --value 0.55,0.05 --n 111` → `out/b2_breadth_0.55_0.05.json`（out/ gitignored）。基线同 harness：OOS 7.93% / −6.02% / 1.330。等价性核验：`causal_ladder(breadth,0.55,0.10)` 与 `(0.55,0.05)` 逐日 exposure 差 0 天。

> 复现（batch2-4，本卡）：`../backend/.venv/bin/python scripts/b2_eval.py --axis mom --value -0.05,-0.10 --n 111` → `out/b2_mom_-0.05_-0.10.json`；补充点 `--value 0.00,-0.05 --n 111` → `out/b2_mom_0.00_-0.05.json`；对照 `--value 0.00,-0.10`（= b1_gate_relax）复现逐位相同 15.30% / −6.35% / 2.422。基线同 harness：OOS 7.93% / −6.02% / 1.330。

### 6.2 策略工厂批次 3（gen_strategy batch3，机制轴，2027-01-02）

| 候选 | 轴 / 参数 | IS CAGR / MDD / Calmar | OOS CAGR / MDD / Calmar / Sharpe | OOS 日复利 | 原因 |
|---|---|---|---|---|---|
| b3_M1_score_weight | **机制 M1 分数加权**：`score' = score × gate_t`（gate = C00 双闸门阶梯 0/0.3/1，因果滞后 1 日；gate=0 日 score 置 NaN 不选股），暴露恒 1.0；gate 阶梯/K/L/成本/universe 全部不动 | 9.38% / −36.86% / 0.274 | 21.73% / −14.72% / 1.524 / 1.017 | 0.0813% | A 套失败：Calmar 1.524 > 1.33 但 **OOS MDD −14.72% 劣于 −6.02%（差 8.70pp）**；B 套失败：日复利 0.0813% < 1%（差 12.30×）；三窗口 IC 门槛 pass=False（M1 score'：train −0.0640 / oos −0.0197 / holdout −0.0951，三段全负）；BH-FDR q=0.10 n=111 不显著（vs 基线 p=0.1794 > 0.000901）；**逐 offset 不稳**：OOS CAGR 16.34%~31.78%、MDD −13.21%~−18.36%、Calmar 0.890~2.348（仅 o1 的 Calmar 过 1.33 且 MDD 仍破线）；IS MDD −36.86% 远差于基线 −13.13% |
| b3_M2_ddstop_8 | **机制 M2 分级止损**：组合回撤（实际止损后 NAV 相对滚动高点，因果滞后 1 日）> 8% 时暴露 ×0.5，恢复创新高回 1.0；gate 阶梯 (0.65,0.20)/(0.00,−0.10)、K/L/成本/universe 全部不动 | 1.69% / −11.72% / 0.144 | 7.16% / −6.02% / 1.200 / 0.869 | 0.0286% | A 套失败：Calmar 1.200 < 1.33（MDD −6.02% 与基线持平）；B 套失败：日复利 0.0286% < 1%（差 34.98×）；**三窗口 IC 门槛 pass=False**（score 未改，同 C00：−0.0463 / −0.0263 / −0.0982）；BH-FDR q=0.10 n=112 不显著（vs 基线 p=0.0068 > 0.000893，且方向为负）；**纯风险标量**：IS MDD −13.13%→−11.72%（改善 1.41pp）但 IS CAGR 2.57%→1.69%、OOS CAGR 7.93%→7.16%，两段 Calmar 同降（IS 0.196→0.144 / OOS 1.330→1.200）；止损触发 IS 823 / OOS 53 offset-日（o2 相位 OOS 0 天触发）；**OOS MDD 逐位未变 −6.02%**（阈值 8% 高于 OOS 实际回撤）；逐 offset OOS Calmar 0.954~1.461 全部 < 1.33 |
| b3_M2_ddstop_10 | **机制 M2 分级止损 X=10%**：组合回撤 > 10%（**滞后 1 日**，用实际止损后 NAV 的峰谷）→ 暴露 ×0.5，回撤归零即回 1.0；base_exposure 仍为 C00 双闸门，其余（score/hold/m_pos/mode/成本/universe/K/L/gate 阶梯）全不动 | 2.08% / −12.33% / 0.170 | 7.93% / −6.02% / 1.330 / 0.949 | 0.0316% | A 套失败：Calmar 1.330 不 > 1.33（与 C00 基线 **逐位相同**），MDD −6.02% 恰在线上；B 套失败：日复利 0.0316% < 1%（差 31.69×）；三窗口 IC 门槛 pass=False（score 未改，train −0.0463 / oos −0.0263 / holdout −0.0982）；BH-FDR q=0.10 n=115 不显著（vs 基线 p=1.0000）；**OOS 触发 0 天**（5 offset 基线路径 OOS 最深回撤仅 −5.58%~−6.58%，从未达 −10%）→ OOS 段与基线逐位相同，机制只在 IS 生效且**变差**（IS CAGR 2.57%→2.08%、IS Calmar 0.196→0.170、IS 触发 322 天）|

| b3_M3_demean | **机制 M3 分数正交化**：横截面内 `score' = score − mean(score)`（仅对有限值求均值，NaN 保持 NaN）后取 top-K；暴露仍为 C00 双闸门，hold/m_pos/mode/成本/universe/K/L/gate 阶梯全不动 | 2.57% / −13.13% / 0.196 | 7.93% / −6.02% / 1.330 / 0.949 | 0.0316% | A 套失败：Calmar 1.330 不 > 1.33（差 0.0003）、MDD −6.02% 恰在线上；B 套失败：日复利 0.0316% < 1%（差 31.69×）；三窗口 IC 门槛 pass=False（train −0.0463 / oos −0.0263 / holdout −0.0982，三段全负）；BH-FDR q=0.10 n=115 不显著（vs 基线 p=1.0000）；**数学退化**：逐日整行减一个常数不改变横截面排序（且 mode=invvol 不按分数加权）→ 与 C00 基线**逐位相同**（1656/1656 个有分数日 top-50 集合完全一致、日收益 max|Δ|=0.00e+00、0 天有差）→ 该机制在 harness 下是 no-op，不构成新信息（真正的「正交化」需对风险因子如 size/vol 回归取残差，属未预注册的新轴，本卡未跑） |

> 复现（batch3-4，本卡）：`../backend/.venv/bin/python scripts/b3_eval_m3.py --n 115` → `out/b3_m3_demean.json`（out/ gitignored）。退化性核验：1656/1656 日 top-50 集合相同、IS+OOS 日收益差 max|Δ|=0、vs 基线 p=1.0000。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。

> 复现（batch3-1，本卡）：`../backend/.venv/bin/python scripts/b3_eval.py --axis m1 --n 111` → `out/b3_m1.json`（out/ gitignored）。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。gate 档位分布：0 → 203 天、0.3 → 1672 天、1 → 52 天（1927 日）。实现要点：gate=0 日必须置 NaN（不能写 score×0=0，那会让全体同分、argmax 退化成按代码顺序取前 50 = 静默回退选股）。
> 复现（batch3-3，本卡）：`../backend/.venv/bin/python scripts/b3_m2_ddstop10.py --dd-stop 0.10 --n 115` → `out/b3_m2_ddstop_10.json`；诊断扫描（X∈{6,8,10,12,15}%，仅上下文非候选）→ `out/b3_m2_ddstop_scan.json`。等价性校验：`dd_stop=inf` 与 `r29_candidates.simulate` 逐位相等（max|Δ|=0.00e+00）；注意 harness 入场成本 `COST_RATE` 收在乘 exposure **之前**（不随暴露缩放），照抄该口径才能逐位对齐。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。
> 复现（batch3-2，本卡）：`../backend/.venv/bin/python scripts/b3_m2_eval.py --dd-stop 0.08 --n 112` → `out/b3_m2_ddstop_8.json`（out/ gitignored）。等价性校验：`dd_stop=inf` 与 `r29_candidates.simulate(base_exp)` 5 个 offset 全部逐位相等（max|Δ|=0.00e+00）；与 batch3-3 的独立扫描（`out/b3_m2_ddstop_scan.json` 的 dd_stop=0.08 行）交叉一致（IS 1.69% / −11.72%、OOS 7.16% / −6.02% / 1.200、触发 823/53、exposure_mean 0.2748 逐位相同）。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。


### 6.3 策略工厂批次 4（gen_strategy batch4，单变量轴，2027-01-02）

| 候选 | 轴 / 参数 | IS CAGR / MDD / Calmar | OOS CAGR / MDD / Calmar / Sharpe | OOS 日复利 | 原因 |
|---|---|---|---|---|---|
| b4_N1_resid | **N1 风险因子残差化**：逐日横截面 OLS `score ~ 1 + log_float_mv + vol60` 取**真残差**后按残差排序取 top(m_pos)；暴露/gate 阶梯/hold/m_pos/mode/成本/universe/K/L 全部不动（card `t_898b5bd0`） | 2.52% / −12.60% / 0.200 | 5.94% / −6.36% / 0.933 / 0.795 | 0.0238% | A 套失败：Calmar 0.933 < 1.33 且 OOS MDD −6.36% 劣于 −6.02%（双项不过）；B 套失败：日复利 0.0238% < 1%（差 41.93×，250 日 1.061×）；**三窗口 IC 门槛 pass=False**（train −0.0183 / oos +0.0020 / holdout −0.0229，不满足三段同号为正）；BH-FDR q=0.10 n=119 不显著（vs 基线 p=0.0995 > 0.000840）；**非退化**：残差化真改变排序（top-50 集合 927/1656 日一致、729 日变、1046 日收益有差、`max\|Δ\|=6.24e-3`）→ 与 M3 的 no-op 不同，N1 是有效机制但**降低收益**（OOS CAGR 7.93%→5.94%、IS MDD −13.13%→−12.60% 轻微改善，Calmar 双段基本持平：IS 0.196→0.200 / OOS 1.330→0.933）；**回归诊断**：1656 日回归、每截面中位 46 只（min 25）、R² 中位 0.354、vol 系数 +12.70 且 \|t\|>2 占 87.3%（score 强载波动的，score-vol 秩相关 0.536）、log_float_mv 系数 −0.051 且 \|t\|>2 仅 16.1%（weight 在 0.128）；残差 vs 两回归量秩相关降至 0.055/0.072（≈正交）；**逐 offset 不稳**：OOS Calmar 0.808/1.248/0.892/0.871/0.844，仅 o1 过 1.33 但 MDD −6.57% 破线 |

> 复现（batch4-1，本卡）：`../backend/.venv/bin/python scripts/b4_eval_n1.py --n 119` → `out/b4_n1_resid.json`（out/ gitignored）。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。残差化实现 `scripts/b4_eval_n1.py::residualize()`（逐日 `np.linalg.lstsq` 三列设计阵，样本 <5 的截面保持 NaN）；逐 offset：IS 2.51/2.64/2.63/2.47/2.35%，OOS 5.47/8.19/5.57/5.43/5.04%；正交性独立核验：残差 vs log_float_mv 平均 \|秩相关\| 0.055、vs vol60 0.072（原始 score 为 0.128 / 0.536）。**结论**：把 score 里「高波动」那一半信号正交掉之后收益明显变差 → score 的 alpha 有相当部分来自 vol 暴露（清洗掉 vol 后从 1.330 掉到 0.933），不是噪声。
| b4_N3_k50_l60 | **N3 K/L 交互 · K=50 L=60**：`build_score.py --window 20 --k 50 --l 60 --universe 150` 新建 score 后同 C00 harness（暴露/gate 阶梯/hold=20/m_pos=50/mode=invvol/universe=150/成本 0.0014/5 offset 全不动；card `t_cfddc8f1`） | 2.42% / −13.37% / 0.181 | 6.53% / −6.52% / 1.000 / 0.807 | 0.0261% | **A/B 两套均失败**：A 套 OOS Calmar 1.000 < 1.33 且 MDD −6.52% 劣于 −6.02%（双项不过）；B 套日复利 0.0261% < 1%（差 38.25×）。**退化校验非 no-op**：top-50 集合 850/1656 日相同、806 日变、日收益 `max\|Δ\|=3.561e-3`、1082 天有差。**三窗口 IC 门槛 pass=False**（train −0.0500 / oos −0.0377 / holdout −0.0904，三段全负）；BH-FDR q=0.10 n=119 不显著（vs 基线 p=0.0689 > 0.000840）。**逐 offset 全不过**：OOS Calmar 0.826/1.278/1.037/0.964/0.898，MDD −7.07/−6.87/−6.37/−6.28/−5.99%，CAGR 5.84/8.78/6.60/6.06/5.37%——5/5 相位 Calmar < 1.33，仅 o4 MDD 未破线。**同代际对照**（`_score_icw_w20_i19fix.npy` K25 L120 重建：OOS 7.83%/−6.02%/1.312）：K50L60 比对照 CAGR −1.30pp、MDD −0.50pp、Calmar −0.312（vs 对照 p=0.0905）→ **K=50 且 L=60 双方向均劣于 C00 的 K=25 L=120**（与 batch4-3 的 L=250 主效应结论一致：短 L 是负向，K=50 亦负向）。**与 R29 C10_L40 同向**（L=40 9.23% 代际下 6.66%/−6.15%/1.077）。**结论**：K=50 L=60 失败，确认 L=250 平台与 L=60 断崖（L≥120 平台：batch4-3 2×2 中 K25L250 1.519、K10L250 1.593，L=60 全部 ≤1.32） |
| b4_N2_mode_riskscore | **N2 换 mode（riskscore）**：`simulate` 权重从 `w∝1/vol`（invvol 基线）→ `w∝max(score,1e-6)/vol`；score 排序/暴露/gate 阶梯/hold/m_pos/成本/universe/K/L 全部不动（card `t_e836ad60`） | 1.39% / −24.31% / 0.057 | 13.67% / −6.52% / 2.095 / 1.317 | 0.0530% | A 套失败：Calmar 2.095 > 1.33 但 **OOS MDD −6.52% 劣于 −6.02%（差 0.50pp）**；B 套失败：日复利 0.0530% < 1%（差 18.88×）；**三窗口 IC 门槛 pass=False**（score 未改，同 C00：−0.0463 / −0.0263 / −0.0982，三段全负）；BH-FDR q=0.10 n=119 不显著（vs 基线 p=0.0105 > 0.000840；**注意 R29 当时 n=12 曾判 ✓ 显著，累计 n 涨到 119 后不显著**）；**非退化**：score 排序未改 → top-50 集合 100% 同，仅权重变（日收益 max\|Δ\|=1.474e-02、1525 天有差）；**IS 崩**：IS MDD −13.13%→−24.31%、IS Calmar 0.196→0.057（OOS 好而 IS 最差，与 R29 报告 §4 的「IS/OOS 严重背离」一致）；逐 offset OOS Calmar 2.021~2.307 全过 1.33，但 MDD −5.97%~−6.98% 仅 o2（−5.97%）不劣于基线；**与 R29 C03_riskscore_weight 逐位相同**（13.67% / −6.52% / 2.095，旧口径下已评估过） |

> 复现（batch4-2，本卡）：`../backend/.venv/bin/python scripts/b4_eval_n2.py --mode riskscore --n 119` → `out/b4_n2_mode_riskscore.json`；`--mode equal --n 119` → `out/b4_n2_mode_equal.json`（out/ gitignored）。脚本 `scripts/b4_eval_n2.py`（riskscore / equal 共用，含退化核验 + 权重诊断 + 逐 offset 明细）。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。逐 offset：riskscore OOS CAGR 14.11/15.40/12.13/13.42/13.30%、MDD −6.98/−6.67/−5.97/−6.45/−6.54%；equal OOS CAGR 10.29/9.37/9.81/8.94/8.23%、MDD −5.48/−5.65/−5.54/−5.87/−6.22%。权重诊断（top-50 内候选 vs invvol）：riskscore 权重秩相关中位 −0.057（几乎无关）、最大单权重中位 0.1064、有效标的数中位 15.3/50、Gini 中位 0.685；equal 权重秩相关中位 0.508、最大单权重中位 0.0217、有效标的数中位 46.0/50、Gini 中位 0.000（等权完全去掉逆波动结构）。**N2 结论**：riskscore 把 IS 回撤翻倍（−13.13%→−24.31%）换 OOS 收益 +5.7pp 但 MDD 破线且 IS 否决 → FAILED。**equal 字面通过 A 套**（OOS Calmar 1.629 > 1.33 且 MDD −5.75% 不劣于 −6.02%，5 offset 均值）→ 已写入 `out/best_pool.json`（附告警：与 R29 C02_equal_weight 逐位相同、BH-FDR 不显著 p=0.1009、IC 门槛 pass=False、o4 相位 Calmar 1.323/MDD −6.22% 破线、IS MDD −14.39% 劣于基线）。另注：equal 的 OOS 提升仅 +1.40pp CAGR，是弱改进而非 10× 突破。

> 复现（batch4-3，本卡 `t_8a78bcb8`，N3 K/L 交互 · K=10 L=250）：`../backend/.venv/bin/python scripts/build_score.py --window 20 --k 10 --l 250 --universe 150 --out _score_icw_w20_k10_L250.npy` → `../backend/.venv/bin/python scripts/b4_eval_n3.py --k 10 --l 250 --n 119` → `out/b4_n3_k10_l250.json`（out/ gitignored；score 构建 32 s，可复现：重跑逐位一致）。**b4_N3_k10_l250 字面通过 A 套**（OOS Calmar 1.593 > 1.33 且 MDD −5.68% 不劣于 −6.02%，5 offset 均值）→ 已写入 `out/best_pool.json`；**5/5 相位同时过**（OOS Calmar 1.652/1.937/1.461/1.441/1.476，MDD −5.71/−5.69/−5.40/−5.81/−5.79%，全部 ≥ −6.02%）。**退化校验**：非 no-op（top-50 集合 852/1656 日相同、804 日变；日收益 `max|Δ|=4.041e-3`、1090 天有差）。**告警**：三窗口 IC 门槛 pass=False（train −0.0466 / oos −0.0117 / holdout −0.0920，三段全负，同 C00 基线 −0.0463/−0.0263/−0.0982）；BH-FDR q=0.10 n=119 不显著（vs 基线 p=0.1223 > 0.000840）；IS 略劣于基线（2.44% / −13.54% / 0.180 vs 2.57% / −13.13% / 0.196）；OOS 日复利 0.0358%（距 1% 差 27.93×）。**同代际对照**（当前 build_score 代码重建 K25 L120 = `_score_icw_w20_i19fix.npy`：OOS 7.83% / −6.02% / 1.312，vs 基线 7.93% / −6.02% / 1.330 → 代码代际差 −0.10pp）：K10L250 vs 同代际 K25L120 = +1.22pp CAGR、MDD 改善 0.34pp、Calmar +0.281（vs 对照 p=0.0888）；同代际 2×2（K25L120 7.83%/−6.02%/1.312；K10L120 7.89%/−5.57%/1.418；K25L250 9.10%/−5.99%/1.519；K10L250 9.05%/−5.68%/1.593）显示 **L=250 是主效应、K=10 贡献小**（交互 −0.032 Calmar）。**与 R29 C09（IC 窗 L=250，旧代际 K25 L250 = 9.23% / −5.99% / 1.541）相关**：L=250 轴已评估过，K=10 为新组合。**结论**：弱改进（+1.12pp CAGR vs 基线），非 10× 突破。

> 复现（batch4-4，本卡 `t_cfddc8f1`，N3 K/L 交互 · K=50 L=60）：`../backend/.venv/bin/python scripts/build_score.py --window 20 --k 50 --l 60 --universe 150 --out _score_icw_w20_k50_L60.npy` → `../backend/.venv/bin/python scripts/b4_eval_n3.py --k 50 --l 60 --n 119` → `out/b4_n3_k50_l60.json`（out/ gitignored；score meta：1676/1927 日有分数、首个有分日 2020-01-13、score_finite_frac 0.0408、1678 日 IC 有效）。基线同 harness：IS 2.57% / −13.13% / 0.196；OOS 7.93% / −6.02% / 1.330。逐 offset IS CAGR 2.49/2.51/2.45/2.27/2.38%（MDD −13.87/−13.59/−12.98/−13.64/−12.79%），OOS CAGR 5.84/8.78/6.60/6.06/5.37%。**结论**：K=50 L=60 全面劣于基线（OOS CAGR −1.40pp、Calmar −0.329、MDD −0.50pp），A/B 两套均失败；L=60 短窗与 K=50 多因子两个方向都是负向，与 batch4-3 的「L=250 是主效应、K=10 贡献小」（交互 −0.032 Calmar）互为印证——**K∈{10,50}×L∈{60,250} 四组合中只有 L=250 的两格改善、L=60 的两格恶化**，属 L 单调轴而非交互。
