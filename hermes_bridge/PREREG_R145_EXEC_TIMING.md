# PREREG R145 —— 执行口径：T 日收盘成交 vs T+1 日开盘成交（新轴，单变量）

- 轮次：R145 ｜ 日期：2027-01-02 ｜ 状态：预注册（跑前写）
- 背景：C00 harness 的收益矩阵 `_cache_ret.npy` 是 close-to-close，且 score[t] 用 t 日收盘数据 →
  等价于「t 日收盘价成交」。实盘无法在拿到收盘数据后仍按收盘价成交 → 检验「T+1 日开盘成交」下表现是否仍在。

## 1. 假设（单变量：执行价）

**H1**：把收益矩阵换成 **open-to-open**（x'[t] = or[t+1]，or[t] = open[t]/open[t−1]−1）→
等价于「t 日收盘出信号、t+1 日开盘成交、持有 20 日」→ OOS Calmar 是否仍 > 1.33？

- 其余全部不变：score 同 `_score_icw_w20.npy`、invvol、m_pos=50、hold=20、5 offset、
  双闸门（breadth/mom60 仍用 close 口径）、成本 0.0014
- 数据：`factor_values` 的 `open` 列（2019–2026），映射到 harness 轴（1927×1337）

## 2. 判定

- **通过**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- 未过 → 路径级失败（说明该 edge 依赖「收盘价成交」这一乐观假设）

## 3. 边界

不改 schema、不删 alias、不采购、不接 cron；只新建 `out/_cache_ret_open.npy`，不覆盖基线 ret。
