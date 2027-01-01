# PREREG_D1_TRANSLATION_DRAFT — D1 预注册草案（只写草案，**不执行**）

> 决定：D1 选 B，限定在现有数据源内，从已登记的**翻译层缺口**选 1–2 项。
> **本文件只是草案**：未跑实验、未改代码、未改面板、未跑 eval。
> 数据不能采购；只用现有数据源与现有 Tushare 凭据已落库内容；不改 schema、不删 alias、不复活 uf_val_size、不接 cron。

## 选项 A（主）：GAP-T2 —— 财务字段未翻译（`financials_*` 只有 7 个进面板）

**缺口**：`financials_{metrics,income,balance_sheet,cash_flow,shares}` 共 46 列，
目前只有 7 个 base 因子进面板（`roe_latest` / `gross_margin_latest` / `net_margin_latest` /
`revenue_yoy_latest` / `net_income_yoy_latest` / `debt_ratio_latest` / `pb_latest`）。

**假设**（3 条，单变量）：
| # | 因子 | 公式（源字段） | 经济含义 |
|---|---|---|---|
| H1 | `uf_fin_roa` | `metrics.roa` | 资产回报率（ROE 的资产侧） |
| H2 | `uf_fin_ocf_ratio` | `metrics.operating_cash_to_revenue` | 现金转化（已有 f_cash_conv 同源，查重后决定是否新增） |
| H3 | `uf_fin_accrual` | `(income.net_income − cash_flow.net_operating_cash_flow) / balance_sheet.total_assets` | 应计质量（越低越好） |

**输入源表/字段**：
- `financials/metrics/part.parquet` → `roa`、`operating_cash_to_revenue`
- `financials/income/part.parquet` → `net_income`
- `financials/cash_flow/part.parquet` → `net_operating_cash_flow`
- `financials/balance_sheet/part.parquet` → `total_assets`

**输出**：`factor_values/{year}.parquet` 新增 3 列（**待确认后才做**；本轮不改）
**窗口**：无时序窗口（快照型）；PIT 对齐 = `announce_date`（因果，`report_date` 同日；去重取 period_end 最大）
**PIT**：`announce_date` 已在 5 张财务表（`shares` 无 → 本项不用 shares）

**评估指标**：
- 因子层：`eval_v1` 三窗口 IC/IR（train 2020–2024 / oos 2025–2026 / holdout 2026），
  **三段 IC 同号为正**才入面板（与 R80 同门槛）
- 策略层：若入面板，**不**直接说「策略有效」——须再过 C00 harness 的 OOS Calmar / MDD / 5 offset
- **禁止**：把「单因子 IC 正」写成「策略有效」

**失败即停**：任一条在三窗口 IC 不同号或 holdout |IC| < 0.02 → 不进面板（数据留档）。

**预计改动文件**：`registry/factor_definitions.json`（+3）、`data/factor_values/*.parquet`（+3 列）、
`scripts/append_factor_columns.py` 或等价脚本、`out/factor_eval_v1.parquet`（重跑 eval）
**回滚**：`git revert` + 面板列按 `data/_archive` 备份恢复；因子定义走 `status=draft` 可撤回

**需要确认**：是否允许（a）改面板 schema（+3 列）、（b）重跑 eval、（c）是否先用 `metrics.operating_cash_to_revenue` 与既有 `f_cash_conv` 查重。

---

## 选项 B（次）：GAP-T6 —— 行业不在面板（只能作分组/中性化字段）

**缺口**：`data/research/r42_sw_l1/part.parquet`（5896 行）有 `l1_code/l1_name` + `in_date` + `out_date`，
但 **`out_date` 全为 null**（无退出历史）→ 严格 PIT 不成立（离开行业的股票会被永久归属）。

**假设**：行业**不作为 alpha 因子**，只作为 `industry` 字段进面板，供分组/中性化使用。
**输入**：`r42_sw_l1.l1_code` + `in_date`（T 日可得）；`out_date` null → **PIT 缺口须你确认接受**
**输出**：`factor_values.industry_l1`（1 列）
**评估**：只做「分组收益 / 行业中性化」的对照，不设 IC 门槛
**失败即停**：若 `out_date` 无法补齐 → **不做**（PIT 不成立）；标 GAP-T6 维持

**需要确认**：(a) 是否接受 in_date-only 的 PIT（近似），(b) 若接受，是否只在 holdout 2026 上做中性化对照。

---

## 共同约束（写死）

- 不改 schema（除确认后新增列）、不删 alias、不复活 `uf_val_size`、不采购数据、不接 cron；
- 不跑新策略、不跑 Step 4 实验（本轮）；不重跑门禁（除 D5 授权的一次 GAP-E1 复核）。

## 推荐

**只做选项 A（GAP-T2）**：3 条单变量因子假设，现有财务表齐备、PIT 有 `announce_date`；
选项 B（GAP-T6）PIT 不成立，建议维持 GAP-T6 不执行。
