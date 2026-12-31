# DATA_SOURCE_INVENTORY — 数据源层资产清单（R90 Step1，只读盘点）

> 单一真相源 `registry/field_definitions.json`：**24 表 / 1409 字段**（timezone Asia/Shanghai）。
> 行数取自 parquet 元数据（pyarrow `num_rows`），不读数据；未验证项标 **未验证**。

## 1. 表清单（24 表，含文件数 / 行数 / 列数）

| 表 | 层 | 频率 | 路径 | 文件数 | 行数 | 列数 | 去重键 | PIT 精度 |
|---|---|---|---|---:|---:|---:|---|---|
| adj_factor | L1 辅表 | 1d（事件+日频） | `data/adj_factor/all.parquet` | 1 | 15013922 | 10 | ['symbol', 'date'] | n/a |
| ext_data/dyn_ic_score | L4 侧表 | 1d（按日分区） | `data/ext_data/dyn_ic_score/timeseries/date=*/part.parquet` | 1603 | 1233642 | 3 | ['symbol', 'date'] | n/a |
| ext_data/ext_auction_scan | L4 侧表 | 1d（按日分区） | `data/ext_data/ext_auction_scan/timeseries/date=*/part.parquet` | 0 | 0 | 0 | ['symbol', 'date'] | n/a |
| ext_data/ext_gn_ths | L4 侧表 | 1d（按日分区） | `data/ext_data/ext_gn_ths/part.parquet` | 1 | 5593 | 5 | ['symbol', 'date'] | n/a |
| ext_data/ext_hy_ths | L4 侧表 | 1d（按日分区） | `data/ext_data/ext_hy_ths/part.parquet` | 1 | 5591 | 5 | ['symbol', 'date'] | n/a |
| ext_data/hb_backtest_runs | L4 侧表 | 1d（按日分区） | `data/ext_data/hb_backtest_runs/part.parquet` | 1 | 149 | 11 | ['symbol', 'date'] | n/a |
| ext_data/hb_candidates | L4 侧表 | 1d（按日分区） | `data/ext_data/hb_candidates/part.parquet` | 1 | 120 | 14 | ['symbol', 'date'] | n/a |
| ext_data/hb_factor_eval | L4 侧表 | 1d（按日分区） | `data/ext_data/hb_factor_eval/part.parquet` | 1 | 2286 | 20 | ['symbol', 'date'] | n/a |
| ext_data/hb_factor_values | L4 侧表 | 1d（按日分区） | `data/ext_data/hb_factor_values/part.parquet` | 1 | 800 | 545 | ['symbol', 'date'] | n/a |
| ext_data/hb_progress | L4 侧表 | 1d（按日分区） | `data/ext_data/hb_progress/part.parquet` | 1 | 106 | 8 | ['symbol', 'date'] | n/a |
| factor_values | L4 | 1d | `data/factor_values/{year}.parquet` | 17 | 3221999 | 550 | ['symbol', 'date'] | n/a |
| factor_values_mid | L4 | 1d | `data/factor_values_mid/{year}.parquet` | 17 | 3221999 | 101 | ['symbol', 'date'] | n/a |
| financials_balance_sheet | L2 财务 | 1q+event | `data/financials/balance_sheet/part.parquet` | 1 | 288445 | 11 | ['symbol', 'period_end', 'announce_date'] | announce_date(真实披露日) |
| financials_cash_flow | L2 财务 | 1q+event | `data/financials/cash_flow/part.parquet` | 1 | 317625 | 9 | ['symbol', 'period_end', 'announce_date'] | announce_date(真实披露日) |
| financials_income | L2 财务 | 1q+event | `data/financials/income/part.parquet` | 1 | 357256 | 16 | ['symbol', 'period_end', 'announce_date'] | announce_date(真实披露日) |
| financials_metrics | L2 财务 | 1q+event | `data/financials/metrics/part.parquet` | 1 | 267679 | 16 | ['symbol', 'period_end', 'announce_date'] | announce_date(真实披露日) |
| financials_shares | L2 财务 | 1q+event | `data/financials/shares/part.parquet` | 1 | 299764 | 4 | ['symbol', 'period_end', 'announce_date'] | period_end(近似，非真实披露日) |
| instruments | L0 维表 | 静态维表（日更） | `data/instruments/instruments.parquet` | 1 | 5934 | 13 | ['symbol'] | n/a |
| kline_daily | L1 | 1d | `data/kline_daily/date=*/part.parquet` | 4127 | 14773475 | 9 | ['symbol', 'date'] | n/a |
| kline_daily_enriched | L2 | 1d | `data/kline_daily_enriched/date=*/part.parquet` | 4127 | 14773475 | 15 | ['symbol', 'date'] | n/a |
| kline_daily_raw | L0 | 1d | `data/kline_daily_raw/date=*/part.parquet` | 4115 | 14706563 | 11 | ['symbol', 'date'] | n/a |
| kline_etf_daily | L1(ETF) | 1d | `data/kline_etf_daily/date=*/part.parquet` | 337 | 503182 | 8 | ['symbol', 'date'] | n/a |
| kline_index_daily | L1(指数) | 1d | `data/kline_index_daily/date=*/part.parquet` | 1861 | 1067556 | 9 | ['symbol', 'date'] | n/a |
| yearly | L3 | 1d | `data/yearly/{year}.parquet` | 17 | 3221999 | 16 | ['symbol', 'date'] | n/a |

