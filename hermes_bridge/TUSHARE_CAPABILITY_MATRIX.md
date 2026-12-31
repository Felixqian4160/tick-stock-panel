# TUSHARE_CAPABILITY_MATRIX — 现有凭据可用接口矩阵（R90 Step1，只读盘点）

> 边界（逐字）：**只盘点现有 Tushare 凭据与现有落库内容内的接口**；无权限 / 未落库 → 只列 GAP，**不申请、不采购、不假设**。
> 证据来源：既有轮次的实测产物（文件路径见 evidence 列），本轮**不重测**。
> 状态枚举：`已落库` / `可用未落库` / `无权限` / `已停` / `不需要`。

## 1. 接口矩阵

| 接口 / 表 | 用途 | 权限/状态 | 频率 | 主键 | 覆盖 | 字段数 | PIT | 质量断言（既有） | GAP | 建议 |
|---|---|---|---|---|---|---|---|---:|---|---|---|
| `daily`（日线） | 个股日K 原始价 | 已落库 → `kline_daily`（L1） | 1d | symbol,date | 2010-01-04~2026-12-30（4127 分区） | 9 | n/a | 行数 14,773,475 | — | 维持 |
| `daily_basic` | PE/PB/PS/股息率/市值/换手 | 已落库 → `data/research/r35_daily_basic`（year=2019..2026） | 1d | symbol,date | **2019–2026（8 年）** → 2010–2018 缺 | 20 | n/a | 2026-12-29 实测 5576 只 | **GAP-D1**：仅 2019 起 | 如需 2010–2018 需另评估（本轮不做） |
| `namechange` | 历史改名 → ST 时间轴 | 已落库 → `data/research/st_history.parquet` | event | symbol,start/end | 2010–2026 | 5 | start/end date 时间轴 | 8202 行 / 5092 标的 / 911 只 ST；top50 命中 ST 0/415 期 | — | 维持 |
| `fund_daily` | ETF 日K | 已落库 → `data/research/r87_etf_daily.parquet`（6 只） | 1d | symbol,date | 2019-01-02~2026-12-30（各 1940 行） | 11 | n/a | R87 实测 6 只全可取 | GAP-D2：ETF 面板仅 2025-08 起（`kline_etf_daily` 337 分区） | 可扩到更多 ETF（未做） |
| `fund_basic` | ETF 名录 | 可用未落库 | 静态 | ts_code | — | 25 | n/a | 实测 3084 行 | GAP-D3：未落库 | 低优先 |
| `index_daily` | 指数日K（含 000300/000985） | 已落库 → `kline_index_daily`（1861 分区，2019-05-06 起） | 1d | symbol,date | 2019-05-06~2026-12-29 | 9 | n/a | 000300.SH 与 Tushare 逐日一致（4 位小数） | GAP-D4：指数历史仅 2019 起 | 低优先 |
| `index_weight` | PIT 成分（月度） | 已落库 → `data/universe_pit/constituents.parquet` | 月度 | date,symbol | 203 快照 / 162,400 行 / 1862 只 | — | 月度 asof backward | 最新快照 20261130 | — | 维持 |
| `index_classify` + `index_member_all` | 申万 L1 行业 | 已落库 → `data/research/r42_sw_l1/part.parquet` | event | ts_code | — | — | in_date/out_date（out_date 全空=无退出历史） | `_manifest.json` out_date_nonnull=0 | GAP-D5：无退出历史 | 行业中性化受限 |
| `income` / `balancesheet` / `cashflow` / `fina_indicator` / `daily_basic`(shares) | 财务五表 | 已落库 → `financials_{income,balance_sheet,cash_flow,metrics,shares}` | 1q+event | symbol,period_end,announce_date | 1992–2026 | 16/11/9/16/4 | announce_date（shares 为 period_end 近似） | metrics 267,679 行；announce_date 扰动 543 因子差异 0 | GAP-D6：shares 无真实披露日 | 维持 |
| `trade_cal` | 交易日历 | 已落库（间接，kline 分区日期） | 静态 | date | — | — | n/a | — | — | 维持 |
| `stock_basic` | 股票名录 | 已落库 → `data/instruments/instruments.parquet`（5934 行） | 日更 | symbol | 静态快照 as_of 2026-12-29 | 13 | ❌ **单一快照** | limit_up/limit_down 全空（pipeline 用理论价降级） | GAP-D7：无历史名录（PIT 名单靠 `universe_pit`） | 维持 |
| `moneyflow` | 个股资金流（大/中/小单） | **可用**（实测 5585 行/日） | 1d | ts_code,trade_date | 未落库 | 20 | n/a | — | **GAP-D8**：可用但**用户 2026-10-14 裁定「主力资金流属伪 alpha，不继续尝试」** | **不测**（黑名单） |
| `top_list` | 龙虎榜 | 可用（实测 96 行） | 1d | trade_date,ts_code | 未落库 | 15 | n/a | — | GAP-D9：可用未落库；龙虎榜在 R34–R45 已测（无增量） | 低优先 |
| `limit_list_d` | 涨跌停明细 | **无权限**（实测报「没有接口访问权限」） | 1d | — | — | — | — | — | **GAP-D10**：无权限 | **不申请** |
| 分钟线（`stk_mins` 等） | 分钟级 | **无权限（Pro+）**；`POST /api/kline/sync_minute` 返回 403 | — | — | `data/kline_minute` 0 分区 | — | — | — | **GAP-D11**：无权限 → 分钟级路线阻塞 | **不申请** |
| `dividend` | 分红送转 | 已有（限频每小时 1 次，本地推导 pre_close 跳变比） | event | — | — | — | — | 6563 事件 | GAP-D12：限频 | 维持现状 |
| `express` / `forecast` | 业绩快报/预告 | 已测（R36/R37，无增量） | 1q | — | — | — | announce_date | 40 条预注册假设全否证 | — | 已证伪 |
| `stk_holdernumber` | 股东户数 | 已测（行为类，无 alpha） | — | — | — | — | — | — | — | 已证伪 |
| 北向资金 | 陆股通 | **已停**（Tushare 停掉该数据） | — | — | — | — | — | — | GAP-D13：源已停 | 无 |

## 2. 「完整运用 Tushare」的边界（写死）

- 只使用**现有凭据**可访问、且**现有落库**或可免费取到的接口；
- 无权限项（`limit_list_d`、分钟线）→ **只列 GAP**，不申请、不采购；
- 已列黑名单的接口（`moneyflow` 主力资金流）→ 可用但**不测**（用户裁定）；
- 已证伪的接口（`express`/`forecast`/`stk_holdernumber`）→ 列入「已测无增量」，不重试；
- **本轮不调用任何 Tushare 接口**（状态取自既有实测产物）。
