# PREREG R105 —— daily_basic 未用字段 3 条候选（单变量）

- 编号：R105 ｜ 日期：2026-12-31 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/research/r35_daily_basic/year=*.parquet`（2019–2026，现有数据，不采购）
- 脚本 `scripts/r105_daily_basic_factors.py` ｜ 产物 `out/r105_daily_basic_factors.json`

## 1. 背景

R80 用 daily_basic 做了 4 个价值/红利因子（ep/bp/sp/dy，已入面板）。
daily_basic 里还有未用的字段：`volume_ratio`（量比）、`turnover_rate_f`（自由流通换手率）、
`free_share`（自由流通股）。本批试 3 条。

## 2. 假设（单变量，3 条）

| # | 因子 | 公式 | 含义 |
|---|---|---|---|
| H1 | `uf_db_volume_ratio` | `volume_ratio` | 量比（当日成交量/过去 5 日均量） |
| H2 | `uf_db_turnover_f` | `turnover_rate_f` | 自由流通换手率 |
| H3 | `uf_db_free_ratio` | `free_share / total_share` | 自由流通股占比 |

## 3. 口径（同 R80 / R91 / R92）

- fwd20、逐日横截面 Spearman IC（≥30 只）、三窗口：train 2020–2024 / oos 2025–2026 / holdout 2026
- **入面板门槛**：三段 IC 同号为正 且 holdout |IC| ≥ 0.02

## 4. 失败即停

任一条三段不同号 → 不入面板（数据留档）。

## 5. 不改

不改 schema、不删 alias、不采购、不接 cron；**本批只 eval，不写面板**。
