# PREREG R112 —— 复合分标准化：rank vs 缩尾 z-score（单变量）

- 编号：R112 ｜ 日期：2026-12-31 ｜ 状态：**预注册（跑前写）**
- 来源：精华帖「因子标准化——Rank 法和 Z-Score 法」（量化小论坛）
- 脚本 `scripts/r112_norm_variant_score.py` ｜ 产物 `out/r112_norm_variant.json`

## 1. 背景

- TSP 生产 composite 打分用**横截面 z-score**（`backend/app/strategy/scoring.py:73-75`）。
- hermes_bridge 的 C00 harness 复合分用**横截面分位 rank**（`scripts/build_score.py` 的 `rank_block`）。
- 两边口径不一致。本实验只改「harness 复合分的标准化方式」，其余全部不变。

## 2. 假设（单变量）

| # | 变体 | 标准化 | 预期 |
|---|---|---|---|
| H0 | baseline | 分位 rank（= `_score_icw_w20.npy`） | — |
| H1 | `z3` | 截面缩尾 ±3σ 后 z-score | 保留相对幅度 → 头部权重更集中 |
| H2 | `z1_99` | 截面 1%/99% 分位缩尾后 z-score | 同上但更温和 |

**不变**：window=20、K=25、L=120、lag=21、universe=150、invvol、m_pos=50、hold=20、
5 offset、双闸门、成本 0.0014、IS 2020–2024 / OOS 2025–2026。
**IC 权重仍用 rank 相关（Spearman）**——IC 定义不变，只有合成那一步的标准化变。

## 3. 判定

- **通过**：OOS Calmar > C00 基线 1.33 **且** OOS MDD 不劣于 −6.02%
- 否则路径级失败；**不写面板**，交用户决定是否另立预注册。

## 4. 多重比较

3 个变体（含 H0）→ 只有 2 条算 trial（H1/H2）→ BH-FDR q=0.10。

## 5. 失败即停

任一未过门槛 → 记录并停。

## 6. 不改

不改 schema、不删 alias、不采购、不接 cron；不改 `build_score.py` 本身（新脚本单独实现）。
