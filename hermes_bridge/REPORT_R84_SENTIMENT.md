# R84 —— 情绪类因子：不是空白，是分类误判（有数据、已有 eval）

> 预注册 `PREREG_R84_SENTIMENT.md` ｜ 脚本 `scripts/r84_sentiment.py` ｜ 产物 `out/r84_sentiment.json`

## 1. 结论先说

R79 全景图对照写「**09 情绪：我们 0 条**」——**这条判断是错的**。
情绪代理列早就在面板里（`std_amplitude` / `std_limit_up_count_20d` / `std_turnover_z_60d` /
`std_vol_ratio_10d` / `std_consecutive_limit_ups`），而且 `factor_eval_v1` 里已有 IC。
它们被我 R79 的**关键词分类器**分到了「技术 / 波动风险 / 流动性」——分类误判，不是数据缺口。

## 2. R84 实测（fwd20，逐日横截面 spearman IC，3 窗口）

| 因子 | train_2020_2024 | oos_2025_2026 | holdout_2026 | 备注 |
|---|---|---|---|---|
| amplitude（振幅） | −0.0721 | −0.0431 | −0.1057 | **三窗口同号负**，用 eval_v1 的 `std_amplitude` = −0.0693 / −0.0618 / −0.1057 |
| limit_up_count_20d | −0.0439 | −0.0497 | −0.0658 | 三窗口同号负 |
| turnover_z_60d | −0.0220 | −0.0181 | −0.0164 | 三窗口同号负（幅度 < 0.02） |
| vol_ratio_10d | +0.0003 | −0.0161 | −0.0291 | 符号翻转 |
| turnover_ratio_5d | −0.0005 | −0.0107 | −0.0204 | 近零 |
| consecutive_limit_ups | nan | nan | nan | 常数列（多数日=0）→ IC 无法定义 |

（我 R84 的全宇宙 894 只数字与 `factor_eval_v1` 的 `std_*` 略有差异 → 后者用 PIT 宇宙 ~800 只。）

## 3. 判定（按预注册）

- **amplitude / limit_up_count_20d**：三窗口 IC 同号、均值 |IC| 0.074 / 0.053 ≥ 0.02 → 符合「候选」
  但**它们已存在于因子库**（std_*），所以不是「新增因子」，只需**修正分类**。
- 情绪类真实结论：**有代理因子（都是「高情绪 → 反转」的负 IC），无独立数据源（分析师/北向/资金流）**。

## 4. 修正（做）

- `FACTOR_PANORAMA_COVERAGE.md`：09 情绪从「0 条/空白」改成「有 std_* 代理（分类误判）；缺独立情绪数据源」
- 悄悄改判不行 → 本条**显式自更正**：**R79 的「情绪 0 条」错**（分类误判），现予更正。
