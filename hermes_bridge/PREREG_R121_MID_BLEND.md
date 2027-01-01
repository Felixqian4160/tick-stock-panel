# PREREG R121 —— 中位因子 × 基线复合分混合（R117 单因子失败的后续）

- 编号：R121 ｜ 日期：2027-01-01 ｜ 状态：**预注册（跑前写）**
- 背景：R117 的 `mid_quan_go_gapma` 单因子 harness 为 OOS Calmar 1.08（< 1.33），但它是 6 个 mid 因子里最好的（IS −2.89% 为负）；
  单因子失败 ≠ 混合失败（R94/R106 用混合试过其它因子）。本轮测**混合**。

## 1. 假设（2 个 trial）

| # | 候选 | 说明 |
|---|---|---|
| H1 | base 0.5 + mid 0.5 | `score = 0.5·rank(base) + 0.5·rank(mid_quan_go_gapma)` |
| H2 | base 0.7 + mid 0.3 | 同上，权重 0.7 / 0.3 |

## 2. 口径（同 C00 harness）

rank 百分位（混合前各自做 rank）｜invvol｜m_pos=50｜hold=20｜5 offset｜双闸门｜成本 0.0014
IS 2020–2024 / OOS 2025–2026（不动）

## 3. 判定

**通过**：OOS Calmar > 1.33 **且** OOS MDD 不劣于 −6.02%。
2 个 trial → BH-FDR q=0.10（n=2，实际按 p 值报）。

## 4. 失败即停

未过门槛 → 路径级失败，记录；**不改变 R86 上限推导**。

## 5. 不改

不改 schema、不删 alias、不采购、不接 cron；只做 harness 验证。
