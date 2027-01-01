# PREREG R92 —— GAP-T2 财务字段第 2 批候选（4 条，单变量）

- 编号：R92 ｜ 日期：2026-12-31 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/financials/{metrics,income,balance_sheet,cash_flow}/part.parquet`（现有数据，不采购）
- 脚本 `scripts/r92_d1_fin_factors_batch2.py` ｜ 产物 `out/r92_d1_fin_factors_batch2.json`

## 1. 背景

R91（D1 选项 A 第 1 批）：`uf_fin_ocf_ratio` 过门槛；`uf_fin_accrual` 三段同号但为负；`uf_fin_roa` 不过。
本批继续从 GAP-T2 的**未翻译财务字段**里取 4 条，口径完全同 R91。

## 2. 假设（单变量，4 条）

| # | 因子 | 公式 | 含义 | 预期方向 |
|---|---|---|---|---|
| H1 | `uf_fin_current_ratio` | `metrics.current_ratio` | 流动比率（短期偿债） | 待验 |
| H2 | `uf_fin_asset_turnover` | `income.revenue / balance_sheet.total_assets` | 资产周转率（运营效率） | 待验 |
| H3 | `uf_fin_capex_ratio` | `cash_flow.capex / income.revenue` | 资本开支强度 | 待验 |
| H4 | `uf_fin_selling_exp_ratio` | `income.selling_expense / income.revenue` | 销售费用率（越低越好？） | 待验 |

**未纳入**：`uf_fin_rd_intensity`（`rd_expense` 非空率仅 **45.8%** → 覆盖不足）；`uf_fin_equity_ratio`（= 1 − debt_ratio，与已入面板的 `debt_ratio_latest` 重复）。

## 3. 口径（与 R91 完全一致）

- fwd = `close[t+20]/close[t] − 1`；逐日横截面 Spearman IC；≥30 只
- 三窗口：`train_2020_2024` / `oos_2025_2026` / `holdout_2026`
- PIT：`announce_date` 之后 **T+1** 生效；每交易日取已生效的最新报告期（`period_end` 最大）；
  同一 (symbol, period_end) 多次公告取最新 `announce_date`；4 张表生效日取**最晚**（保守）
- **入面板门槛**（R80 同款）：三段 IC **同号为正** 且 holdout |IC| ≥ 0.02

## 4. 失败即停

任一候选三段不同号 → 不入面板（数据留档）。

## 5. 不改

不改 schema、不删 alias、不复活 uf_val_size、不采购数据、不接 cron；**本批只 eval，不写面板**。