## 2. 字段字典（24 表 / 1409 字段底稿）

- 逐字段字典（类型/单位/复权/PIT/缺失率/唯一键/对账）见 `registry/field_definitions.json` 的 `tables.<表>.columns.<列>`。
- 本次盘点把逐字段导成 `FIELD_MAPPING.csv`（1409 行，字段级，含 status/gap_id）。
- 说明：`field_definitions.json` 的列元数据字段 = unit / adjust_basis / lookback / causal / null_rate / aliases / audit_status / definition / missing_semantics / version。

### 2.1 单位/复权契约（既有断言）

| 约定 | 值 | 依据 |
|---|---|---|
| volume | 股 | field_contract.py |
| amount | 元 | field_contract.py |
| turnover_rate | 百分比（5.0=5%） | field_contract.py |
| symbol | CODE.EXCH（如 000001.SZ） | field_contract.py |
| close | 复权价（raw_close × ex_factor；除权日归一） | adj_factor + factor_values |
| raw_close | 未复权实际价 | factor_values |
| financials_shares.float_shares | **万股**（instruments.float_shares 是股） | 实测 600519: 125008.16 vs 1250081601 |

### 2.2 PIT 字段

| 表 | PIT 字段 | 说明 |
|---|---|---|
| financials_* (4 表) | announce_date | 真实披露日 |
| financials_shares | period_end（近似） | 无真实披露日 → 已披露局限 |
| namechange（data/research/st_history.parquet） | start/end date 时间轴 | ST 状态 PIT |
| 其余行情表 | n/a | 按 T 日收盘可得 |

## 3. 质量断言（既有证据，不重复验证）

| 断言 | 证据 |
|---|---|
| 17 年 factor_values 列集合一致（550 列） | `_schema_gate()`；`data_structure_contract.py --check` PASS |
| factor_values date 为 Date 类型 | 2025.parquet schema |
| fuyao 真实凭据取数 12 行 12/12 逐位一致，max diff 0.0 | out/r77f_fuyao_real_fetch.json |
| 财务 PIT：5 表 announce_date>cut 扰动后 543 因子差异 0 | out/pit_input_perturb.json（financials_perturbed） |
| ST PIT：namechange 时间轴 → 掩码 53550 格，top50 命中 ST 0/415 期 | out/r77h_st_mask.json |
| 000300.SH 与 Tushare index_daily 逐日一致（4 位小数） | R77c 对拍 |
| eval_v1：2298 行 = 766 因子 × 3 窗口 | out/factor_eval_v1.parquet |

## 4. 刷新 / 失败分支现状（不接 cron）

- 调度：FastAPI 内 apscheduler（09:10 维表、15:35 盘后管道）；**工厂循环不接 cron**（用户 2026-12-30 裁定）。
- 2026-12-30 15:35 管道 sync_instruments 因 tickflow BJ 503 失败（3 次重试后保留原名单）；16:47 `POST /api/pipeline/run` 重跑 succeeded（job 0642653cfa）。
- 财务表有同步 API（POST /api/financials/sync/{table}），**未挂在盘后管道**（手动）；全量约 40 分钟/表。
- `kline_daily` 最新分区可能多出 `quote_ts` 列 → 扫描须 `extra_columns="ignore"`。
- `kline_etf_daily` 仅 2025-08-04 起（337 分区）；`kline_index_daily` 1861 分区（2019-05-06 起）。

## 5. 未验证项（明确标出）

- 各表逐字段 null_rate 是 `field_definitions.json` 的静态记录，未在本轮重算 —— **未验证**。
- 行数取自 parquet 元数据（与真实 count 一致）；**未**逐表做唯一键/日期覆盖重算 —— 见既有断言表。
- `ext_data/ext_auction_scan` 0 分区（空表）—— 未落数据。