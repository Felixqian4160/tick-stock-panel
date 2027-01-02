# PREREG R153 —— 打分平滑（5 日滚动均值，新路径，单变量）

- 轮次：R153 ｜ 日期：2027-01-02 ｜ 状态：预注册（跑前写）
- 背景：C00 基线 `_score_icw_w20.npy` 的分数逐日变化（rank 自相关高但有噪声）→ 20 日持有期内
  仍可能出现「到期换股买到同一批/或换到噪声股」。
  H1：把分数做 **5 日滚动均值**（`score[t] = mean(score[t−4..t])`，因果，无未来）→ 换手/噪声降低 → harness 变化？

## 1. 假设（单变量：分数平滑）

- 只改：`score_s = rolling_mean(score, 5)`（沿时间轴，逐标的；NaN 按现有 NaN 保持 → 用 nanmean）
- 其余全部不变（window 20、K=25、L=120、lag=21、universe=150、invvol、m_pos=50、hold=20、
  5 offset、双闸门、成本 0.0014）

## 2. 判定

**A 套**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%；未过 → 路径级失败，不改变 R86 上限推导。

## 3. 边界

不改 schema、不删 alias、不采购、不接 cron；新分数另存 `_score_icw_w20_sm5.npy`，不覆盖基线。
