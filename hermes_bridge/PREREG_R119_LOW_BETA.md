# PREREG R119 —— 低 beta 因子（−uf_acad_r_beta）单因子 harness（新方向）

- 编号：R119 ｜ 日期：2027-01-01 ｜ 状态：**预注册（跑前写）**
- 来源：`out/factor_eval_v1.parquet` 显示 `uf_acad_r_beta` 三窗口 IC **全为负**（train −0.040 / oos −0.035 / holdout **−0.143**）
  → **低 beta 更优**（IC 为负 ⇒ 取反后为正）
- 历史检查：`grep beta` 在 R90–R118 报告与 out/*.json 研究产物中**无任何 beta 研究**（只在字典/映射文件出现）→ 未试方向

## 1. 假设

**H1**：`−uf_acad_r_beta`（低 beta 排序分）在 C00 harness 上**策略层有效**（OOS Calmar > 基线 1.33 且 MDD 不劣于 −6.02%）。

## 2. 口径（与既有 harness 完全一致）

- C00：score = 逐日横截面 rank 百分位（这里对 `−beta` 取 rank）｜invvol 权重｜m_pos=50｜hold=20｜5 offset｜双闸门（breadth / mom60 因果阶梯）｜成本 0.0014
- IS 2020–2024 / OOS 2025–2026（不动）
- IS/OOS 同一段、同 5 offset 均值

## 3. 判定

- **通过**：OOS Calmar > 1.33 **且** OOS MDD 不劣于 −6.02% **且** IS Calmar > 0.20（不出现 IS 为负）
- 未过 → 路径级失败，不写面板

## 4. 多重比较

单假设（1 个 trial）→ 不做 BH（n=1），显著性用 harness 自带的 t 检验。

## 5. 失败即停

未过门槛即停。

## 6. 不改

不改 schema、不删 alias、不采购、不接 cron；只做 harness 验证。
