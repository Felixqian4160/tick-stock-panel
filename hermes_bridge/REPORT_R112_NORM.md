# R112 —— 复合分标准化：rank vs 缩尾 z-score（C00 harness）

> 预注册 `PREREG_R112_NORM_RANK_VS_ZSCORE.md` ｜ 脚本 `scripts/r112_norm_variant_score.py`、`scripts/r112_eval.py`
> 产物 `out/r112_norm_variant.json` ｜ score 文件 `out/_score_icw_w20{_z3,_z1_99,_normrank}.npy`

## 1. 结果（5 offset 均值，C00 口径）

| 变体 | IS 2020-24 CAGR / Calmar | OOS 2025-26 CAGR / Calmar | OOS MDD |
|---|---|---|---|
| **C00 基线（rank）** | 2.57% / 0.20 | **7.93% / 1.33** | **−6.02%** |
| rank 重实现（sanity） | 2.50% / 0.19 | 7.83% / 1.31 | −6.02% |
| `z3`（±3σ 缩尾 z） | 2.41% / 0.18 | 7.11% / 1.21 | **−5.86%** |
| `z1_99`（1%/99% 缩尾 z） | 2.39% / 0.18 | 7.18% / 1.27 | **−5.71%** |

## 2. 判定（预注册：OOS Calmar > 1.33 且 MDD 不劣于 −6.02%）

- **两个 z 变体都未通过**：Calmar 1.21 / 1.27 < 1.33。
- 但 **MDD 有改善**：−6.02% → −5.86%（z3）/ −5.71%（z1_99）→ **风险-收益权衡**，不是单向改善。
- **结论**：换缩尾 z-score **不提高 Calmar**（与精华帖「没有绝对最优，要回测验证」一致）。

## 3. 必须披露

- **rank 重实现与存储基线不完全一致**：OOS 7.83%/1.31 vs 7.93%/1.33，max abs diff 0.0926（3613 格）
  → 我的重实现与 `build_score.py` 有细微差异（未定位到具体行）。因此**同代码对比**应看
  「rank sanity（7.83/1.31）」vs「z3（7.11/1.21）」「z1_99（7.18/1.27）」→ 结论不变（z 更差）。
- IC 权重仍用 rank 相关（Spearman），只有合成那一步的标准化变了（单变量）。
- 未做显著性检验（差异幅度 0.1–0.2pp）；2 条 trial，BH-FDR 不适用。

## 4. 未做

- 未写面板、未改 TSP、未改 `build_score.py`（新脚本单独实现）。
