# PREREG R142 —— 打分覆盖稀疏：放宽「全部因子非空」要求（新路径，单变量）

- 轮次：R142 ｜ 日期：2027-01-01 ｜ 状态：预注册（跑前写）
- 背景：R131 发现 C00 基线分 `_score_icw_w20.npy` 每日有效值**中位仅 43 只**（min 0 / max 149；271/1927 天为 0）→ harness 的 top-50 实际是「把候选全买」。
- 根因（读 `scripts/build_score.py`）：
  1. `--universe 150`（最小市值 150 只）阈值截断
  2. `good = ~np.isnan(close) & ~np.isnan(arr).all(axis=1)` → **要求全部因子非空**（最稀疏的因子决定候选）

## 1. 假设（单变量）

**H1**：把「全部因子非空」放宽为「**≥50% 因子非空**」→ 候选池显著扩大 → harness 表现是否变化
（OOS Calmar > 1.33 且 MDD 不劣于 −6.02% 视为通过）。

- 只改 `good` 条件（all → ≥50%），其余（window 20、K=25、L=120、lag=21、universe=150、
  invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）**全部不变**
- 打分合成方式不变（rank → 去均值 → 加权和 / wsum）

## 2. 口径

- IS 2020-01-01~2024-12-31 ｜ OOS 2025-01-01~2026-12-11 ｜ 5 offset 均值
- 对比：C00 基线（`_score_icw_w20.npy`，OOS 7.93% / 1.33 / MDD −6.02%）

## 3. 判定

- **通过**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- 未过 → 路径级失败；**不改变 R86 上限推导**

## 4. 边界

不改 schema、不删 alias、不采购、不接 cron；新分数另存 `_score_icw_w20_cov50.npy`，不覆盖基线。
