# PREREG R144 —— 打分权重：`|IC|`（无符号）vs 带符号 IC（新路径，单变量）

- 轮次：R144 ｜ 日期：2027-01-02 ｜ 状态：预注册（跑前写）
- 背景：读 `scripts/build_score.py` 第 139 行：`absic = np.abs(np.nan_to_num(ic, nan=0.0))` → trailing 权重是 **|IC|（无符号）**，
  再 `ww = w[sel]` 直接当权重 → **负 IC 因子被正向加权**（方向反了）。
  经验规则（memory）：IC 加权合成必须用**带符号**权重（负 IC 因子反向打分），用 |IC| 会把方向弄反。

## 1. 假设（单变量）

**H1**：把 trailing 权重从 `|IC|` 改为**带符号 IC**（选因子仍按 |trail| 取 top-K，权重用 signed，
分母用 `sum(|w|)`）→ harness 表现变化（OOS Calmar > 1.33 且 MDD 不劣于 −6.02% 视为通过）。

- 只改权重符号与归一化；其余全部不变（window 20、K=25、L=120、lag=21、universe=150、
  invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）
- 打分合成：`score = Σ rb[:,sel]·w / Σ|w|`，其中 w = trailing 平均 signed IC

## 2. 口径

IS 2020-01-01~2024-12-31 ｜ OOS 2025-01-01~2026-12-11 ｜ 5 offset 均值
对比 C00 基线（OOS 7.93% / 1.33 / MDD −6.02%）

## 3. 判定

通过：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%；未过 → 路径级失败，不改变 R86 上限推导。

## 4. 边界

不改 schema、不删 alias、不采购、不接 cron；新分数另存 `_score_icw_w20_signed.npy`，不覆盖基线。
