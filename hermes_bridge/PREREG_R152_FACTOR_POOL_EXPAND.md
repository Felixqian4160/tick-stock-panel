# PREREG R152 —— 打分因子池扩容（248 → 440 uf_ + 99 mid_）

- 轮次：R152 ｜ 日期：2027-01-02 ｜ 状态：预注册（跑前写）
- 背景（R151 结论）：暴露轴不是 10× 杠杆；收益源只在「打分因子池」上可动。
  `build_score.py` 当前只读 `window_variants_*/panel_w20` 的 **248 个 uf_ 因子**（窗口变体）；
  `data/factor_values/*.parquet` 有 **440 个 uf_**（含未进窗口变体的 192 个），
  `data/factor_values_mid/*.parquet` 有 **99 个 mid_**（从未进打分池）。

## 1. 假设（单变量：因子池）

**H1**：打分池 = `factor_values` 的 440 个 uf_ + `factor_values_mid` 的 99 个 mid_（=539），
其余完全同 C00（K=25、L=120、lag=21、universe=150、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）。

- 因子名映射：`panel_w20` 的 uf_ 列名与 `factor_values` 的 uf_ 列名一致（同名窗口变体）→ 直接取 `factor_values` 的 440 列；
  `mid_` 从 `factor_values_mid` 按 (symbol, date) 左连接。
- 因子池扩容**只改 IC 计算与 top-K 选择的范围**，不改任何其它口径。

## 2. 判定

**A 套**：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%；**B 套**（外部对标）：OOS CAGR ≥30%。
未过 → 路径级失败，不改变 R86 上限推导。

## 3. 边界

不改 schema、不删 alias、不采购、不接 cron；新分数另存 `_score_icw_fv440_mid99.npy`，不覆盖基线。
