# R91 —— D1 选项 A：财务 3 因子三窗口 eval（**不写面板**）

> 预注册 `PREREG_D1_TRANSLATION_DRAFT.md` 选项 A ｜ 脚本 `scripts/r91_d1_fin_factors_eval.py`
> 产物 `out/r91_d1_fin_factors_eval.json` ｜ 口径 `tsp.factor_eval.v1`（fwd20、逐日横截面 Spearman IC、≥30 只）
> PIT：`announce_date` 之后 T+1 生效；每交易日取已生效的最新报告期。

## 1. 结果（三窗口）

| 因子 | train_2020_2024 IC / IR (n) | oos_2025_2026 | holdout_2026 | 判定 |
|---|---|---|---|---|
| `uf_fin_roa` = metrics.roa | **−0.0032** / −0.021 (1212) | +0.0157 / 0.125 (464) | +0.0380 / 0.380 (221) | ❌ train 为负，三段不同号 |
| `uf_fin_ocf_ratio` | **+0.0230** / 0.282 (1212) | **+0.0147** / 0.136 (464) | **+0.0564** / 0.618 (221) | ✅ 三段同号为正、holdout>0.02 |
| `uf_fin_accrual` | **−0.0321** / −0.408 (1212) | **−0.0142** / −0.173 (464) | **−0.0400** / −0.434 (221) | ⚠️ 三段同号但为**负**（方向一致） |

**门槛（R80 同款）**：三段 IC 同号为正 + holdout |IC| ≥ 0.02 → 入面板。

## 2. 一个必须披露的偏差

- `metrics.operating_cash_to_revenue` **100% 全空**（267,679/267,679 null）→ 草案里的 H2 公式不可用。
- 改为现算：`cash_flow.net_operating_cash_flow / income.revenue`（revenue>0 时）。
- 这是对预注册公式的**实质修改**（数据源不同），须你确认是否接受。

## 3. 查重（与现有面板财务因子，2025+ 逐日横截面相关中位）

| 对 | 相关 | 对 | 相关 |
|---|---:|---|---:|
| `gross_margin_latest ~ ocf` | 0.206 | `debt_ratio_latest ~ ocf` | 0.209 |
| `roe_latest ~ ocf` | 0.068 | `net_margin_latest ~ ocf` | 0.070 |
| `debt_ratio_latest ~ accrual` | −0.147 | `revenue_yoy_latest ~ accrual` | 0.122 |
| `gross_margin_latest ~ accrual` | 0.066 | `roe_latest ~ accrual` | 0.044 |

最高 0.209 → **不重复**（不是既有因子的复制品）。

## 4. 判定与建议

| 因子 | 建议 |
|---|---|
| `uf_fin_ocf_ratio` | **过门槛** → 可申请入面板（+1 列，需重跑 eval） |
| `uf_fin_accrual` | 方向一致为负（应计越高未来越差，符合应计异象）→ 若要入面板需**定义取反**（`−accrual` 作「质量」）——**需你确认** |
| `uf_fin_roa` | **不过**（train 负）→ 不入面板 |

## 5. 未做

- **未写面板**（无 schema 改动）、未改 registry、未重跑 eval_v1、未跑策略层。
- 单因子 IC 正 ≠ 策略有效（本节只到因子层）。
