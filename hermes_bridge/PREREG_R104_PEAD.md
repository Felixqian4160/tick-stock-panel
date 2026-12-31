# PREREG R104 —— 业绩公告后漂移（PEAD）方向预注册（4-B 的新方向）

> 决定：用户 4-B「在现有数据源内指定新方向」。本文件只是**预注册**，**未执行**。
> 约束：只用现有数据源（`data/financials` + `factor_values`）；新判据 / 新搜索空间 / 独立验证区间；
> 不用新数据回头改旧判据。

## 1. 为什么是这个方向

- 现有数据里**唯一还没被当作「事件」用过**的是 `announce_date`（真实披露日）。
  之前 R91/R92 只把财务当**横截面快照**（announce_date 后 T+1 生效、取最新报告期），
  没有利用「公告后 20 个交易日内」这个**事件窗口**。
- PEAD（post-earnings announcement drift）是学术上最稳的异象之一；
  且与已试过的「动态 IC 选因子 / 价值 / 情绪」正交。

## 2. 假设（单变量，3 条）

| # | 因子 | 定义 | 预期 |
|---|---|---|---|
| H1 | `uf_pead_yoy` | 公告后 1..20 交易日内，`net_income_yoy` 的横截面 rank | 高增速 → 后续正漂移 |
| H2 | `uf_pead_dyoy` | 同上，但用 `net_income_yoy − 上一期 net_income_yoy`（加速） | 加速 → 正漂移 |
| H3 | `uf_pead_rev` | 同上，用 `revenue_yoy` | 高营收增速 → 正漂移 |

**事件窗口定义**：`announce_date` 之后 T+1 起 20 个交易日；窗口外为 null（只对窗口内股票打分）。

## 3. 数据与 PIT

- `data/financials/metrics/part.parquet`：`symbol` `period_end` `announce_date` `net_income_yoy` `revenue_yoy`
- PIT：`announce_date` 后 **T+1** 生效（与 R91/R92 同口径）；同一 (symbol, period_end) 多次公告取最新 `announce_date`
- 窗口计算：用 `factor_values` 的交易日历（`date`），窗口内天数按交易日计

## 4. 评估（新判据）

- **因子层**：`tsp.factor_eval.v1` 三窗口 IC/IR —— train 2020–2024 / oos 2025–2026 / **holdout 2026 锁定**
- **策略层**：C00 harness 同口径（5 offset、IS 2020–2024 / OOS 2025–2026、invvol、m_pos=50、hold=20、双闸门、成本 0.0014）
- 多重比较：3 条假设 → BH-FDR q=0.10

## 5. 失败即停

- 三窗口 IC 不同号 → 不入面板（数据留档）
- 策略层 OOS Calmar 不优于 C00 基线（1.33）→ 路径级失败，不推广为「PEAD 无效」

## 6. 不改

不改 schema、不删 alias、不复活 uf_val_size、不采购数据、不接 cron。
