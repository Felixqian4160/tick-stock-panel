# PREREG R149 —— IC 时序加权：等权平均 vs 指数衰减（新路径，单变量）

- 轮次：R149 ｜ 日期：2027-01-02 ｜ 状态：预注册（跑前写）
- 背景：`build_score.py` 的 trailing |IC| 是 **L=120 天等权平均**（cumsum 实现）；
  H1：改成**指数衰减加权**（半衰期 hl=20 天）→ 更近的 IC 权重更大 → harness 表现变化？

## 1. 假设（单变量：IC 时序加权）

**H1**：`trail[t] = Σ_k w_k·|IC|[t−1−k] / Σ w_k`，其中 `w_k = exp(−ln2·k/hl)`，hl=20（预注册），窗口仍 L=120。
其余全部不变（window 20、K=25、lag=21、universe=150、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）。

## 2. 判定

**通过**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%；未过 → 路径级失败，不改变 R86 上限推导。

## 3. 边界

不改 schema、不删 alias、不采购、不接 cron；新分数另存 `_score_icw_w20_hl20.npy`，不覆盖基线。
