# DATA_FIELD_DICTIONARY — R16B 字段字典

> 单一真相源 `registry/field_definitions.json`（24 张表 / 1411 个字段）
> 由 `scripts/r16_field_dictionary.py --generate` 生成；`--check` 断言与 parquet 列集一致。

timezone: **Asia/Shanghai**（全局；epoch 列另见 epoch_unit）

## 数据分层

- **L0** — 源站原样落盘（未标准化 / 未复权）
- **L1** — 标准化日线（复权价、volume=股、amount=元、symbol=CODE.EXCH）
- **L2** — 富化层（+ raw_* / turnover_rate / 涨跌停计数 / quote_ts / 财务）
- **L3** — 按年分片 + PIT 宇宙过滤 + mkt_ret_1d
- **L4** — 因子值面板（内置因子 + uf_* 自定义因子，具体条目数见 FACTOR_DICTIONARY.md）；侧的 ext_data 评分表

## 表清单

| 表 | 层 | 频率 | 去重键 | PIT | 列数 | 路径 |
|---|---|---|---|---|---:|---|
| adj_factor | L1 辅表 | 1d（事件+日频） | symbol,date | n/a | 10 | `data/adj_factor/all.parquet` |
| ext_data/dyn_ic_score | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 3 | `data/ext_data/dyn_ic_score/timeseries/date=*/part.parquet` |
| ext_data/ext_auction_scan | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 0 | `data/ext_data/ext_auction_scan/timeseries/date=*/part.parquet` |
| ext_data/ext_gn_ths | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 5 | `data/ext_data/ext_gn_ths/part.parquet` |
| ext_data/ext_hy_ths | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 5 | `data/ext_data/ext_hy_ths/part.parquet` |
| ext_data/hb_backtest_runs | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 11 | `data/ext_data/hb_backtest_runs/part.parquet` |
| ext_data/hb_candidates | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 14 | `data/ext_data/hb_candidates/part.parquet` |
| ext_data/hb_factor_eval | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 20 | `data/ext_data/hb_factor_eval/part.parquet` |
| ext_data/hb_factor_values | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 545 | `data/ext_data/hb_factor_values/part.parquet` |
| ext_data/hb_progress | L4 侧表 | 1d（按日分区） | symbol,date | n/a | 8 | `data/ext_data/hb_progress/part.parquet` |
| factor_values | L4 | 1d | symbol,date | n/a | 552 | `data/factor_values/{year}.parquet` |
| factor_values_mid | L4 | 1d | symbol,date | n/a | 101 | `data/factor_values_mid/{year}.parquet` |
| financials_balance_sheet | L2 财务 | 1q+event | symbol,period_end,announce_date | announce_date(真实披露日) | 11 | `data/financials/balance_sheet/part.parquet` |
| financials_cash_flow | L2 财务 | 1q+event | symbol,period_end,announce_date | announce_date(真实披露日) | 9 | `data/financials/cash_flow/part.parquet` |
| financials_income | L2 财务 | 1q+event | symbol,period_end,announce_date | announce_date(真实披露日) | 16 | `data/financials/income/part.parquet` |
| financials_metrics | L2 财务 | 1q+event | symbol,period_end,announce_date | announce_date(真实披露日) | 16 | `data/financials/metrics/part.parquet` |
| financials_shares | L2 财务 | 1q+event | symbol,period_end,announce_date | period_end(近似，非真实披露日) | 4 | `data/financials/shares/part.parquet` |
| instruments | L0 维表 | 静态维表（日更） | symbol | n/a | 13 | `data/instruments/instruments.parquet` |
| kline_daily | L1 | 1d | symbol,date | n/a | 9 | `data/kline_daily/date=*/part.parquet` |
| kline_daily_enriched | L2 | 1d | symbol,date | n/a | 15 | `data/kline_daily_enriched/date=*/part.parquet` |
| kline_daily_raw | L0 | 1d | symbol,date | n/a | 11 | `data/kline_daily_raw/date=*/part.parquet` |
| kline_etf_daily | L1(ETF) | 1d | symbol,date | n/a | 8 | `data/kline_etf_daily/date=*/part.parquet` |
| kline_index_daily | L1(指数) | 1d | symbol,date | n/a | 9 | `data/kline_index_daily/date=*/part.parquet` |
| yearly | L3 | 1d | symbol,date | n/a | 16 | `data/yearly/{year}.parquet` |


## adj_factor

layer=`L1 辅表` · frequency=1d（事件+日频） · dedup_key=symbol,date · pit=n/a · adjust_basis=既有源站累积 adj_factor 也有派生 ex_factor · missing=覆盖全市场约 15,013,848 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L1 辅表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| trade_date | Date | - | - | L1 辅表 | 源站交易日（L0 原样保留） |  | 0 | Y |  | date | 已审计 | r16b.1 |
| date | Date | - | - | L1 辅表 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| adj_factor | Float64 | - | 源站累积因子（单调递增） | L1 辅表 | 源站累积复权因子（原样保留） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| ex_factor | Float64 | - | 逐事件因子（除权日归一重置为 1.0） | L1 辅表 | 派生事件复权比值 = adj_factor / 上次除权前值 | adj_factor 按事件段归一 | 0 | Y |  |  | 已审计 | r16b.1 |
| dividend | Float64 | - | - | L1 辅表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| bonus | Float64 | - | - | L1 辅表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| allot | Float64 | - | - | L1 辅表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| allot_price | Float64 | - | - | L1 辅表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| prev_close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1 辅表 | 前收盘价（复权序列内） |  | 1 | Y |  | std_prev_close | 已审计 | r16b.1 |

## ext_data/dyn_ic_score

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=按日期分区；缺失日期=无数据

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| score | Float64 | - | - | L4 侧表 | 扩展评分（ext_data 表写入；策略按其排名/选股） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| code | String | - | - | L4 侧表 | 6 位证券代码（无后缀） |  | 0 | Y |  |  | 已审计 | r16b.1 |

## ext_data/ext_auction_scan

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=按日期分区；缺失日期=无数据

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|

## ext_data/ext_gn_ths

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| 股票代码 | String | - | - | L4 侧表 | 同花顺原始股票代码 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| 股票简称 | String | - | - | L4 侧表 | 同花顺股票简称 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| 所属概念 | String | - | - | L4 侧表 | 同花顺概念板块 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| code | String | - | - | L4 侧表 | 6 位证券代码（无后缀） |  | 0 | Y |  |  | 已审计 | r16b.1 |

## ext_data/ext_hy_ths

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| 股票代码 | String | - | - | L4 侧表 | 同花顺原始股票代码 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| 股票简称 | String | - | - | L4 侧表 | 同花顺股票简称 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| 所属同花顺行业 | String | - | - | L4 侧表 | 同花顺行业分类 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| code | String | - | - | L4 侧表 | 6 位证券代码（无后缀） |  | 0 | Y |  |  | 已审计 | r16b.1 |

## ext_data/hb_backtest_runs

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| strategy | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| start | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| end | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| annual_return | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| max_drawdown | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| sharpe | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| n_trades | Int64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| total_return | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| win_rate | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| created_at | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |

## ext_data/hb_candidates

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| round | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| name | String | - | - | L4 侧表 | 证券简称 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| oos_start | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_end | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_cagr | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_calmar | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_sharpe | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_mdd | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| oos_calmar_min | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| p_vs_base | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| p_vs_c20 | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| p_value | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| p_field | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |

## ext_data/hb_factor_eval

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| factor | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| kind | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| window | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| ic_mean | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| rank_ic_mean | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| ic_ir | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| rank_ic_ir | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| ic_pos | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| cover_rate | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| n_dates | Int64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| turnover_proxy | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| g1_ann | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| g3_ann | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| g5_ann | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| group_monotonic | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| ls_mean | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| ls_t | Float64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| eval_version | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| status | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |

## ext_data/hb_factor_values

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 侧表 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 侧表 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 侧表 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 侧表 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L4 侧表 | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L4 侧表 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| raw_close | Float64 | 元 | 未复权 | L4 侧表 | 未复权收盘价（源站原始价） |  | 0 | Y |  | std_raw_close | 已审计 | r16b.1 |
| raw_high | Float64 | 元 | 未复权 | L4 侧表 | 未复权最高价 |  | 0 | Y |  | std_raw_high | 已审计 | r16b.1 |
| raw_low | Float64 | 元 | 未复权 | L4 侧表 | 未复权最低价 |  | 0 | Y |  | std_raw_low | 已审计 | r16b.1 |
| turnover_rate | Float64 | % | - | L4 侧表 | 换手率（百分比；5.0=5%） | volume(股) / float_shares(股) * 100（float_shares 由 financials_shares 万股×1e4 按 announce_date 因果对齐） | 0 | Y |  | std_turnover_rate | 已审计 | r16b.1 |
| consecutive_limit_ups | Float64 | 天 | - | L4 侧表 | 连续涨停天数（0=非涨停） |  | 0 | Y |  | std_consecutive_limit_ups | 已审计 | r16b.1 |
| consecutive_limit_downs | Float64 | 天 | - | L4 侧表 | 连续跌停天数（0=非跌停） |  | 0 | Y |  | std_consecutive_limit_downs | 已审计 | r16b.1 |
| mkt_ret_1d | Float64 | 比例 | - | L4 侧表 | 全市场等权均价日收益（按 date 截面均价后 shift(1)） | mean(close over date) / shift(1) - 1 | 1 | Y |  | std_mkt_ret_1d | 已审计 | r16b.1 |
| prev_close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 侧表 | 前收盘价（复权序列内） |  | 1 | Y |  | std_prev_close | 已审计 | r16b.1 |
| ma5 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma5 | factor_values[ma5] | 0 | Y | NaN=暖机不足/无数据 | ma5 | 值级审计 | 1 |
| ma10 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma10 | factor_values[ma10] | 0 | Y | NaN=暖机不足/无数据 | ma10 | 值级审计 | 1 |
| ma20 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma20 | factor_values[ma20] | 0 | Y | NaN=暖机不足/无数据 | ma20 | 值级审计 | 1 |
| ma30 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma30 | factor_values[ma30] | 0 | Y | NaN=暖机不足/无数据 | ma30 | 值级审计 | 1 |
| ma60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma60 | factor_values[ma60] | 0 | Y | NaN=暖机不足/无数据 | ma60 | 值级审计 | 1 |
| ema5 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema5 | factor_values[ema5] | 0 | Y | NaN=暖机不足/无数据 | ema5 | 值级审计 | 1 |
| ema10 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema10 | factor_values[ema10] | 0 | Y | NaN=暖机不足/无数据 | ema10 | 值级审计 | 1 |
| ema20 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema20 | factor_values[ema20] | 0 | Y | NaN=暖机不足/无数据 | ema20 | 值级审计 | 1 |
| ema30 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema30 | factor_values[ema30] | 0 | Y | NaN=暖机不足/无数据 | ema30 | 值级审计 | 1 |
| ema60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema60 | factor_values[ema60] | 0 | Y | NaN=暖机不足/无数据 | ema60 | 值级审计 | 1 |
| vol_ma5 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_ma5 | factor_values[vol_ma5] | 0 | Y | NaN=暖机不足/无数据 | vol_ma5 | 值级审计 | 1 |
| vol_ma10 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_ma10 | factor_values[vol_ma10] | 0 | Y | NaN=暖机不足/无数据 | vol_ma10 | 值级审计 | 1 |
| high_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 high_60d | factor_values[high_60d] | 0 | Y | NaN=暖机不足/无数据 | high_60d | 值级审计 | 1 |
| low_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 low_60d | factor_values[low_60d] | 0 | Y | NaN=暖机不足/无数据 | low_60d | 值级审计 | 1 |
| macd_dif | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_dif | factor_values[macd_dif] | 0 | Y | NaN=暖机不足/无数据 | macd_dif | 值级审计 | 1 |
| boll_upper | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 boll_upper | factor_values[boll_upper] | 0 | Y | NaN=暖机不足/无数据 | boll_upper | 值级审计 | 1 |
| boll_lower | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 boll_lower | factor_values[boll_lower] | 0 | Y | NaN=暖机不足/无数据 | boll_lower | 值级审计 | 1 |
| macd_dea | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_dea | factor_values[macd_dea] | 0 | Y | NaN=暖机不足/无数据 | macd_dea | 值级审计 | 1 |
| macd_hist | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_hist | factor_values[macd_hist] | 0 | Y | NaN=暖机不足/无数据 | macd_hist | 值级审计 | 1 |
| kdj_k | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 kdj_k | factor_values[kdj_k] | 0 | Y | NaN=暖机不足/无数据 | kdj_k | 值级审计 | 1 |
| kdj_d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 kdj_d | factor_values[kdj_d] | 0 | Y | NaN=暖机不足/无数据 | kdj_d | 值级审计 | 1 |
| kdj_j | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 kdj_j | factor_values[kdj_j] | 0 | Y | NaN=暖机不足/无数据 | kdj_j | 值级审计 | 1 |
| atr_14 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 atr_14 | factor_values[atr_14] | 0 | Y | NaN=暖机不足/无数据 | atr_14 | 值级审计 | 1 |
| vol_ratio_5d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_ratio_5d | factor_values[vol_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | vol_ratio_5d | 值级审计 | 1 |
| momentum_5d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_5d | factor_values[momentum_5d] | 0 | Y | NaN=暖机不足/无数据 | momentum_5d | 值级审计 | 1 |
| momentum_10d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_10d | factor_values[momentum_10d] | 0 | Y | NaN=暖机不足/无数据 | momentum_10d | 值级审计 | 1 |
| momentum_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_20d | factor_values[momentum_20d] | 0 | Y | NaN=暖机不足/无数据 | momentum_20d | 值级审计 | 1 |
| momentum_30d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_30d | factor_values[momentum_30d] | 0 | Y | NaN=暖机不足/无数据 | momentum_30d | 值级审计 | 1 |
| momentum_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_60d | factor_values[momentum_60d] | 0 | Y | NaN=暖机不足/无数据 | momentum_60d | 值级审计 | 1 |
| change_pct | Float64 | 比例 | - | L4 侧表 | 日涨跌幅（小数，0.05=5%；= close/prev_close-1） | factor_values[change_pct] | 0 | Y | NaN=暖机不足/无数据 | change_pct | 值级审计 | 1 |
| change_amount | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 change_amount | factor_values[change_amount] | 0 | Y | NaN=暖机不足/无数据 | change_amount | 值级审计 | 1 |
| amplitude | Float64 | 比例 | - | L4 侧表 | 振幅（小数；= (high-low)/prev_close） | factor_values[amplitude] | 0 | Y | NaN=暖机不足/无数据 | amplitude | 值级审计 | 1 |
| annual_vol_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 annual_vol_20d | factor_values[annual_vol_20d] | 0 | Y | NaN=暖机不足/无数据 | annual_vol_20d | 值级审计 | 1 |
| rsi_6 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 rsi_6 | factor_values[rsi_6] | 0 | Y | NaN=暖机不足/无数据 | rsi_6 | 值级审计 | 1 |
| rsi_14 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 rsi_14 | factor_values[rsi_14] | 0 | Y | NaN=暖机不足/无数据 | rsi_14 | 值级审计 | 1 |
| rsi_24 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 rsi_24 | factor_values[rsi_24] | 0 | Y | NaN=暖机不足/无数据 | rsi_24 | 值级审计 | 1 |
| uf_acad_l_ami | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ((ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).abs() / ctx.col("amount").clip(lower_bound=1)).rolling_mean(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Acd-l_ami | 值级审计 | 1 |
| uf_acad_l_dtva | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_mean(252).over("symbol").clip(lower_bound=1).log() | 252 | Y | NaN=暖机不足/无数据 | Acd-l_dtva | 值级审计 | 1 |
| uf_acad_l_dtvm | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_mean(21).over("symbol").clip(lower_bound=1).log() | 21 | Y | NaN=暖机不足/无数据 | Acd-l_dtvm | 值级审计 | 1 |
| uf_acad_l_size | Float64 | 无量纲 | - | L4 侧表 | 学术 l_size: log(流通市值) [circ_cap 由 amount×100/turnover 推导, 已验证平安银行 ±7%] | ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0).log() | 0 | Y | NaN=暖机不足/无数据 | Acd-l_size | 值级审计 | 1 |
| uf_acad_l_size3 | Float64 | 无量纲 | - | L4 侧表 | 学术 l_size3: log(circ_cap)^3 | ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0).log() ** 3 | 0 | Y | NaN=暖机不足/无数据 | Acd-l_size3 | 值级审计 | 1 |
| uf_acad_l_turna | Float64 | 无量纲 | - | L4 侧表 | 学术 l_turna: log(年化换手) [amount/circ_cap rolling 252] | (ctx.col("amount") / ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0)).rolling_mean(252).over("symbol").clip(lower_bound=1e-9).log() | 252 | Y | NaN=暖机不足/无数据 | Acd-l_turna | 值级审计 | 1 |
| uf_acad_l_turnm | Float64 | 无量纲 | - | L4 侧表 | 学术 l_turnm: log(月化换手) [amount/circ_cap rolling 21] | (ctx.col("amount") / ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0)).rolling_mean(21).over("symbol").clip(lower_bound=1e-9).log() | 21 | Y | NaN=暖机不足/无数据 | Acd-l_turnm | 值级审计 | 1 |
| uf_acad_l_vdtv | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_std(120).over("symbol").clip(lower_bound=1).log() | 120 | Y | NaN=暖机不足/无数据 | Acd-l_vdtv | 值级审计 | 1 |
| uf_acad_p_52w | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").rolling_max(252).over("symbol")) | 252 | Y | NaN=暖机不足/无数据 | Acd-p_52w | 值级审计 | 1 |
| uf_acad_p_m1 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(42).over("symbol") - 1) | 42 | Y | NaN=暖机不足/无数据 | Acd-p_m1 | 值级审计 | 1 |
| uf_acad_p_m11 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(252).over("symbol") - 1) | 252 | Y | NaN=暖机不足/无数据 | Acd-p_m11 | 值级审计 | 1 |
| uf_acad_p_m24 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(525).over("symbol") - 1) | 525 | Y | NaN=暖机不足/无数据 | Acd-p_m24 | 值级审计 | 1 |
| uf_acad_p_m3 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(84).over("symbol") - 1) | 84 | Y | NaN=暖机不足/无数据 | Acd-p_m3 | 值级审计 | 1 |
| uf_acad_p_m6 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(147).over("symbol") - 1) | 147 | Y | NaN=暖机不足/无数据 | Acd-p_m6 | 值级审计 | 1 |
| uf_acad_p_mchg | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | ((ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(147).over("symbol") - 1) - (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(273).over("symbol") - 1)) | 273 | Y | NaN=暖机不足/无数据 | Acd-p_mchg | 值级审计 | 1 |
| uf_acad_p_mdr | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).rolling_max(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Acd-p_mdr | 值级审计 | 1 |
| uf_acad_p_season | Int64 | 无量纲 | - | L4 侧表 | 学术因子 p_season: 12月=1 (季节效应), 依赖 date 列 | (ctx.col("date").dt.month() == 12).cast(pl.Int8) | 0 | Y | NaN=暖机不足/无数据 | Acd-p_season | 值级审计 | 1 |
| uf_acad_r_tv | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).rolling_std(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | Acd-r_tv | 值级审计 | 1 |
| uf_alph_alpha026_v2 | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | v = ctx.col("volume")
h = ctx.col("high")
rv = v.rank().over("date") / v.count().over("date")
rh = h.rank().over("date") / h.count().over("date")
mxy0 = (rv * rh).rolling_mean(5, min_samples=3).over("symbol")
mx0 = rv.rolling_mean(5, min_samples=3).over("symbol")
my0 = rh.rolling_mean(5, min_samples=3).over("symbol")
sx0 = rv.rolling_std(5, min_samples=3, ddof=0).over("symbol")
sy0 = rh.rolling_std(5, min_samples=3, ddof=0).over("symbol")
c5 = (mxy0 - mx0 * my0) / (sx0 * sy0)
raw = -1 * c5.rolling_max(3, min_samples=2).over("symbol")
raw
 | 5 | Y | NaN=暖机不足/无数据 | A2-alpha026_v2 | 静态审计 | 1 |
| uf_csr_open | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) | rank(open) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_开盘 | 未审计 | 1 |
| uf_csr_volume | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(volume) | rank(volume) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_成交量 | 未审计 | 1 |
| uf_csr_low | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(low) | rank(low) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_最低 | 未审计 | 1 |
| uf_alpha101_007 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume, 20) < volume, -1 * ts_rank(abs(ts_delta(close, 7)), 60) * sign(ts_delta(close, 7)), -1) | if_else(ts_mean(volume, 20) < volume, -1 * ts_rank(abs(ts_delta(close, 7)), 60) * sign(ts_delta(close, 7)), -1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_007 放量反转 | 未审计 | 1 |
| uf_alpha101_009 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0 < ts_min(ts_delta(close, 1), 5), ts_delta(close, 1), if_else(ts_max(ts_delta(close, 1), 5) < 0, ts_delta(close | if_else(0 < ts_min(ts_delta(close, 1), 5), ts_delta(close, 1), if_else(ts_max(ts_delta(close, 1), 5) < 0, ts_delta(close, 1), -ts_delta(close, 1))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_009 短期动量 | 未审计 | 1 |
| uf_alpha101_010 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/alpha/alpha010.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
d1 = c - c.shift(1).over("symbol")
mx = d1.rolling_max(4, min_samples=4).over("symbol")
mn = d1.rolling_min(4, min_samples=4).over("symbol")
pl.when(mx < 0.0).then(d1).otherwise(pl.when(mn > 0.0).then(d1).otherwise(-1.0 * d1)) | 4 | Y | NaN=暖机不足/无数据 | Alpha010 趋势确认变化 | 值级审计 | 1 |
| uf_alpha101_012 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：sign(ts_delta(volume,1)) * (-1 * ts_delta(close,1)) | sign(ts_delta(volume,1)) * (-1 * ts_delta(close,1)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_012 量价方向 | 未审计 | 1 |
| uf_csr_close | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 两段注册试验 | rank(close) | 0 | Y | NaN=暖机不足/无数据 | 收盘截面排名 | 值级审计 | 1 |
| uf_csr_high | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high) | rank(high) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_最高 | 未审计 | 1 |
| uf_alpha101_018 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close - open), 5) + (close - open) + ts_corr(close, open, 10)) | -1 * rank(ts_std(abs(close - open), 5) + (close - open) + ts_corr(close, open, 10)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_018 日内反转 | 未审计 | 2 |
| uf_alpha101_019 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * sign(close - ts_delay(close, 7) + ts_delta(close, 7))) * (1 + rank(1 + ts_sum(change_pct, 250))) | (-1 * sign(close - ts_delay(close, 7) + ts_delta(close, 7))) * (1 + rank(1 + ts_sum(change_pct, 250))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_019 长期反转 | 未审计 | 1 |
| uf_alpha101_020 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(open - ts_delay(high, 1))) * rank(open - ts_delay(close, 1)) * rank(open - ts_delay(low, 1)) | (-1 * rank(open - ts_delay(high, 1))) * rank(open - ts_delay(close, 1)) * rank(open - ts_delay(low, 1)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_020 跳空反转 | 未审计 | 1 |
| uf_alpha101_021 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_sum(close,8)/8 + ts_std(close,8) < ts_sum(close,2)/2, -1, if_else(ts_sum(close,2)/2 < ts_sum(close,8)/8 - ts_ | if_else(ts_sum(close,8)/8 + ts_std(close,8) < ts_sum(close,2)/2, -1, if_else(ts_sum(close,2)/2 < ts_sum(close,8)/8 - ts_std(close,8), 1, if_else(volume/ts_mean(amount,20) >= 1, 1, -1))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_021 波动动量切换 | 未审计 | 1 |
| uf_alpha101_028 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale(ts_corr(ts_mean(volume, 20), low, 5) + (high + low) / 2 - close) | scale(ts_corr(ts_mean(volume, 20), low, 5) + (high + low) / 2 - close) | 0 | Y | NaN=暖机不足/无数据 | A101-28 | 未审计 | 1 |
| uf_alpha101_030 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(1 - rank(sign(ts_delta(close,1)) + sign(ts_delta(close,2)) + sign(ts_delta(close,3)))) * ts_sum(volume, 5) / ts_sum(vol | (1 - rank(sign(ts_delta(close,1)) + sign(ts_delta(close,2)) + sign(ts_delta(close,3)))) * ts_sum(volume, 5) / ts_sum(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_030 量能方向 | 未审计 | 1 |
| uf_alpha101_032 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale((ts_sum(close, 7) / 7 - close)) + 20 * scale(ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230)) | scale((ts_sum(close, 7) / 7 - close)) + 20 * scale(ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230)) | 0 | Y | NaN=暖机不足/无数据 | A101-32 | 未审计 | 1 |
| uf_alpha101_034 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((1 - rank(ts_std(change_pct, 2) / ts_std(change_pct, 5))) + (1 - rank(ts_delta(close, 1)))) | rank((1 - rank(ts_std(change_pct, 2) / ts_std(change_pct, 5))) + (1 - rank(ts_delta(close, 1)))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_034 波动比反转 | 未审计 | 1 |
| uf_alpha101_036 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：2.21 * rank(ts_corr((close - open), ts_delay(volume, 1), 15)) + 0.7 * rank(open - close) + 0.73 * rank(ts_rank(ts_delay( | 2.21 * rank(ts_corr((close - open), ts_delay(volume, 1), 15)) + 0.7 * rank(open - close) + 0.73 * rank(ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5)) + rank(abs(ts_corr((amount / (volume * 100)), ts_mean(volume, 20), 6))) + 0.6 * rank((ts_sum(close, 200) / 200 - open) * (close - open)) | 0 | Y | NaN=暖机不足/无数据 | A101-36 | 未审计 | 1 |
| uf_alpha101_037 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_delay(open - close, 1), close, 200)) + rank(open - close) | rank(ts_corr(ts_delay(open - close, 1), close, 200)) + rank(open - close) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_037 开收时序 | 未审计 | 1 |
| uf_alpha101_038 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_rank(close, 10)) * rank(close / open) | -1 * rank(ts_rank(close, 10)) * rank(close / open) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_038 收盘反转 | 未审计 | 1 |
| uf_alpha101_039 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9)))) * (1 + rank(ts_sum(change_pct, | -1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9)))) * (1 + rank(ts_sum(change_pct, 250))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_039 缩量反转 | 未审计 | 1 |
| uf_alpha101_045 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 2) * rank(ts_corr(ts_sum(close, 5), ts_sum(clos | -1 * (rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 2) * rank(ts_corr(ts_sum(close, 5), ts_sum(close, 20), 2))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_045 量价多层 | 未审计 | 1 |
| uf_alpha101_049 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 [repair2: per-symbol grouping] | c = ctx.col("close")
cond = ((c.shift(20).over("symbol") - c.shift(10).over("symbol")) / 10 - (c.shift(10).over("symbol") - c) / 10) < -0.1
pl.when(cond).then(1.0).otherwise(-1.0 * (c - c.shift(1).over("symbol"))) | 20 | Y | NaN=暖机不足/无数据 | ALPHA101_049 | 值级审计 | 1 |
| uf_alpha101_051 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/alpha/alpha051.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
p10 = c.shift(10).over("symbol")
p20 = c.shift(20).over("symbol")
p1 = c.shift(1).over("symbol")
sa = (p20 - p10) / 10.0
sb = (p10 - c) / 10.0
cur = sa - sb
pl.when(cur < -0.05).then(1.0).otherwise(-1.0 * (c - p1)) | 20 | Y | NaN=暖机不足/无数据 | Alpha051 曲率反转 | 值级审计 | 1 |
| uf_alpha101_052 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：((-1 * ts_min(low, 5) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum(change_pct, 240) - ts_sum(change_pct, 20)) / 220)) * | ((-1 * ts_min(low, 5) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum(change_pct, 240) - ts_sum(change_pct, 20)) / 220)) * ts_rank(volume, 5) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_052 低点动量 | 未审计 | 1 |
| uf_alpha101_053 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_delta(((close - low) - (high - close)) / (close - low), 9) | -1 * ts_delta(((close - low) - (high - close)) / (close - low), 9) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_053 收盘位置 | 未审计 | 1 |
| uf_alpha101_054 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ((low - close) * (power(open,4) * open)) / ((low - high) * (power(close,4) * close)) | -1 * ((low - close) * (power(open,4) * open)) / ((low - high) * (power(close,4) * close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_054 位置反转 | 未审计 | 1 |
| uf_alpha101_060 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ( 2 * scale(rank(((close - low) - (high - close)) / (high - low) * volume)) - scale(rank(ts_argmax(close, 10))) ) | -1 * ( 2 * scale(rank(((close - low) - (high - close)) / (high - low) * volume)) - scale(rank(ts_argmax(close, 10))) ) | 0 | Y | NaN=暖机不足/无数据 | A101-60 | 未审计 | 1 |
| uf_csr_adv15 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 15)) | rank(ts_mean(amount, 15)) | 0 | Y | NaN=暖机不足/无数据 | 中间_15日均额排名 | 未审计 | 1 |
| uf_alpha101_084 | Float64 | 无量纲 | - | L4 侧表 | 由 factorlib/alpha/alpha084.py 等价改写，与其 compute() 逐值一致 (med_rel=0) | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
mx = vw.rolling_max(15, min_samples=15).over("symbol")
d = vw - mx
(((d).rolling_rank(21, method="average", min_samples=21).over("symbol") - 1.0) / 20.0) | 21 | Y | NaN=暖机不足/无数据 | Alpha084 VWAP距高点时序排名 | 值级审计 | 1 |
| uf_csr_adv30 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 30)) | rank(ts_mean(amount, 30)) | 0 | Y | NaN=暖机不足/无数据 | 中间_30日均额排名 | 未审计 | 1 |
| uf_alpha101_099 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum((high + low) / 2, 20), ts_sum(ts_mean(amount, 60), 20), 9)) < rank(ts_corr(low, volume, 6)), | if_else(rank(ts_corr(ts_sum((high + low) / 2, 20), ts_sum(ts_mean(amount, 60), 20), 9)) < rank(ts_corr(low, volume, 6)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_099 均价量额 | 未审计 | 1 |
| uf_alpha_custom_kurt_filter | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/alpha/alpha_custom_kurt_filter.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
p = c.shift(1).over("symbol")
r = c / p - 1.0
r.rolling_kurtosis(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | Alpha 峰度过滤 | 值级审计 | 1 |
| uf_alpha_custom_zscore_5d | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/alpha/alpha_custom_zscore_5d.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
m = c.rolling_mean(5, min_samples=5).over("symbol")
s = c.rolling_std(5, min_samples=5).over("symbol")
-1.0 * (c - m) / s | 5 | Y | NaN=暖机不足/无数据 | Alpha 5日 zscore 反转 | 值级审计 | 1 |
| uf_csr_adv40 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 40)) | rank(ts_mean(amount, 40)) | 0 | Y | NaN=暖机不足/无数据 | 40日成交额截面rank | 未审计 | 1 |
| uf_csr_adv60 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 60)) | rank(ts_mean(amount, 60)) | 0 | Y | NaN=暖机不足/无数据 | 60日成交额截面rank | 未审计 | 1 |
| uf_csr_mv15 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 15)) | rank(ts_mean(volume, 15)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv15 | 未审计 | 1 |
| uf_csr_mv40 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 40)) | rank(ts_mean(volume, 40)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv40 | 未审计 | 1 |
| uf_csr_mv50 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 50)) | rank(ts_mean(volume, 50)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv50 | 未审计 | 1 |
| uf_csr_mv60 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 60)) | rank(ts_mean(volume, 60)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv60 | 未审计 | 1 |
| uf_csr_mv80 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 80)) | rank(ts_mean(volume, 80)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv80 | 未审计 | 1 |
| uf_csr_returns | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(change_pct) | rank(change_pct) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_日涨幅 | 未审计 | 1 |
| uf_csr_stochk | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)) * 100) | rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)) * 100) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_stochk | 未审计 | 1 |
| uf_gith_coskew60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | Git-coskew60 共偏度 = E[r_i·m²]/E[m²], m=全市场等权均价日收益(面板列 mkt_ret_1d, 按日期序列计算规避个股停牌错位) | m2 = ctx.col("mkt_ret_1d") * ctx.col("mkt_ret_1d")
r = ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1
erm2 = (r * m2).rolling_mean(60, min_samples=60).over("symbol")
em2 = m2.rolling_mean(60, min_samples=60).over("symbol")
pl.when(em2 > 0).then(erm2 / em2).otherwise(None) | 60 | Y | NaN=暖机不足/无数据 | Git-coskew60 | 值级审计 | 2 |
| uf_gith_efficiency_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | num = ctx.col("close").diff(20).over("symbol").abs().over("symbol")
den = ctx.col("close").diff(1).over("symbol").abs().rolling_sum(20).over("symbol")
(num / (den + 1e-12)) | 20 | Y | NaN=暖机不足/无数据 | Git-efficiency_ratio | 值级审计 | 1 |
| uf_gith_fractal_dimension | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
n = 20
hr = h.rolling_max(n, min_samples=n).over("symbol") - l.rolling_min(n, min_samples=n).over("symbol")
leg = ((1.0 / n) ** 2 + (c.diff(1).over("symbol") / (hr + 1e-9)) ** 2).sqrt()
tot = leg.rolling_sum(n, min_samples=n).over("symbol")
pl.when(tot > 0).then(1.0 + (tot.log() + 0.5772156649 * n) / n).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | Git-fractal_dimension | 值级审计 | 1 |
| uf_gith_hl_52w_disposition | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ((ctx.col("close") - ctx.col("low").rolling_min(252).over("symbol"))
                     / (ctx.col("high").rolling_max(252).over("symbol") - ctx.col("low").rolling_min(252).over("symbol") + 1e-9)) | 252 | Y | NaN=暖机不足/无数据 | Git-hl_52w_disposition | 值级审计 | 1 |
| uf_gith_idiovola_clmx | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | v_absret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0).abs()
v_absret_lag = v_absret.shift(1).over("symbol")
v_absret_lag.rolling_std(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | Git-idiovola_clmx | 值级审计 | 1 |
| uf_gith_kurt21_returns | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_kurtosis(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-kurt21_returns | 值级审计 | 3 |
| uf_gith_maxret_bcw | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_max(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-maxret_bcw | 值级审计 | 1 |
| uf_gith_mom12m_jt | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(252).over("symbol") - 1.0) | 252 | Y | NaN=暖机不足/无数据 | Git-mom12m_jt | 值级审计 | 1 |
| uf_gith_overnight_intraday_spread | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | (ctx.col("close") / ctx.col("open") - ctx.col("open") / ctx.col("close").shift(1).over("symbol")) | 1 | Y | NaN=暖机不足/无数据 | Git-overnight_intraday_spread | 值级审计 | 1 |
| uf_gith_pvcorr_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | c = ctx.col("close")
v = ctx.col("volume")
r = c / c.shift(1).over("symbol") - 1
vc = v / v.shift(1).over("symbol") - 1
rl = r.shift(1).over("symbol")
vl = vc.shift(1).over("symbol")
pl.rolling_corr(rl, vl, window_size=21, min_samples=21).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | Git-pvcorr_21 | 值级审计 | 3 |
| uf_gith_resmom_6m | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | GitHub resmom_6m: 个股6月残余动量 (动量-市场截面均值) [warmup ~127d] \| 2026-12-13 改为分步物化: 原单表达式形式在 polars 中形成嵌套窗口(截面 over 套时序窗口), 静默返回全 null。 | mom = ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(126).over("symbol") - 1.0
mom - mom.mean().over("date") | 126 | Y | NaN=暖机不足/无数据 | Git-resmom_6m | 静态审计 | 1 |
| uf_gith_skew21_lottery | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_skew(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-skew21_lottery | 值级审计 | 1 |
| uf_gith_winner_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 30日上涨占比 (sum_horizontal 30 项展开为单表达式) | c = ctx.col("close")
((c < c.shift(1).over("symbol")).cast(pl.Float64) + (c < c.shift(2).over("symbol")).cast(pl.Float64) + (c < c.shift(3).over("symbol")).cast(pl.Float64) + (c < c.shift(4).over("symbol")).cast(pl.Float64) + (c < c.shift(5).over("symbol")).cast(pl.Float64) + (c < c.shift(6).over("symbol")).cast(pl.Float64) + (c < c.shift(7).over("symbol")).cast(pl.Float64) + (c < c.shift(8).over("symbol")).cast(pl.Float64) + (c < c.shift(9).over("symbol")).cast(pl.Float64) + (c < c.shift(10).over("symbol")).cast(pl.Float64) + (c < c.shift(11).over("symbol")).cast(pl.Float64) + (c < c.shift(12).over("symbol")).cast(pl.Float64) + (c < c.shift(13).over("symbol")).cast(pl.Float64) + (c < c.shift(14).over("symbol")).cast(pl.Float64) + (c < c.shift(15).over("symbol")).cast(pl.Float64) + (c < c.shift(16).over("symbol")).cast(pl.Float64) + (c < c.shift(17).over("symbol")).cast(pl.Float64) + (c < c.shift(18).over("symbol")).cast(pl.Float64) + (c < c.shift(19).over("symbol")).cast(pl.Float64) + (c < c.shift(20).over("symbol")).cast(pl.Float64) + (c < c.shift(21).over("symbol")).cast(pl.Float64) + (c < c.shift(22).over("symbol")).cast(pl.Float64) + (c < c.shift(23).over("symbol")).cast(pl.Float64) + (c < c.shift(24).over("symbol")).cast(pl.Float64) + (c < c.shift(25).over("symbol")).cast(pl.Float64) + (c < c.shift(26).over("symbol")).cast(pl.Float64) + (c < c.shift(27).over("symbol")).cast(pl.Float64) + (c < c.shift(28).over("symbol")).cast(pl.Float64) + (c < c.shift(29).over("symbol")).cast(pl.Float64) + (c < c.shift(30).over("symbol")).cast(pl.Float64)) / 30.0 | 30 | Y | NaN=暖机不足/无数据 | winner_ratio 30日上涨占比 | 值级审计 | 1 |
| uf_gtja086 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 > 0.25, -1, if_else((ts_de | if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 > 0.25, -1, if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 < 0, 1, -1 * ts_delta(close, 1))) | 0 | Y | NaN=暖机不足/无数据 | GTJA086 趋势形态反转 | 未审计 | 1 |
| uf_gtja095 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_std(amount, 20)) | rank(ts_std(amount, 20)) | 0 | Y | NaN=暖机不足/无数据 | GTJA095 成交额波动 | 未审计 | 1 |
| uf_gtja_002 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_delta((((close - low) - (high - close)) / (high - low)), 1)) | (-1 * ts_delta((((close - low) - (high - close)) / (high - low)), 1)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-2 | 未审计 | 1 |
| uf_gtja_003 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
inner = pl.when(c > pc).then(pl.min_horizontal(l, pc)).otherwise(pl.max_horizontal(h, pc))
x = pl.when(c == pc).then(0.0).otherwise(c - inner)
x.rolling_sum(6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA_003 | 值级审计 | 1 |
| uf_gtja_004 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
v = ctx.col("volume")
m8 = c.rolling_mean(8, min_samples=8).over("symbol")
s8 = c.rolling_std(8, min_samples=8).over("symbol")
m2 = c.rolling_mean(2, min_samples=2).over("symbol")
mv = v.rolling_mean(20, min_samples=20).over("symbol")
pl.when(m8 + s8 < m2).then(-1.0).when(m2 < m8 - s8).then(1.0).when(v / mv >= 1.0).then(1.0).otherwise(-1.0) | 20 | Y | NaN=暖机不足/无数据 | GTJA004 波动区间择向 | 值级审计 | 1 |
| uf_gtja_006 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(sign(ts_delta((open * 0.85 + high * 0.15), 4))) * -1) | (rank(sign(ts_delta((open * 0.85 + high * 0.15), 4))) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-6 | 未审计 | 1 |
| uf_gtja_008 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(((high+low)/2)*0.2 + (amount / (volume * 100))*0.8, 4) * -1) | rank(ts_delta(((high+low)/2)*0.2 + (amount / (volume * 100))*0.8, 4) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-8 | 未审计 | 1 |
| uf_gtja_009 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 7, 2) | ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 7, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA-9 | 未审计 | 1 |
| uf_gtja_010 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
p = c.shift(1).over("symbol")
r = c / p - 1.0
sd = r.rolling_std(20, min_samples=20).over("symbol")
x = pl.when(r < 0.0).then(sd).otherwise(c)
pl.max_horizontal(x * x, pl.lit(5.0)) | 20 | Y | NaN=暖机不足/无数据 | GTJA010 波动平方下限 | 值级审计 | 1 |
| uf_gtja_011 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum((2*close - low - high) / (high - low) * volume, 6) | ts_sum((2*close - low - high) / (high - low) * volume, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA-11 | 未审计 | 1 |
| uf_gtja_012 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_sum((amount / (volume * 100)),10)/10) * (-1 * rank(abs(close - (amount / (volume * 100))))) | rank(open - ts_sum((amount / (volume * 100)),10)/10) * (-1 * rank(abs(close - (amount / (volume * 100))))) | 0 | Y | NaN=暖机不足/无数据 | GTJA-12 | 未审计 | 1 |
| uf_gtja_014 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 5) | close - ts_delay(close, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-14 | 未审计 | 1 |
| uf_gtja_019 | Float64 | 无量纲 | - | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
p = vw.shift(6).over("symbol")
pl.when(vw < p).then((vw - p) / p).when(vw == p).then(0.0).otherwise((vw - p) / vw) | 6 | Y | NaN=暖机不足/无数据 | GTJA019 VWAP非对称变动 | 值级审计 | 1 |
| uf_gtja_020 | Float64 | 无量纲 | - | L4 侧表 | 补齐缺口 factor_dsl_v3_prev ok | ((amount / (volume * 100)) - ts_delay((amount / (volume * 100)), 6)) / ts_delay((amount / (volume * 100)), 6) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA020 成交额变化 | 值级审计 | 2 |
| uf_gtja_021 | Float64 | 无量纲 | - | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
y = vw.rolling_mean(6, min_samples=6).over("symbol")
(2.5*y.shift(0).over("symbol") + 1.5*y.shift(1).over("symbol") + 0.5*y.shift(2).over("symbol") + -0.5*y.shift(3).over("symbol") + -1.5*y.shift(4).over("symbol") + -2.5*y.shift(5).over("symbol")) / 17.5 | 6 | Y | NaN=暖机不足/无数据 | GTJA021 VWAP回归斜率 | 值级审计 | 1 |
| uf_gtja_022 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma((close - ts_mean(close,6))/ts_mean(close,6) - ts_delay((close - ts_mean(close,6))/ts_mean(close,6), 3), 12, 1) | ts_sma((close - ts_mean(close,6))/ts_mean(close,6) - ts_delay((close - ts_mean(close,6))/ts_mean(close,6), 3), 12, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-22 | 未审计 | 1 |
| uf_gtja_023 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
pc = c.shift(1).over("symbol")
s = c.rolling_std(20).over("symbol")
up = pl.when(c > pc).then(s).otherwise(0.0).ewm_mean(alpha=1/20, adjust=False).over("symbol")
dn = pl.when(c <= pc).then(s).otherwise(0.0).ewm_mean(alpha=1/20, adjust=False).over("symbol")
pl.when((up + dn) > 0).then(up / (up + dn) * 100).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | GTJA_023 | 值级审计 | 1 |
| uf_gtja_024 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 5), 5, 1) | ts_sma(close - ts_delay(close, 5), 5, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-24 | 未审计 | 1 |
| uf_gtja_025 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9))))) * (1 + rank(ts_sum((close /  | (-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9))))) * (1 + rank(ts_sum((close / ts_delay(close, 1) - 1), 250))) | 0 | Y | NaN=暖机不足/无数据 | GTJA-25 | 未审计 | 1 |
| uf_gtja_026 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close, 7) - close) + ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230) | (ts_mean(close, 7) - close) + ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230) | 0 | Y | NaN=暖机不足/无数据 | GTJA-26 | 未审计 | 1 |
| uf_gtja_027 | Float64 | 无量纲 | - | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
p3 = vw.shift(3).over("symbol")
p6 = vw.shift(6).over("symbol")
x = (vw / p3 - 1.0) * 100.0 + (vw / p6 - 1.0) * 100.0
x.ewm_mean(alpha=1.0/12.0, ignore_nulls=True).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA027 SMA12(vwap 3d+6d 动量) | 值级审计 | 1 |
| uf_gtja_029 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 6)) / ts_delay(close, 6) * volume | (close - ts_delay(close, 6)) / ts_delay(close, 6) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA-29 | 未审计 | 1 |
| uf_gtja_031 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 12)) / ts_mean(close, 12) * 100 | (close - ts_mean(close, 12)) / ts_mean(close, 12) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-31 | 未审计 | 1 |
| uf_gtja_033 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(((-1 * ts_min(low, 5)) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum((close / ts_delay(close, 1) - 1), 240) - ts_sum((c | (((-1 * ts_min(low, 5)) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum((close / ts_delay(close, 1) - 1), 240) - ts_sum((close / ts_delay(close, 1) - 1), 20)) / 220)) * ts_rank(volume, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-33 | 未审计 | 1 |
| uf_gtja_034 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 12) / close | ts_mean(close, 12) / close | 0 | Y | NaN=暖机不足/无数据 | GTJA-34 | 未审计 | 1 |
| uf_gtja_035 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(ts_delta(open, 1), 15)), rank(decay_linear(ts_corr(volume, open*0.65 + close*0.35, 17), 7)) ) * - | min( rank(decay_linear(ts_delta(open, 1), 15)), rank(decay_linear(ts_corr(volume, open*0.65 + close*0.35, 17), 7)) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-35 | 未审计 | 1 |
| uf_gtja_037 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank((ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5)) - ts_delay(ts_sum(open, 5) * ts_sum((close / t | -1 * rank((ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5)) - ts_delay(ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5), 10)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-37 | 未审计 | 1 |
| uf_gtja_038 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_mean(high, 20) < high), (-1 * ts_delta(high, 2)), 0) | if_else((ts_mean(high, 20) < high), (-1 * ts_delta(high, 2)), 0) | 0 | Y | NaN=暖机不足/无数据 | GTJA-38 | 未审计 | 1 |
| uf_gtja_039 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta(close, 2), 8)) - rank(decay_linear(ts_corr((amount / (volume * 100))*0.3 + open*0.7, ts_sum( | (rank(decay_linear(ts_delta(close, 2), 8)) - rank(decay_linear(ts_corr((amount / (volume * 100))*0.3 + open*0.7, ts_sum(ts_mean(volume, 180), 37), 14), 12))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-39 | 未审计 | 1 |
| uf_gtja_040 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
a = pl.when(c > pc).then(v).otherwise(0.0).rolling_sum(26).over("symbol")
b = pl.when(c <= pc).then(v).otherwise(0.0).rolling_sum(26).over("symbol")
pl.when(b > 0).then(a / b * 100).otherwise(None) | 26 | Y | NaN=暖机不足/无数据 | GTJA_040 | 值级审计 | 1 |
| uf_gtja_041 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(max(ts_delta((amount / (volume * 100)), 3), 5)) * -1 | rank(max(ts_delta((amount / (volume * 100)), 3), 5)) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-41 | 未审计 | 1 |
| uf_gtja_043 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA_043 | 值级审计 | 1 |
| uf_gtja_044 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(decay_linear(ts_corr(low, ts_mean(volume, 10), 7), 6), 4) + ts_rank(decay_linear(ts_delta((amount / (volume * 10 | ts_rank(decay_linear(ts_corr(low, ts_mean(volume, 10), 7), 6), 4) + ts_rank(decay_linear(ts_delta((amount / (volume * 100)), 3), 10), 15) | 0 | Y | NaN=暖机不足/无数据 | GTJA-44 | 未审计 | 1 |
| uf_gtja_045 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(close*0.6 + open*0.4, 1)) * rank(ts_corr((amount / (volume * 100)), ts_mean(volume, 150), 15)) | rank(ts_delta(close*0.6 + open*0.4, 1)) * rank(ts_corr((amount / (volume * 100)), ts_mean(volume, 150), 15)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-45 | 未审计 | 1 |
| uf_gtja_046 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close,3) + ts_mean(close,6) + ts_mean(close,12) + ts_mean(close,24)) / (4 * close) | (ts_mean(close,3) + ts_mean(close,6) + ts_mean(close,12) + ts_mean(close,24)) / (4 * close) | 0 | Y | NaN=暖机不足/无数据 | GTJA-46 | 未审计 | 1 |
| uf_gtja_048 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(sign(close - ts_delay(close,1)) + sign(ts_delay(close,1) - ts_delay(close,2)) + sign(ts_delay(close,2) - ts_de | -1 * rank(sign(close - ts_delay(close,1)) + sign(ts_delay(close,1) - ts_delay(close,2)) + sign(ts_delay(close,2) - ts_delay(close,3))) * ts_sum(volume,5) / ts_sum(volume,20) | 0 | Y | NaN=暖机不足/无数据 | GTJA-48 | 未审计 | 1 |
| uf_gtja_049 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_del | ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1)))), 12) / (ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1)))), 12) + ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1))), 0), 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_049 下跌区间占比 | 未审计 | 1 |
| uf_gtja_052 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(max(0, high - ts_delay((high+low+close)/3, 1)), 26) / ts_sum(max(0, ts_delay((high+low+close)/3, 1) - low), 26) * | ts_sum(max(0, high - ts_delay((high+low+close)/3, 1)), 26) / ts_sum(max(0, ts_delay((high+low+close)/3, 1) - low), 26) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-52 | 未审计 | 1 |
| uf_gtja_053 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | COUNT 类；修正为按股票分组滚动 | c = ctx.col("close")
up = (c > c.shift(1).over("symbol")).cast(pl.Float64)
up.rolling_sum(12).over("symbol") / 12 * 100 | 12 | Y | NaN=暖机不足/无数据 | GTJA-53 上涨日占比12 | 值级审计 | 2 |
| uf_gtja_054 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close-open) + (close-open), 10) + ts_corr(close, open, 10)) | -1 * rank(ts_std(abs(close-open) + (close-open), 10) + ts_corr(close, open, 10)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-54 | 未审计 | 1 |
| uf_gtja_056 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(ts_sum((high+low)/2, 19), ts_sum(ts_mean(volume,40), 19), 13)) | -1 * rank(ts_corr(ts_sum((high+low)/2, 19), ts_sum(ts_mean(volume,40), 19), 13)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_056 高低量相关负向 | 未审计 | 1 |
| uf_gtja_059 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
inner = pl.when(c > pc).then(pl.min_horizontal(l, pc)).otherwise(pl.max_horizontal(h, pc))
x = pl.when(c == pc).then(0.0).otherwise(c - inner)
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_059 | 值级审计 | 1 |
| uf_gtja_060 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(((close - low) - (high - close)) / (high - low) * volume, 20) | ts_sum(((close - low) - (high - close)) / (high - low) * volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA-60 | 未审计 | 1 |
| uf_gtja_065 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 6) / close | ts_mean(close, 6) / close | 0 | Y | NaN=暖机不足/无数据 | GTJA_065 6日均价/价格 | 未审计 | 1 |
| uf_gtja_066 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 6)) / ts_mean(close, 6) * 100 | (close - ts_mean(close, 6)) / ts_mean(close, 6) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_066 6日乖离率 | 未审计 | 1 |
| uf_gtja_067 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), 0), 24, 1) / ts_sma(abs(close-ts_delay(close,1)), 24, 1) * 100 | ts_sma(max(close-ts_delay(close,1), 0), 24, 1) / ts_sma(abs(close-ts_delay(close,1)), 24, 1) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-67 | 未审计 | 1 |
| uf_gtja_068 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 15, 2) | ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 15, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA-68 | 未审计 | 1 |
| uf_gtja_070 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(amount, 6) | ts_std(amount, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_070 6日成交额标准差 | 未审计 | 1 |
| uf_gtja_071 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 24)) / ts_mean(close, 24) * 100 | (close - ts_mean(close, 24)) / ts_mean(close, 24) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_071 24日乖离率 | 未审计 | 1 |
| uf_gtja_073 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(decay_linear(decay_linear(ts_corr(close, volume, 10), 16), 4), 5) - rank(decay_linear(ts_corr((amount / (vo | -1 * ts_rank(decay_linear(decay_linear(ts_corr(close, volume, 10), 16), 4), 5) - rank(decay_linear(ts_corr((amount / (volume * 100)), ts_mean(volume, 30), 4), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-73 | 未审计 | 1 |
| uf_gtja_076 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(abs(close / ts_delay(close, 1) - 1) / volume, 20) / ts_mean(abs(close / ts_delay(close, 1) - 1) / volume, 20) | ts_std(abs(close / ts_delay(close, 1) - 1) / volume, 20) / ts_mean(abs(close / ts_delay(close, 1) - 1) / volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_076 波动/相对量比 | 未审计 | 1 |
| uf_gtja_077 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(((high+low)/2 + high) - ((amount / (volume * 100)) + high), 20)), rank(decay_linear(ts_corr((high | min( rank(decay_linear(((high+low)/2 + high) - ((amount / (volume * 100)) + high), 20)), rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume, 40), 3), 6)) ) | 0 | Y | NaN=暖机不足/无数据 | GTJA-77 | 未审计 | 1 |
| uf_gtja_078 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：((high+low+close)/3 - ts_mean((high+low+close)/3, 12)) / (0.015 * ts_mean(abs(close - ts_mean((high+low+close)/3, 12)),  | ((high+low+close)/3 - ts_mean((high+low+close)/3, 12)) / (0.015 * ts_mean(abs(close - ts_mean((high+low+close)/3, 12)), 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-78 | 未审计 | 1 |
| uf_gtja_079 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), 0), 12, 1) / ts_sma(abs(close-ts_delay(close,1)), 12, 1) * 100 | ts_sma(max(close-ts_delay(close,1), 0), 12, 1) / ts_sma(abs(close-ts_delay(close,1)), 12, 1) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-79 | 未审计 | 1 |
| uf_gtja_080 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(volume - ts_delay(volume, 5)) / ts_delay(volume, 5) * 100 | (volume - ts_delay(volume, 5)) / ts_delay(volume, 5) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_080 量5日变化率 | 未审计 | 1 |
| uf_gtja_084 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_084 | 值级审计 | 1 |
| uf_gtja_085 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume / ts_mean(volume, 20), 20) * ts_rank(-1 * ts_delta(close, 7), 8) | ts_rank(volume / ts_mean(volume, 20), 20) * ts_rank(-1 * ts_delta(close, 7), 8) | 0 | Y | NaN=暖机不足/无数据 | GTJA-85 | 未审计 | 1 |
| uf_gtja_087 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta((amount / (volume * 100)), 4), 7)) + ts_rank(decay_linear(((low*0.9 + low*0.1) - (amount / ( | (rank(decay_linear(ts_delta((amount / (volume * 100)), 4), 7)) + ts_rank(decay_linear(((low*0.9 + low*0.1) - (amount / (volume * 100))) / (open - (high+low)/2), 11), 7)) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-87 | 未审计 | 1 |
| uf_gtja_091 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(close - ts_max(close, 5)) * rank(ts_corr(ts_mean(volume, 40), low, 5)) | -1 * rank(close - ts_max(close, 5)) * rank(ts_corr(ts_mean(volume, 40), low, 5)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-91 | 未审计 | 1 |
| uf_gtja_092 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_delta(close*0.35 + (amount / (volume * 100))*0.65, 2), 3)), ts_rank(decay_linear(abs(ts_corr(t | max( rank(decay_linear(ts_delta(close*0.35 + (amount / (volume * 100))*0.65, 2), 3)), ts_rank(decay_linear(abs(ts_corr(ts_mean(volume, 180), close, 13)), 5), 15) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-92 | 未审计 | 1 |
| uf_gtja_093 | Float64 | 无量纲 | - | L4 侧表 | 旧库公式 T2 Python 移植 | o = ctx.col("open")
l = ctx.col("low")
po = o.shift(1).over("symbol")
x = pl.when(o >= po).then(0.0).otherwise(pl.max_horizontal(o - l, o - po))
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_093 | 值级审计 | 1 |
| uf_gtja_094 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | GTJA_094 | 值级审计 | 1 |
| uf_gtja_097 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 10) | ts_std(volume, 10) | 0 | Y | NaN=暖机不足/无数据 | GTJA_097 10日量标准差 | 未审计 | 1 |
| uf_gtja_100 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 20) | ts_std(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_100 20日量标准差 | 未审计 | 1 |
| uf_gtja_102 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(volume-ts_delay(volume,1),0),6,1)/ ts_sma(abs(volume-ts_delay(volume,1)),6,1)*100 | ts_sma(max(volume-ts_delay(volume,1),0),6,1)/ ts_sma(abs(volume-ts_delay(volume,1)),6,1)*100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-102 | 未审计 | 1 |
| uf_gtja_103 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_max(high, 20) - close) / (ts_max(high, 20) - ts_min(low, 20) + 0.0000001) * 100 | (ts_max(high, 20) - close) / (ts_max(high, 20) - ts_min(low, 20) + 0.0000001) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_103 20日相对低位(近似) | 未审计 | 1 |
| uf_gtja_106 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 20) | close - ts_delay(close, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_106 20日动量 | 未审计 | 1 |
| uf_gtja_110 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high - ts_delay(close,1) > 0, high - ts_delay(close,1), 0), 20) / ts_sum(if_else(ts_delay(close,1) - low  | ts_sum(if_else(high - ts_delay(close,1) > 0, high - ts_delay(close,1), 0), 20) / ts_sum(if_else(ts_delay(close,1) - low > 0, ts_delay(close,1) - low, 0), 20) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_110 上下影线比 | 未审计 | 1 |
| uf_gtja_112 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) - ts_sum(if_else(close - ts_delay(clos | (ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) - ts_sum(if_else(close - ts_delay(close,1) < 0, ts_delay(close,1) - close, 0), 12)) / (ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) + ts_sum(if_else(close - ts_delay(close,1) < 0, ts_delay(close,1) - close, 0), 12)) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_112 上涨下跌动能差 | 未审计 | 1 |
| uf_gtja_113 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 20) * rank(ts_corr(ts_sum(ts_delay(close,5), 5), | -1 * rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 20) * rank(ts_corr(ts_sum(ts_delay(close,5), 5), ts_sum(ts_delay(close, 5), 20), 20)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_113 三重量价相关 | 未审计 | 1 |
| uf_rank_pd114 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delay((high - low) / ts_mean(close, 5), 2)) | rank(ts_delay((high - low) / ts_mean(close, 5), 2)) | 0 | Y | NaN=暖机不足/无数据 | 114: rank(delay(rng/ma5,2)) | 未审计 | 1 |
| uf_gtja_117 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume, 32) * (1 - ts_rank(close + high - low, 16)) * (1 - ts_rank(close / ts_delay(close, 1) - 1, 32)) | ts_rank(volume, 32) * (1 - ts_rank(close + high - low, 16)) * (1 - ts_rank(close / ts_delay(close, 1) - 1, 32)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_117 量价时序综合 | 未审计 | 1 |
| uf_gtja_118 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(high - open, 20) / ts_sum(open - low, 20) * 100 | ts_sum(high - open, 20) / ts_sum(open - low, 20) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_118 开口相对区间偏度 | 未审计 | 1 |
| uf_gtja_122 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
lg = c.log()
e1 = lg.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
s3 = e2.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
d = s3.shift(1).over("symbol")
(s3 - d) / d | 1 | Y | NaN=暖机不足/无数据 | GTJA122 三次SMA对数动量 | 值级审计 | 1 |
| uf_gtja_123 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_corr(ts_sum((high+low)/2, 20), ts_sum(ts_mean(volume,60), 20), 9)) < rank(ts_corr(low, volume, 6))) * -1 | (rank(ts_corr(ts_sum((high+low)/2, 20), ts_sum(ts_mean(volume,60), 20), 9)) < rank(ts_corr(low, volume, 6))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-123 | 未审计 | 1 |
| uf_rank_maxc30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_max(close, 30)) | rank(ts_max(close, 30)) | 0 | Y | NaN=暖机不足/无数据 | 124: rank(ts_max(close,30)) | 未审计 | 1 |
| uf_gtja_127 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(power(100 * (close - ts_max(close, 12)) / ts_max(close, 12), 2), 12) | ts_mean(power(100 * (close - ts_max(close, 12)) / ts_max(close, 12), 2), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_127 12日波动强度 | 未审计 | 1 |
| uf_gtja_128 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
pt = tp.shift(1).over("symbol")
up = pl.when(tp > pt).then(tp * v).otherwise(0.0)
dn = pl.when(tp <= pt).then(tp * v).otherwise(0.0)
a = up.rolling_sum(14, min_samples=14).over("symbol")
b = dn.rolling_sum(14, min_samples=14).over("symbol")
100.0 - 100.0 / (1.0 + a / (b + 1e-07)) | 14 | Y | NaN=暖机不足/无数据 | GTJA128 加权资金流 | 值级审计 | 1 |
| uf_gtja_129 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(close,1) < 0, abs(close - ts_delay(close,1)), 0), 12) | ts_sum(if_else(close - ts_delay(close,1) < 0, abs(close - ts_delay(close,1)), 0), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_129 12日跌幅和 | 未审计 | 1 |
| uf_gtja_134 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 12)) / ts_delay(close, 12) * volume | (close - ts_delay(close, 12)) / ts_delay(close, 12) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA_134 12日动量×量 | 未审计 | 1 |
| uf_gtja_136 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close / ts_delay(close, 1) - 1, 3)) * ts_corr(open, volume, 10) | -1 * rank(ts_delta(close / ts_delay(close, 1) - 1, 3)) * ts_corr(open, volume, 10) | 0 | Y | NaN=暖机不足/无数据 | GTJA_136 负动量×开量相关 | 未审计 | 1 |
| uf_rank_d2_142 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close - 2 * ts_delay(close, 1) + ts_delay(close, 2)) | rank(close - 2 * ts_delay(close, 1) + ts_delay(close, 2)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(d2) | 未审计 | 1 |
| uf_rank_tsrc10_142 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(close, 10)) | rank(ts_rank(close, 10)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(tsr(c,10)) | 未审计 | 1 |
| uf_rank_tsrvrel_142 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(volume / ts_mean(volume, 20), 5)) | rank(ts_rank(volume / ts_mean(volume, 20), 5)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(tsr(vrel,5)) | 未审计 | 1 |
| uf_gtja_145 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(volume, 9) - ts_mean(volume, 26)) / ts_mean(volume, 12) * 100 | (ts_mean(volume, 9) - ts_mean(volume, 26)) / ts_mean(volume, 12) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_145 量均线动能 | 未审计 | 1 |
| uf_gtja_148 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(rank(ts_corr(open, ts_sum(ts_mean(volume, 60), 9), 6)) < rank(open - ts_min(open, 14)), 1, 0) | -1 * if_else(rank(ts_corr(open, ts_sum(ts_mean(volume, 60), 9), 6)) < rank(open - ts_min(open, 14)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | GTJA_148 开量相关判断 | 未审计 | 1 |
| uf_gtja_150 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close + high + low) / 3 * log(volume) | (close + high + low) / 3 * log(volume) | 0 | Y | NaN=暖机不足/无数据 | GTJA_150 典型价×量 | 未审计 | 1 |
| uf_gtja_151 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 20), 20, 1) | ts_sma(close - ts_delay(close, 20), 20, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-151 | 未审计 | 1 |
| uf_gtja_161 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 12) | ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_161 12日真实波幅均值 | 未审计 | 1 |
| uf_gtja_165 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_max(ts_sum(close - ts_mean(close, 48), 48), 48) - ts_min(ts_sum(close - ts_mean(close, 48), 48), 48) / ts_std(close,  | ts_max(ts_sum(close - ts_mean(close, 48), 48), 48) - ts_min(ts_sum(close - ts_mean(close, 48), 48), 48) / ts_std(close, 48) | 0 | Y | NaN=暖机不足/无数据 | GTJA_165 48日波动区间 | 未审计 | 1 |
| uf_gtja_167 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) | ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_167 12日涨幅和 | 未审计 | 1 |
| uf_gtja_168 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * volume / ts_mean(volume, 20) | -1 * volume / ts_mean(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_168 负量比 | 未审计 | 1 |
| uf_rank_r1_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(1 / close) | rank(1 / close) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(1/c) | 未审计 | 1 |
| uf_rank_r2_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high - close) | rank(high - close) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(h-c) | 未审计 | 1 |
| uf_gtja_175 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 6) | ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_175 6日真实波幅 | 未审计 | 1 |
| uf_gtja_178 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 1)) / ts_delay(close, 1) * volume | (close - ts_delay(close, 1)) / ts_delay(close, 1) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA_178 1日动量×量 | 未审计 | 1 |
| uf_gtja_180 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume,20) < volume, -ts_rank(abs(ts_delta(close,7)),60) * sign(ts_delta(close,7)), -volume) | if_else(ts_mean(volume,20) < volume, -ts_rank(abs(ts_delta(close,7)),60) * sign(ts_delta(close,7)), -volume) | 0 | Y | NaN=暖机不足/无数据 | GTJA-180 | 未审计 | 1 |
| uf_gtja_183 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
m24 = c.rolling_mean(24, min_samples=24).over("symbol")
d = c - m24
s = d.rolling_sum(24, min_samples=24).over("symbol")
hi = s.rolling_max(24, min_samples=24).over("symbol")
lo = s.rolling_min(24, min_samples=24).over("symbol")
sd = c.rolling_std(24, min_samples=24).over("symbol")
hi - lo / sd | 24 | Y | NaN=暖机不足/无数据 | GTJA183 偏离和区间/波动 | 值级审计 | 1 |
| uf_gtja_187 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(open <= ts_delay(open, 1), 0, max(high - open, open - ts_delay(open, 1))), 20) | ts_sum(if_else(open <= ts_delay(open, 1), 0, max(high - open, open - ts_delay(open, 1))), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_187 20日上攻量 | 未审计 | 1 |
| uf_gtja_189 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(close - ts_mean(close, 6)), 6) | ts_mean(abs(close - ts_mean(close, 6)), 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_189 6日均线绝对偏差 | 未审计 | 1 |
| uf_gtja_191 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(ts_mean(volume,20), low, 5) + (high+low)/2 - close | ts_corr(ts_mean(volume,20), low, 5) + (high+low)/2 - close | 0 | Y | NaN=暖机不足/无数据 | GTJA-191 | 未审计 | 1 |
| uf_idio20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 20日特质波动率=std(r-rm,20), rm=当日横截面等权市场收益. 复现旧策略V17排序键 | r = ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1
rm = r.mean().over("date")
idio = (r - rm).rolling_std(20, min_samples=20).over("symbol")
idio | 20 | Y | NaN=暖机不足/无数据 | IDIO20_特质波动率20日 | 静态审计 | 1 |
| uf_kst | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：1 * ts_mean(100 * ts_delta(close, 10) / ts_delay(close, 10), 10) + 2 * ts_mean(100 * ts_delta(close, 15) / ts_delay(clos | 1 * ts_mean(100 * ts_delta(close, 10) / ts_delay(close, 10), 10) + 2 * ts_mean(100 * ts_delta(close, 15) / ts_delay(close, 15), 10) + 3 * ts_mean(100 * ts_delta(close, 20) / ts_delay(close, 20), 10) + 4 * ts_mean(100 * ts_delta(close, 30) / ts_delay(close, 30), 15) | 0 | Y | NaN=暖机不足/无数据 | KST 确然指标 | 未审计 | 1 |
| uf_rank_dlogvol2 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(log(volume), 2)) | rank(ts_delta(log(volume), 2)) | 0 | Y | NaN=暖机不足/无数据 | 中间_量变化排名 | 未审计 | 1 |
| uf_rank_ocratio | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - open) / open) | rank((close - open) / open) | 0 | Y | NaN=暖机不足/无数据 | 中间_开收比排名 | 未审计 | 1 |
| uf_quan_amp_20d_std | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
amp_std = amp.rolling_std(window_size=20, min_samples=10).over("symbol")
v_asd = amp_std
v_asd
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_20d_std | 值级审计 | 1 |
| uf_quan_amp_ratio_20d | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
amp_20d = amp.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_amp20 = amp_20d
v_amp20
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_ratio_20d | 值级审计 | 1 |
| uf_quan_amp_skew_20d | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
mean20 = amp.rolling_mean(window_size=20, min_samples=10).over("symbol")
std20 = amp.rolling_std(window_size=20, min_samples=10).over("symbol")
skew = ((amp - mean20) ** 3) / (std20 ** 3 + 1e-8)
skew_ma = skew.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_ask = skew_ma
v_ask
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_skew_20d | 值级审计 | 1 |
| uf_quan_high_tight_flag_score | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | high40 = ctx.col("high").rolling_max(window_size=40, min_samples=20).over("symbol").shift(1).over("symbol")
low40 = ctx.col("low").rolling_min(window_size=40, min_samples=20).over("symbol").shift(1).over("symbol")
mom40 = high40 / (low40 + 1e-8) - 1
high10 = ctx.col("high").rolling_max(window_size=10, min_samples=7).over("symbol").shift(1).over("symbol")
low10 = ctx.col("low").rolling_min(window_size=10, min_samples=7).over("symbol").shift(1).over("symbol")
cons10 = high10 / (low10 + 1e-8) - 1
score = mom40 * 0.6 - cons10 * 0.4
v_htf = score
v_htf
 | 1 | Y | NaN=暖机不足/无数据 | QPB-high_tight_flag_score | 值级审计 | 1 |
| uf_quan_limit_up_shakeout_score | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ret2 = ctx.col("close").shift(1).over("symbol") / ctx.col("close").shift(2).over("symbol") - 1
is_limitup = (ret2 >= 0.095).cast(pl.Float64)
is_red = (ctx.col("close") < ctx.col("open")).cast(pl.Float64)
vol_yest = ctx.col("volume").shift(1).over("symbol")
vol_ratio = ctx.col("volume") / (vol_yest + 1e-8)
support_hold = (ctx.col("low") >= ctx.col("close").shift(1).over("symbol")).cast(pl.Float64)
score = is_limitup * pl.max_horizontal(vol_ratio - 1, pl.lit(0.0)) * is_red * support_hold
score_smooth = score.rolling_mean(window_size=5, min_samples=2).over("symbol")
v_lush = score_smooth
v_lush
 | 2 | Y | NaN=暖机不足/无数据 | QPB-limit_up_shakeout_score | 值级审计 | 1 |
| uf_quan_ma5_ma20_diff | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ma5 = ctx.col("close").rolling_mean(window_size=5, min_samples=3).over("symbol")
ma20 = ctx.col("close").rolling_mean(window_size=20, min_samples=10).over("symbol")
diff = (ma5 - ma20) / (ctx.col("close") + 1e-8)
v_m5m20 = diff
v_m5m20
 | 0 | Y | NaN=暖机不足/无数据 | QPB-ma5_ma20_diff | 值级审计 | 1 |
| uf_quan_money_flow_20d | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 | c = ctx.col("close")
v = ctx.col("volume")
h = ctx.col("high")
l = ctx.col("low")
tp = (h + l + c) / 3
mf = tp * v
pc = c.shift(1).over("symbol")
pos = pl.when(c > pc).then(mf).otherwise(0.0).rolling_sum(20, min_samples=20).over("symbol")
neg = pl.when(c < pc).then(mf).otherwise(0.0).rolling_sum(20, min_samples=20).over("symbol")
pl.when((pos + neg) > 0).then(100 * pos / (pos + neg)).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | QPB-money_flow_20d | 值级审计 | 1 |
| uf_quan_quantgpt_vwap_decay | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | QuantGPT vwap_decay: close/vwap 10日衰减均量比 [vwap=amount/volume] | (ctx.col("close") / (ctx.col("amount") / ctx.col("volume").clip(lower_bound=1.0))).rolling_mean(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | Q-gpt_vwap_decay | 值级审计 | 1 |
| uf_quan_std_lower_shadow | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | lower = pl.min_horizontal(ctx.col("open"), ctx.col("close")) - ctx.col("low")
lower_ma5 = lower.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = lower / (lower_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_sls = raw_ts
v_sls
 | 1 | Y | NaN=暖机不足/无数据 | QPB-std_lower_shadow | 值级审计 | 1 |
| uf_quan_std_upper_shadow | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | upper = ctx.col("high") - pl.max_horizontal(ctx.col("open"), ctx.col("close"))
upper_ma5 = upper.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = upper / (upper_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_sus = raw_ts
v_sus
 | 1 | Y | NaN=暖机不足/无数据 | QPB-std_upper_shadow | 值级审计 | 1 |
| uf_quan_turtle_breakout_20d | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | new_high = ctx.col("high").rolling_max(window_size=20, min_samples=15).over("symbol").shift(1).over("symbol")
brk = (ctx.col("close") - new_high) / (new_high + 1e-8)
brk_clip = pl.max_horizontal(brk, pl.lit(-0.05))
brk_clip = pl.min_horizontal(brk_clip, pl.lit(0.10))
sm = brk_clip.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_tur = sm
v_tur
 | 1 | Y | NaN=暖机不足/无数据 | QPB-turtle_breakout_20d | 值级审计 | 1 |
| uf_quan_upper_shadow_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | body = ctx.col("close") - ctx.col("open")
upper_shadow = ctx.col("high") - pl.max_horizontal(ctx.col("open"), ctx.col("close"))
lower_shadow = pl.min_horizontal(ctx.col("open"), ctx.col("close")) - ctx.col("low")
raw = (upper_shadow - lower_shadow) / (ctx.col("high") - ctx.col("low") + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=5).over("symbol")
v_usr = raw_ts
v_usr
 | 0 | Y | NaN=暖机不足/无数据 | QPB-upper_shadow_ratio | 值级审计 | 1 |
| uf_quan_vol_price_trend | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ma20 = ctx.col("close").rolling_mean(window_size=20, min_samples=10).over("symbol")
ma50 = ctx.col("close").rolling_mean(window_size=50, min_samples=25).over("symbol")
trend = (ma20 - ma50) / (ctx.col("close") + 1e-8)
vol_ma20 = ctx.col("volume").rolling_mean(window_size=20, min_samples=10).over("symbol").shift(1).over("symbol")
vol_ratio = ctx.col("volume") / (vol_ma20 + 1e-8)
vol_clip = pl.max_horizontal(vol_ratio, pl.lit(0.3))
vol_clip = pl.min_horizontal(vol_clip, pl.lit(3.0))
score = trend * 0.6 + (vol_clip - 1.0) * 0.4
v_vpt = score
v_vpt
 | 1 | Y | NaN=暖机不足/无数据 | QPB-vol_price_trend | 值级审计 | 1 |
| uf_quan_vol_ratio_5d | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | vol_ma5 = ctx.col("volume").rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
ratio = ctx.col("volume") / (vol_ma5 + 1e-8)
ratio_clip = pl.max_horizontal(ratio, pl.lit(0.1))
ratio_clip = pl.min_horizontal(ratio_clip, pl.lit(5.0))
sm = ratio_clip.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_vr = sm
v_vr
 | 1 | Y | NaN=暖机不足/无数据 | QPB-vol_ratio_5d | 值级审计 | 1 |
| uf_quan_williams_lower | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | lower = ctx.col("close") - ctx.col("low")
lower_ma5 = lower.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = lower / (lower_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_wlo = raw_ts
v_wlo
 | 1 | Y | NaN=暖机不足/无数据 | QPB-williams_lower | 值级审计 | 1 |
| uf_quan_williams_upper | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | upper = ctx.col("high") - ctx.col("close")
upper_ma5 = upper.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = upper / (upper_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_wup = raw_ts
v_wup
 | 1 | Y | NaN=暖机不足/无数据 | QPB-williams_upper | 值级审计 | 1 |
| uf_rank_corr_ov10 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(open, volume, 10)) | rank(ts_corr(open, volume, 10)) | 0 | Y | NaN=暖机不足/无数据 | 中间_开量相关排名10 | 未审计 | 1 |
| uf_rank_olhc | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) + rank(low) - rank(high) - rank(close) | rank(open) + rank(low) - rank(high) - rank(close) | 0 | Y | NaN=暖机不足/无数据 | 中间_开低减高低排名 | 未审计 | 1 |
| uf_rank_pos12 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12))) | rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12))) | 0 | Y | NaN=暖机不足/无数据 | 中间_收盘位置排名12 | 未审计 | 1 |
| uf_sequ_seq_v2_htf | Float64 | 无量纲 | - | L4 侧表 | 高紧致旗形 4 条件 | h = ctx.col("high")
l = ctx.col("low")
v = ctx.col("volume")
hm40 = h.rolling_max(40, min_samples=40).over("symbol")
lm40 = l.rolling_min(40, min_samples=40).over("symbol")
hm10 = h.rolling_max(10, min_samples=10).over("symbol")
lm10 = l.rolling_min(10, min_samples=10).over("symbol")
vm20 = v.rolling_mean(20, min_samples=20).over("symbol")
pl.when((hm40 / (lm40 + 1e-9) > 1.6) & (hm10 / (lm10 + 1e-9) < 1.15) & (lm10 >= hm40 * 0.80) & (v < vm20 * 0.60)).then(1.0).otherwise(0.0) | 40 | Y | NaN=暖机不足/无数据 | seq_v2_htf 高紧致旗形 | 值级审计 | 1 |
| uf_sequ_seq_v2_limitup_shakeout | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 前日涨停+今日洗盘 4 条件 | o = ctx.col("open")
c = ctx.col("close")
l = ctx.col("low")
v = ctx.col("volume")
c1 = c.shift(1).over("symbol")
c2 = c.shift(2).over("symbol")
v1 = v.shift(1).over("symbol")
pl.when((c1 >= c2 * 1.095) & (c < o) & (v > v1 * 2.0) & (l >= c1)).then(1.0).otherwise(0.0) | 2 | Y | NaN=暖机不足/无数据 | seq_v2_limitup_shakeout 涨停洗盘 | 值级审计 | 1 |
| uf_sequ_seq_v2_turtle | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 收盘破 20 日高点 | h = ctx.col("high")
c = ctx.col("close")
hh = h.rolling_max(20, min_samples=20).over("symbol").shift(1).over("symbol")
pl.when(c > hh).then(1.0).otherwise(0.0) | 20 | Y | NaN=暖机不足/无数据 | seq_v2_turtle 唐奇安突破 | 值级审计 | 1 |
| uf_sequ_seq_v2_uptrend_limitdown | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 多头排列中跌停 | c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
ma60 = c.rolling_mean(60, min_samples=60).over("symbol")
prev = c.shift(1).over("symbol")
pl.when((ma20 > ma60) & (c <= prev * 0.905)).then(1.0).otherwise(0.0) | 60 | Y | NaN=暖机不足/无数据 | seq_v2_uptrend_limitdown 上行跌停 | 值级审计 | 1 |
| uf_talib_ad | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ad) | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
rng = h - l
mfv = pl.when(rng != 0).then(((c - l) - (h - c)) / rng * v).otherwise(0.0)
adv = mfv.cum_sum().over("symbol")
adv | 0 | Y | NaN=暖机不足/无数据 | TA-Lib AD | 值级审计 | 1 |
| uf_talib_adosc | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adosc) | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
rng = h - l
mfv = pl.when(rng != 0).then(((c - l) - (h - c)) / rng * v).otherwise(0.0)
adv = mfv.cum_sum().over("symbol")
pl.when(adv.is_not_null()).then(adv.ewm_mean(alpha=2.0/(3+1), adjust=False).over("symbol") - adv.ewm_mean(alpha=2.0/(10+1), adjust=False).over("symbol")).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib ADOSC | 值级审计 | 1 |
| uf_talib_adx | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adx) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
dx = pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None)
dx.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | TA-Lib ADX | 值级审计 | 1 |
| uf_talib_adxr | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adxr) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
dx = pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None)
adx = dx.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
(adx + adx.shift(14).over("symbol")) / 2 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib ADXR | 值级审计 | 1 |
| uf_talib_atr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/30, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(30) | 值级审计 | 1 |
| uf_talib_atr_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/5, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(5) | 值级审计 | 1 |
| uf_talib_atr_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/60, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(60) | 值级审计 | 1 |
| uf_talib_atr_7 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/7, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(7) | 值级审计 | 1 |
| uf_talib_avgprice | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_avgprice) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
v = ctx.col("volume")
(o + h + l + c) / 4 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib 均价 | 值级审计 | 1 |
| uf_talib_bbands_lower_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(10, min_samples=10).over("symbol")
sd = c.rolling_std(10, min_samples=10, ddof=0).over("symbol")
ma - 2.0 * sd | 10 | Y | NaN=暖机不足/无数据 | BBANDS(10) lower | 值级审计 | 1 |
| uf_talib_bbands_lower_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(30, min_samples=30).over("symbol")
sd = c.rolling_std(30, min_samples=30, ddof=0).over("symbol")
ma - 2.0 * sd | 30 | Y | NaN=暖机不足/无数据 | BBANDS(30) lower | 值级审计 | 1 |
| uf_talib_bbands_lower_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(60, min_samples=60).over("symbol")
sd = c.rolling_std(60, min_samples=60, ddof=0).over("symbol")
ma - 2.0 * sd | 60 | Y | NaN=暖机不足/无数据 | BBANDS(60) lower | 值级审计 | 1 |
| uf_talib_bbands_upper_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(10, min_samples=10).over("symbol")
sd = c.rolling_std(10, min_samples=10, ddof=0).over("symbol")
ma + 2.0 * sd | 10 | Y | NaN=暖机不足/无数据 | BBANDS(10) upper | 值级审计 | 1 |
| uf_talib_bbands_upper_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(30, min_samples=30).over("symbol")
sd = c.rolling_std(30, min_samples=30, ddof=0).over("symbol")
ma + 2.0 * sd | 30 | Y | NaN=暖机不足/无数据 | BBANDS(30) upper | 值级审计 | 1 |
| uf_talib_bbands_upper_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(60, min_samples=60).over("symbol")
sd = c.rolling_std(60, min_samples=60, ddof=0).over("symbol")
ma + 2.0 * sd | 60 | Y | NaN=暖机不足/无数据 | BBANDS(60) upper | 值级审计 | 1 |
| uf_talib_beta | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_beta) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
cv = pl.rolling_cov(h, c, window_size=20, ddof=0).over("symbol")
vr = c.rolling_var(20, min_samples=20, ddof=0).over("symbol")
pl.when(vr > 0).then(cv / vr).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | TA-Lib BETA | 值级审计 | 1 |
| uf_talib_bop | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_bop) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
v = ctx.col("volume")
pl.when((h - l) != 0).then((c - o) / (h - l)).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib BOP | 值级审计 | 1 |
| uf_talib_cmo | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_cmo) | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0).rolling_sum(14, min_samples=14).over("symbol")
dn = pl.when(d < 0).then(-d).otherwise(0.0).rolling_sum(14, min_samples=14).over("symbol")
pl.when((up + dn) > 0).then(100 * (up - dn) / (up + dn)).otherwise(None) | 14 | Y | NaN=暖机不足/无数据 | TA-Lib CMO | 值级审计 | 1 |
| uf_talib_cmo_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(10) | 值级审计 | 1 |
| uf_talib_cmo_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(20) | 值级审计 | 1 |
| uf_talib_cmo_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(30) | 值级审计 | 1 |
| uf_talib_cmo_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/5, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/5, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(5) | 值级审计 | 1 |
| uf_talib_correl | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_correl) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pl.rolling_corr(h, c, window_size=20).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | TA-Lib CORREL | 值级审计 | 1 |
| uf_talib_covar | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_covar) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pl.rolling_cov(h, c, window_size=20, ddof=0).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | TA-Lib COVAR | 值级审计 | 1 |
| uf_talib_dema | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dema) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
2 * e1 - e2 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib DEMA双指数 | 值级审计 | 1 |
| uf_talib_dx | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dx) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib DX | 值级审计 | 1 |
| uf_talib_ema_144 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.ewm_mean(alpha=2.0/145, adjust=False).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | EMA(144) | 值级审计 | 1 |
| uf_talib_ema_34 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.ewm_mean(alpha=2.0/35, adjust=False).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | EMA(34) | 值级审计 | 1 |
| uf_talib_linearreg | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 + s * 13 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 线性回归 | 值级审计 | 1 |
| uf_talib_linearreg_angle | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_angle) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
s.arctan() * 180 / 3.141592653589793 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 回归角度 | 值级审计 | 3 |
| uf_talib_linearreg_intercept | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_intercept) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 回归截距 | 值级审计 | 1 |
| uf_talib_linearreg_slope | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 补齐缺口 (talib_py_defs) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
s | 14 | Y | NaN=暖机不足/无数据 | TA linearreg_slope | 值级审计 | 1 |
| uf_talib_linearreg_slope_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
(4.5*s0 + 3.5*s1 + 2.5*s2 + 1.5*s3 + 0.5*s4 + -0.5*s5 + -1.5*s6 + -2.5*s7 + -3.5*s8 + -4.5*s9) / 82.5 | 9 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(10) | 值级审计 | 1 |
| uf_talib_linearreg_slope_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
s10 = c.shift(10).over("symbol")
s11 = c.shift(11).over("symbol")
s12 = c.shift(12).over("symbol")
s13 = c.shift(13).over("symbol")
s14 = c.shift(14).over("symbol")
s15 = c.shift(15).over("symbol")
s16 = c.shift(16).over("symbol")
s17 = c.shift(17).over("symbol")
s18 = c.shift(18).over("symbol")
s19 = c.shift(19).over("symbol")
(9.5*s0 + 8.5*s1 + 7.5*s2 + 6.5*s3 + 5.5*s4 + 4.5*s5 + 3.5*s6 + 2.5*s7 + 1.5*s8 + 0.5*s9 + -0.5*s10 + -1.5*s11 + -2.5*s12 + -3.5*s13 + -4.5*s14 + -5.5*s15 + -6.5*s16 + -7.5*s17 + -8.5*s18 + -9.5*s19) / 665.0 | 19 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(20) | 值级审计 | 1 |
| uf_talib_linearreg_slope_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
sn = p - p.shift(30).over("symbol")
sum_prev = (29.0 * p - (q.shift(1).over("symbol") - q.shift(30).over("symbol")))
num = sum_prev - 14.5 * sn
num / 2247.5 | 30 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(30) | 值级审计 | 2 |
| uf_talib_linearreg_slope_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
sn = p - p.shift(60).over("symbol")
sum_prev = (59.0 * p - (q.shift(1).over("symbol") - q.shift(60).over("symbol")))
num = sum_prev - 29.5 * sn
num / 17995.0 | 60 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(60) | 值级审计 | 2 |
| uf_talib_max | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_max) | c = ctx.col("close")
c.rolling_max(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 最高 | 值级审计 | 1 |
| uf_talib_max_10 | Float64 | 无量纲 | - | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
h.rolling_max(10, min_samples=10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | MAX(10) | 值级审计 | 1 |
| uf_talib_max_30 | Float64 | 无量纲 | - | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
h.rolling_max(30, min_samples=30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | MAX(30) | 值级审计 | 1 |
| uf_talib_mfi_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(21, min_samples=21).over("symbol")
b = neg.rolling_sum(21, min_samples=21).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 21 | Y | NaN=暖机不足/无数据 | MFI(21) | 值级审计 | 1 |
| uf_talib_mfi_40 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(40, min_samples=40).over("symbol")
b = neg.rolling_sum(40, min_samples=40).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 40 | Y | NaN=暖机不足/无数据 | MFI(40) | 值级审计 | 1 |
| uf_talib_mfi_7 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(7, min_samples=7).over("symbol")
b = neg.rolling_sum(7, min_samples=7).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 7 | Y | NaN=暖机不足/无数据 | MFI(7) | 值级审计 | 1 |
| uf_talib_midpoint | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_midpoint) | c = ctx.col("close")
hi = c.rolling_max(20, min_samples=20).over("symbol")
lo = c.rolling_min(20, min_samples=20).over("symbol")
(hi + lo) / 2 | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 中点 | 值级审计 | 1 |
| uf_talib_min | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_min) | c = ctx.col("close")
c.rolling_min(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 最低 | 值级审计 | 1 |
| uf_talib_min_10 | Float64 | 无量纲 | - | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | l = ctx.col("low")
l.rolling_min(10, min_samples=10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | MIN(10) | 值级审计 | 1 |
| uf_talib_min_30 | Float64 | 无量纲 | - | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | l = ctx.col("low")
l.rolling_min(30, min_samples=30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | MIN(30) | 值级审计 | 1 |
| uf_talib_minus_di | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_di) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi | 1 | Y | NaN=暖机不足/无数据 | TA-Lib -DI | 值级审计 | 1 |
| uf_talib_minus_dm | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_dm) [repair2: per-symbol grouping] | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib -DM | 值级审计 | 1 |
| uf_talib_mom | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_mom) [repair2: per-symbol grouping] | c = ctx.col("close")
c - c.shift(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | TA-Lib MOM动量 | 值级审计 | 1 |
| uf_talib_mom_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c - c.shift(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | MOM(60) | 值级审计 | 1 |
| uf_talib_natr_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(10) | 值级审计 | 1 |
| uf_talib_natr_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(20) | 值级审计 | 1 |
| uf_talib_natr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(30) | 值级审计 | 1 |
| uf_talib_plus_di | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_di) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
pdi | 1 | Y | NaN=暖机不足/无数据 | TA-Lib +DI | 值级审计 | 1 |
| uf_talib_plus_dm | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_dm) [repair2: per-symbol grouping] | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib +DM | 值级审计 | 1 |
| uf_talib_ppo | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ppo) | c = ctx.col("close")
e12 = c.ewm_mean(alpha=2.0/(12+1), adjust=False).over("symbol")
e26 = c.ewm_mean(alpha=2.0/(26+1), adjust=False).over("symbol")
m = e12 - e26
pl.when(e26 != 0).then(100 * m / e26).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib PPO | 值级审计 | 1 |
| uf_talib_roc_120 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
p = c.shift(120).over("symbol")
100.0 * (c - p) / p | 120 | Y | NaN=暖机不足/无数据 | ROC(120) | 值级审计 | 1 |
| uf_talib_rsi_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/21, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/21, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | RSI(21) | 值级审计 | 1 |
| uf_talib_rsi_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/60, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/60, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | RSI(60) | 值级审计 | 1 |
| uf_talib_stddev_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(10, min_samples=10, ddof=0).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | STDDEV(10) | 值级审计 | 1 |
| uf_talib_stddev_120 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(120, min_samples=120, ddof=0).over("symbol") | 120 | Y | NaN=暖机不足/无数据 | STDDEV(120) | 值级审计 | 1 |
| uf_talib_stddev_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(5, min_samples=5, ddof=0).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | STDDEV(5) | 值级审计 | 1 |
| uf_talib_stoch_d | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_d) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
fk = pl.when((hh - ll) > 0).then(100 * (c - ll) / (hh - ll)).otherwise(None)
sk = fk.rolling_mean(3, min_samples=3).over("symbol")
sk.rolling_mean(3, min_samples=3).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | TA-Lib STOCH慢D | 值级审计 | 1 |
| uf_talib_stoch_k | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_k) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
fk = pl.when((hh - ll) > 0).then(100 * (c - ll) / (hh - ll)).otherwise(None)
fk.rolling_mean(3, min_samples=3).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | TA-Lib STOCH慢K | 值级审计 | 1 |
| uf_talib_t3 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_t3) | c = ctx.col("close")
a = 0.7
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e4 = e3.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e5 = e4.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e6 = e5.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
(0 - a*a*a) * e6 + (3*a*a + 3*a*a*a) * e5 + (0 - 6*a*a - 3*a - 3*a*a*a) * e4 + (1 + 3*a + 3*a*a + a*a*a) * e3 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib T3 | 值级审计 | 1 |
| uf_talib_tema | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tema) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
3 * e1 - 3 * e2 + e3 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib TEMA三指数 | 值级审计 | 1 |
| uf_talib_trima | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trima) | c = ctx.col("close")
s1 = c.rolling_mean(10, min_samples=10).over("symbol")
s1.rolling_mean(11, min_samples=11).over("symbol") | 11 | Y | NaN=暖机不足/无数据 | TA-Lib TRIMA三角均线 | 值级审计 | 1 |
| uf_talib_trix | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trix) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
pl.when(e3.shift(1).over("symbol") != 0).then(100 * (e3 / e3.shift(1).over("symbol") - 1)).otherwise(None) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib TRIX | 值级审计 | 1 |
| uf_talib_trix_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(20) | 值级审计 | 1 |
| uf_talib_trix_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(30) | 值级审计 | 1 |
| uf_talib_trix_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(5) | 值级审计 | 1 |
| uf_talib_tsf | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tsf) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 + s * 14 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib TSF | 值级审计 | 1 |
| uf_talib_ultosc | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ultosc) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
bp = c - pl.min_horizontal(l, pc)
tr = pl.max_horizontal(h, pc) - pl.min_horizontal(l, pc)
b7 = bp.rolling_sum(7, min_samples=7).over("symbol")
t7 = tr.rolling_sum(7, min_samples=7).over("symbol")
b14 = bp.rolling_sum(14, min_samples=14).over("symbol")
t14 = tr.rolling_sum(14, min_samples=14).over("symbol")
b28 = bp.rolling_sum(28, min_samples=28).over("symbol")
t28 = tr.rolling_sum(28, min_samples=28).over("symbol")
a7 = pl.when(t7 > 0).then(b7 / t7).otherwise(None)
a14 = pl.when(t14 > 0).then(b14 / t14).otherwise(None)
a28 = pl.when(t28 > 0).then(b28 / t28).otherwise(None)
100 * (4 * a7 + 2 * a14 + a28) / 7 | 28 | Y | NaN=暖机不足/无数据 | TA-Lib ULTOSC | 值级审计 | 1 |
| uf_talib_var | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 补齐缺口 (talib_py_defs) | c = ctx.col("close")
c.rolling_var(20, min_samples=20, ddof=0).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA var | 值级审计 | 1 |
| uf_talib_willr | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_willr) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(14, min_samples=14).over("symbol")
ll = l.rolling_min(14, min_samples=14).over("symbol")
pl.when((hh - ll) > 0).then(-100 * (hh - c) / (hh - ll)).otherwise(None) | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 威廉%R | 值级审计 | 1 |
| uf_talib_willr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(30, min_samples=30).over("symbol")
ll = l.rolling_min(30, min_samples=30).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 30 | Y | NaN=暖机不足/无数据 | WILLR(30) | 值级审计 | 1 |
| uf_talib_willr_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 5 | Y | NaN=暖机不足/无数据 | WILLR(5) | 值级审计 | 1 |
| uf_talib_willr_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(60, min_samples=60).over("symbol")
ll = l.rolling_min(60, min_samples=60).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 60 | Y | NaN=暖机不足/无数据 | WILLR(60) | 值级审计 | 1 |
| uf_talib_wma_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
num = 30.0 * p - (q.shift(1).over("symbol") - q.shift(31).over("symbol"))
num / 465.0 | 31 | Y | NaN=暖机不足/无数据 | WMA(30) | 值级审计 | 2 |
| uf_talib_wma_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
(5*s0 + 4*s1 + 3*s2 + 2*s3 + 1*s4) / 15.0 | 4 | Y | NaN=暖机不足/无数据 | WMA(5) | 值级审计 | 1 |
| uf_talib_wma_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
num = 60.0 * p - (q.shift(1).over("symbol") - q.shift(61).over("symbol"))
num / 1830.0 | 61 | Y | NaN=暖机不足/无数据 | WMA(60) | 值级审计 | 2 |
| uf_zb_asi_asi | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
o = ctx.col("open")
c1 = c.shift(1).over("symbol")
o1 = o.shift(1).over("symbol")
hh = (h - c1).abs()
ll = (l - c1).abs()
aa = pl.max_horizontal(hh, ll)
bb = h - l
cc = hh + ll
rr = bb + 0.5 * cc
c2 = c.shift(2).over("symbol")
si = 50.0 * ((c1 - o1) + 0.5 * (c - o) + 0.25 * (c1 - c2)) / rr.clip(lower_bound=1e-9) * (h - l) / c.clip(lower_bound=1e-9)
si.cum_sum().over("symbol") | 2 | Y | NaN=暖机不足/无数据 | ZB ASI | 值级审计 | 2 |
| uf_zb_asi_asit | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
o = ctx.col("open")
c1 = c.shift(1).over("symbol")
o1 = o.shift(1).over("symbol")
hh = (h - c1).abs()
ll = (l - c1).abs()
aa = pl.max_horizontal(hh, ll)
bb = h - l
cc = hh + ll
rr = bb + 0.5 * cc
c2 = c.shift(2).over("symbol")
si = 50.0 * ((c1 - o1) + 0.5 * (c - o) + 0.25 * (c1 - c2)) / rr.clip(lower_bound=1e-9) * (h - l) / c.clip(lower_bound=1e-9)
a = si.cum_sum().over("symbol")
a.rolling_mean(6, min_samples=6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB ASI MA6 | 值级审计 | 2 |
| uf_zb_atr10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
(tr.ewm_mean(alpha=1.0/10, adjust=False)).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB ATR10 | 值级审计 | 2 |
| uf_zb_atr20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
(tr.ewm_mean(alpha=1.0/20, adjust=False)).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB ATR20 | 值级审计 | 2 |
| uf_zb_bias6_b1 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(3, min_samples=3).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA3 | 值级审计 | 2 |
| uf_zb_bias6_b2 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(6, min_samples=6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA6 | 值级审计 | 2 |
| uf_zb_bias6_b3 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(12, min_samples=12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA12 | 值级审计 | 2 |
| uf_zb_brar_ar_ar | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
a = (h - o).rolling_mean(26, min_samples=26).over("symbol")
b = (o - l).rolling_mean(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB BRAR AR | 值级审计 | 2 |
| uf_zb_brar_ar_br | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
p = c.shift(1).over("symbol")
a = pl.max_horizontal(0.0, h - p).rolling_mean(26, min_samples=26).over("symbol")
b = pl.max_horizontal(0.0, p - l).rolling_mean(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB BRAR BR | 值级审计 | 2 |
| uf_zb_cci14 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
ma = tp.rolling_mean(14, min_samples=14).over("symbol")
dev = (tp - ma).abs()
md = dev.rolling_mean(14, min_samples=14).over("symbol")
(tp - ma) / (0.015 * md) | 14 | Y | NaN=暖机不足/无数据 | ZB CCI14 | 值级审计 | 3 |
| uf_zb_cci20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
ma = tp.rolling_mean(20, min_samples=20).over("symbol")
dev = (tp - ma).abs()
md = dev.rolling_mean(20, min_samples=20).over("symbol")
(tp - ma) / (0.015 * md) | 20 | Y | NaN=暖机不足/无数据 | ZB CCI20 | 值级审计 | 3 |
| uf_zb_cr20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
pm = tp.shift(1).over("symbol")
a = pl.max_horizontal(0.0, h - pm).rolling_mean(20, min_samples=20).over("symbol")
b = pl.max_horizontal(0.0, pm - l).rolling_mean(20, min_samples=20).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 20 | Y | NaN=暖机不足/无数据 | ZB CR20 | 值级审计 | 2 |
| uf_zb_dfma_dif | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
a = c.rolling_mean(10, min_samples=10).over("symbol")
b = c.rolling_mean(50, min_samples=50).over("symbol")
a - b | 50 | Y | NaN=暖机不足/无数据 | ZB DFMA DIF | 值级审计 | 2 |
| uf_zb_dfma_difma | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
a = c.rolling_mean(10, min_samples=10).over("symbol")
b = c.rolling_mean(50, min_samples=50).over("symbol")
d = a - b
d.rolling_mean(10, min_samples=10).over("symbol") | 50 | Y | NaN=暖机不足/无数据 | ZB DFMA DIFMA | 值级审计 | 2 |
| uf_zb_dmi_pdi_adx | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
pdi = 100.0 * pdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
mdi = 100.0 * mdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi)
dx.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB DMI ADX | 静态审计 | 2 |
| uf_zb_dmi_pdi_adxr | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
pdi = 100.0 * pdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
mdi = 100.0 * mdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi)
adx = dx.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
0.5 * (adx + adx.shift(14).over("symbol")) | 14 | Y | NaN=暖机不足/无数据 | ZB DMI ADXR | 静态审计 | 2 |
| uf_zb_dpo20_dpo | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(20, min_samples=20).over("symbol")
c - m.shift(11).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB DPO20 | 值级审计 | 2 |
| uf_zb_dpo20_madpo | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(20, min_samples=20).over("symbol")
d = c - m.shift(11).over("symbol")
d.rolling_mean(6, min_samples=6).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB DPO20 MA6 | 值级审计 | 2 |
| uf_zb_ema100 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.019801980198019802, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA100 | 值级审计 | 2 |
| uf_zb_ema200 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.009950248756218905, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA200 | 值级审计 | 2 |
| uf_zb_ema50 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.0392156862745098, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA50 | 值级审计 | 2 |
| uf_zb_emv14_emv | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = ctx.col("amount")
mp = (h + l) / 2.0
d = mp - mp.shift(1).over("symbol")
d * (h - l) / a.clip(lower_bound=1.0) | 1 | Y | NaN=暖机不足/无数据 | ZB EMV14 | 值级审计 | 2 |
| uf_zb_emv14_maemv | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = ctx.col("amount")
mp = (h + l) / 2.0
d = mp - mp.shift(1).over("symbol")
e = d * (h - l) / a.clip(lower_bound=1.0)
e.rolling_mean(14, min_samples=14).over("symbol") | 14 | Y | NaN=暖机不足/无数据 | ZB EMV14 MA | 值级审计 | 2 |
| uf_zb_hhv20 | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
(h.rolling_max(20, min_samples=20)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB HHV20 | 值级审计 | 2 |
| uf_zb_hhv60 | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
(h.rolling_max(60, min_samples=60)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB HHV60 | 值级审计 | 2 |
| uf_zb_kdj_k_d | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
d | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ D | 值级审计 | 3 |
| uf_zb_kdj_k_j | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
3.0 * k - 2.0 * d | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ J | 值级审计 | 3 |
| uf_zb_kdj_k_k | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
k | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ K | 值级审计 | 3 |
| uf_zb_ktn_up_down | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr10 = tr.ewm_mean(alpha=0.1, adjust=False).over("symbol")
ma20 - 2.0 * atr10 | 20 | Y | NaN=暖机不足/无数据 | ZB KTN DOWN | 值级审计 | 2 |
| uf_zb_ktn_up_up | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr10 = tr.ewm_mean(alpha=0.1, adjust=False).over("symbol")
ma20 + 2.0 * atr10 | 20 | Y | NaN=暖机不足/无数据 | ZB KTN UP | 值级审计 | 2 |
| uf_zb_llv20 | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | l = ctx.col("low")
(l.rolling_min(20, min_samples=20)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB LLV20 | 值级审计 | 2 |
| uf_zb_llv60 | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | l = ctx.col("low")
(l.rolling_min(60, min_samples=60)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB LLV60 | 值级审计 | 2 |
| uf_zb_ma120 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_mean(120, min_samples=120)).over("symbol") | 120 | Y | NaN=暖机不足/无数据 | ZB MA120 | 值级审计 | 2 |
| uf_zb_ma250 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_mean(250, min_samples=250)).over("symbol") | 250 | Y | NaN=暖机不足/无数据 | ZB MA250 | 值级审计 | 2 |
| uf_zb_mass_mamass | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
hl = h - l
e = hl.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ee = e.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ratio = e / ee.clip(lower_bound=1e-9)
mass = ratio.rolling_mean(25, min_samples=25).over("symbol")
mass.rolling_mean(9, min_samples=9).over("symbol") | 25 | Y | NaN=暖机不足/无数据 | ZB MASS MA9 | 值级审计 | 2 |
| uf_zb_mass_mass | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
hl = h - l
e = hl.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ee = e.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ratio = e / ee.clip(lower_bound=1e-9)
ratio.rolling_mean(25, min_samples=25).over("symbol") | 25 | Y | NaN=暖机不足/无数据 | ZB MASS | 值级审计 | 2 |
| uf_zb_mfi14 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
d = tp - tp.shift(1).over("symbol")
pos = pl.when(d > 0).then(tp * v).otherwise(0.0)
neg = pl.when(d < 0).then(tp * v).otherwise(0.0)
p = pos.rolling_sum(14, min_samples=14).over("symbol")
ng = neg.rolling_sum(14, min_samples=14).over("symbol")
100.0 - 100.0 / (1.0 + p / ng) | 14 | Y | NaN=暖机不足/无数据 | ZB MFI14 | 值级审计 | 2 |
| uf_zb_mtm12_mtm | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c - c.shift(12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB MTM12 | 值级审计 | 2 |
| uf_zb_mtm12_mtmma | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c - c.shift(12).over("symbol")
m.rolling_mean(12, min_samples=12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB MTM12 MA12 | 值级审计 | 2 |
| uf_zb_obv | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
grp = c.shift(1).over("symbol")
s = pl.when(c > grp).then(v).otherwise(pl.when(c < grp).then(-v).otherwise(0.0))
s.cum_sum().over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB OBV | 值级审计 | 3 |
| uf_zb_psy12_psyma | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
p = u.rolling_mean(12, min_samples=12).over("symbol")
p.rolling_mean(6, min_samples=6).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB PSY12 MA6 | 值级审计 | 2 |
| uf_zb_psy24_psy | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
u.rolling_mean(24, min_samples=24).over("symbol") | 24 | Y | NaN=暖机不足/无数据 | ZB PSY24 | 值级审计 | 2 |
| uf_zb_psy24_psyma | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
p = u.rolling_mean(24, min_samples=24).over("symbol")
p.rolling_mean(6, min_samples=6).over("symbol") | 24 | Y | NaN=暖机不足/无数据 | ZB PSY24 MA6 | 值级审计 | 2 |
| uf_zb_ref_c_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(1).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB REF(C,1) | 值级审计 | 2 |
| uf_zb_ref_c_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | ZB REF(C,10) | 值级审计 | 2 |
| uf_zb_ref_c_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB REF(C,20) | 值级审计 | 2 |
| uf_zb_ref_c_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(5).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | ZB REF(C,5) | 值级审计 | 2 |
| uf_zb_roc12_maroc | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
p = c.shift(12).over("symbol")
r = 100.0 * (c - p) / p
r.rolling_mean(6, min_samples=6).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB ROC12 MA6 | 值级审计 | 2 |
| uf_zb_roc12_roc | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
p = c.shift(12).over("symbol")
100.0 * (c - p) / p | 12 | Y | NaN=暖机不足/无数据 | ZB ROC12 | 值级审计 | 2 |
| uf_zb_rsi12 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/12, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/12, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | ZB RSI12 | 值级审计 | 2 |
| uf_zb_rsi36 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/36, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/36, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | ZB RSI36 | 值级审计 | 2 |
| uf_zb_sma20_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.05, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB SMA(20,1) | 值级审计 | 2 |
| uf_zb_sma60_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.016666666666666666, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB SMA(60,1) | 值级审计 | 2 |
| uf_zb_std20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_std(20, min_samples=20, ddof=0)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB STD20 | 值级审计 | 4 |
| uf_zb_std60 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_std(60, min_samples=60, ddof=0)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB STD60 | 值级审计 | 4 |
| uf_zb_taq_up_mid | Float64 | 无量纲 | - | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = h.rolling_max(20, min_samples=20).over("symbol")
b = l.rolling_min(20, min_samples=20).over("symbol")
(a + b) / 2.0 | 20 | Y | NaN=暖机不足/无数据 | ZB TAQ MID | 值级审计 | 2 |
| uf_zb_trix_trix | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | ZB TRIX | 值级审计 | 2 |
| uf_zb_trix_trma | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
t = 100.0 * (e3 - p) / p
t.rolling_mean(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB TRIX MA20 | 值级审计 | 2 |
| uf_zb_vr26 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
p = c.shift(1).over("symbol")
up = pl.when(c > p).then(v).otherwise(0.0)
dn = pl.when(c < p).then(v).otherwise(0.0)
fl = pl.when(c == p).then(v / 2.0).otherwise(0.0)
a = (up + fl).rolling_sum(26, min_samples=26).over("symbol")
b = (dn + fl).rolling_sum(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB VR26 | 值级审计 | 2 |
| uf_zb_vr40 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
p = c.shift(1).over("symbol")
up = pl.when(c > p).then(v).otherwise(0.0)
dn = pl.when(c < p).then(v).otherwise(0.0)
fl = pl.when(c == p).then(v / 2.0).otherwise(0.0)
a = (up + fl).rolling_sum(40, min_samples=40).over("symbol")
b = (dn + fl).rolling_sum(40, min_samples=40).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 40 | Y | NaN=暖机不足/无数据 | ZB VR40 | 值级审计 | 2 |
| uf_zb_wma10 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
(10*s0 + 9*s1 + 8*s2 + 7*s3 + 6*s4 + 5*s5 + 4*s6 + 3*s7 + 2*s8 + 1*s9) / 55.0 | 9 | Y | NaN=暖机不足/无数据 | ZB WMA10 | 值级审计 | 2 |
| uf_zb_wma20 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
s10 = c.shift(10).over("symbol")
s11 = c.shift(11).over("symbol")
s12 = c.shift(12).over("symbol")
s13 = c.shift(13).over("symbol")
s14 = c.shift(14).over("symbol")
s15 = c.shift(15).over("symbol")
s16 = c.shift(16).over("symbol")
s17 = c.shift(17).over("symbol")
s18 = c.shift(18).over("symbol")
s19 = c.shift(19).over("symbol")
(20*s0 + 19*s1 + 18*s2 + 17*s3 + 16*s4 + 15*s5 + 14*s6 + 13*s7 + 12*s8 + 11*s9 + 10*s10 + 9*s11 + 8*s12 + 7*s13 + 6*s14 + 5*s15 + 4*s16 + 3*s17 + 2*s18 + 1*s19) / 210.0 | 19 | Y | NaN=暖机不足/无数据 | ZB WMA20 | 值级审计 | 2 |
| uf_zb_wr10_wr | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(10, min_samples=10).over("symbol")
ll = l.rolling_min(10, min_samples=10).over("symbol")
100.0 * (hh - c) / (hh - ll) | 10 | Y | NaN=暖机不足/无数据 | ZB WR10 | 值级审计 | 2 |
| uf_zb_xsii_x2 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
ma = c.rolling_mean(20, min_samples=20).over("symbol")
sd = c.rolling_std(20, min_samples=20, ddof=0).over("symbol")
ma + sd | 20 | Y | NaN=暖机不足/无数据 | ZB XSII +1σ | 值级审计 | 4 |
| uf_zb_xsii_x3 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
ma = c.rolling_mean(20, min_samples=20).over("symbol")
sd = c.rolling_std(20, min_samples=20, ddof=0).over("symbol")
ma - sd | 20 | Y | NaN=暖机不足/无数据 | ZB XSII -1σ | 值级审计 | 4 |
| amihud_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 amihud_20d | factor_values[amihud_20d] | 0 | Y | NaN=暖机不足/无数据 | amihud_20d | 值级审计 | 1 |
| amount_mean_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 amount_mean_20d | factor_values[amount_mean_20d] | 0 | Y | NaN=暖机不足/无数据 | amount_mean_20d | 值级审计 | 1 |
| amount_ratio_5d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 amount_ratio_5d | factor_values[amount_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | amount_ratio_5d | 值级审计 | 1 |
| amplitude_trend_20_60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 amplitude_trend_20_60 | factor_values[amplitude_trend_20_60] | 0 | Y | NaN=暖机不足/无数据 | amplitude_trend_20_60 | 值级审计 | 1 |
| atr_pct | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 atr_pct | factor_values[atr_pct] | 0 | Y | NaN=暖机不足/无数据 | atr_pct | 值级审计 | 1 |
| boll_position | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 boll_position | factor_values[boll_position] | 0 | Y | NaN=暖机不足/无数据 | boll_position | 值级审计 | 1 |
| boll_width | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 boll_width | factor_values[boll_width] | 0 | Y | NaN=暖机不足/无数据 | boll_width | 值级审计 | 1 |
| close_position | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 close_position | factor_values[close_position] | 0 | Y | NaN=暖机不足/无数据 | close_position | 值级审计 | 1 |
| distance_from_low_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 distance_from_low_60d | factor_values[distance_from_low_60d] | 0 | Y | NaN=暖机不足/无数据 | distance_from_low_60d | 值级审计 | 1 |
| distance_to_high_240d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 distance_to_high_240d | factor_values[distance_to_high_240d] | 0 | Y | NaN=暖机不足/无数据 | distance_to_high_240d | 值级审计 | 1 |
| distance_to_high_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 distance_to_high_60d | factor_values[distance_to_high_60d] | 0 | Y | NaN=暖机不足/无数据 | distance_to_high_60d | 值级审计 | 1 |
| downside_vol_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 downside_vol_20d | factor_values[downside_vol_20d] | 0 | Y | NaN=暖机不足/无数据 | downside_vol_20d | 值级审计 | 1 |
| ema10_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema10_bias | factor_values[ema10_bias] | 0 | Y | NaN=暖机不足/无数据 | ema10_bias | 值级审计 | 1 |
| ema20_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema20_bias | factor_values[ema20_bias] | 0 | Y | NaN=暖机不足/无数据 | ema20_bias | 值级审计 | 1 |
| ema30_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema30_bias | factor_values[ema30_bias] | 0 | Y | NaN=暖机不足/无数据 | ema30_bias | 值级审计 | 1 |
| ema5_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema5_bias | factor_values[ema5_bias] | 0 | Y | NaN=暖机不足/无数据 | ema5_bias | 值级审计 | 1 |
| ema60_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ema60_bias | factor_values[ema60_bias] | 0 | Y | NaN=暖机不足/无数据 | ema60_bias | 值级审计 | 1 |
| gap_return | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 gap_return | factor_values[gap_return] | 0 | Y | NaN=暖机不足/无数据 | gap_return | 值级审计 | 1 |
| intraday_ret_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 intraday_ret_20d | factor_values[intraday_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | intraday_ret_20d | 值级审计 | 1 |
| intraday_return | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 intraday_return | factor_values[intraday_return] | 0 | Y | NaN=暖机不足/无数据 | intraday_return | 值级审计 | 1 |
| kdj_kd_diff | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 kdj_kd_diff | factor_values[kdj_kd_diff] | 0 | Y | NaN=暖机不足/无数据 | kdj_kd_diff | 值级审计 | 1 |
| limit_up_count_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 limit_up_count_20d | factor_values[limit_up_count_20d] | 0 | Y | NaN=暖机不足/无数据 | limit_up_count_20d | 值级审计 | 1 |
| limit_up_count_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 limit_up_count_60d | factor_values[limit_up_count_60d] | 0 | Y | NaN=暖机不足/无数据 | limit_up_count_60d | 值级审计 | 1 |
| log_amount | Float64 | log(元) | - | L4 侧表 | log 成交额 | factor_values[log_amount] | 0 | Y | NaN=暖机不足/无数据 | log_amount | 值级审计 | 1 |
| log_float_mv | Float64 | log(元) | - | L4 侧表 | log 流通市值 | factor_values[log_float_mv] | 0 | Y | NaN=暖机不足/无数据 | log_float_mv | 值级审计 | 1 |
| ma10_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma10_bias | factor_values[ma10_bias] | 0 | Y | NaN=暖机不足/无数据 | ma10_bias | 值级审计 | 1 |
| ma20_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma20_bias | factor_values[ma20_bias] | 0 | Y | NaN=暖机不足/无数据 | ma20_bias | 值级审计 | 1 |
| ma30_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma30_bias | factor_values[ma30_bias] | 0 | Y | NaN=暖机不足/无数据 | ma30_bias | 值级审计 | 1 |
| ma5_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma5_bias | factor_values[ma5_bias] | 0 | Y | NaN=暖机不足/无数据 | ma5_bias | 值级审计 | 1 |
| ma60_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ma60_bias | factor_values[ma60_bias] | 0 | Y | NaN=暖机不足/无数据 | ma60_bias | 值级审计 | 1 |
| macd_dea_pct | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_dea_pct | factor_values[macd_dea_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_dea_pct | 值级审计 | 1 |
| macd_dif_pct | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_dif_pct | factor_values[macd_dif_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_dif_pct | 值级审计 | 1 |
| macd_hist_pct | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 macd_hist_pct | factor_values[macd_hist_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_hist_pct | 值级审计 | 1 |
| max_ret_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 max_ret_20d | factor_values[max_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | max_ret_20d | 值级审计 | 1 |
| mom_accel_20_60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 mom_accel_20_60 | factor_values[mom_accel_20_60] | 0 | Y | NaN=暖机不足/无数据 | mom_accel_20_60 | 值级审计 | 1 |
| momentum_120d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 momentum_120d | factor_values[momentum_120d] | 0 | Y | NaN=暖机不足/无数据 | momentum_120d | 值级审计 | 1 |
| obv_trend_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 obv_trend_20d | factor_values[obv_trend_20d] | 0 | Y | NaN=暖机不足/无数据 | obv_trend_20d | 值级审计 | 1 |
| overnight_ret_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 overnight_ret_20d | factor_values[overnight_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | overnight_ret_20d | 值级审计 | 1 |
| position_240d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 position_240d | factor_values[position_240d] | 0 | Y | NaN=暖机不足/无数据 | position_240d | 值级审计 | 1 |
| ret_skew_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 ret_skew_20d | factor_values[ret_skew_20d] | 0 | Y | NaN=暖机不足/无数据 | ret_skew_20d | 值级审计 | 1 |
| rsi_14_delta_5d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 rsi_14_delta_5d | factor_values[rsi_14_delta_5d] | 0 | Y | NaN=暖机不足/无数据 | rsi_14_delta_5d | 值级审计 | 1 |
| turnover_mean_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 turnover_mean_20d | factor_values[turnover_mean_20d] | 0 | Y | NaN=暖机不足/无数据 | turnover_mean_20d | 值级审计 | 1 |
| turnover_ratio_5d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 turnover_ratio_5d | factor_values[turnover_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | turnover_ratio_5d | 值级审计 | 1 |
| turnover_std_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 turnover_std_20d | factor_values[turnover_std_20d] | 0 | Y | NaN=暖机不足/无数据 | turnover_std_20d | 值级审计 | 1 |
| turnover_z_60d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 turnover_z_60d | factor_values[turnover_z_60d] | 0 | Y | NaN=暖机不足/无数据 | turnover_z_60d | 值级审计 | 1 |
| vwap_bias | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vwap_bias | factor_values[vwap_bias] | 0 | Y | NaN=暖机不足/无数据 | vwap_bias | 值级审计 | 1 |
| up_days_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 up_days_20d | factor_values[up_days_20d] | 0 | Y | NaN=暖机不足/无数据 | up_days_20d | 值级审计 | 1 |
| vol_price_corr_20d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_price_corr_20d | factor_values[vol_price_corr_20d] | 0 | Y | NaN=暖机不足/无数据 | vol_price_corr_20d | 值级审计 | 1 |
| vol_ratio_10d | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_ratio_10d | factor_values[vol_ratio_10d] | 0 | Y | NaN=暖机不足/无数据 | vol_ratio_10d | 值级审计 | 1 |
| vol_regime_5_60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_regime_5_60 | factor_values[vol_regime_5_60] | 0 | Y | NaN=暖机不足/无数据 | vol_regime_5_60 | 值级审计 | 1 |
| vol_trend_5_10 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_trend_5_10 | factor_values[vol_trend_5_10] | 0 | Y | NaN=暖机不足/无数据 | vol_trend_5_10 | 值级审计 | 1 |
| vol_trend_5_60 | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 vol_trend_5_60 | factor_values[vol_trend_5_60] | 0 | Y | NaN=暖机不足/无数据 | vol_trend_5_60 | 值级审计 | 1 |
| uf_alph_alpha052_v2 | Float64 | 无量纲 | - | L4 侧表 | -1*d_min5*rank_long*ts_rv [拆两层] | -1 * ctx.col("uf_mid_a052_dmin5") * (ctx.col("uf_mid_a052_longret")).rank().over("date") / (ctx.col("uf_mid_a052_longret")).count().over("date") * ctx.col("uf_mid_a052_tsrv") | 0 | Y | NaN=暖机不足/无数据 | alpha052_v2 低点轮动 | 未审计 | 1 |
| uf_alpha101_003 | Float64 | 无量纲 | - | L4 侧表 | 原: -1*ts_corr(rank(open),rank(volume),10)。修复: T2 + is_finite 消除 ±inf 污染截面归一化 (2026-11-17 审计) [修正: is_infinite 只杀±inf, 保留NaN/null] | o = ctx.col("uf_csr_open")
v = ctx.col("uf_csr_volume")
mxy0 = (o * v).rolling_mean(10, min_samples=10).over("symbol")
mx0 = o.rolling_mean(10, min_samples=10).over("symbol")
my0 = v.rolling_mean(10, min_samples=10).over("symbol")
sx0 = o.rolling_std(10, min_samples=10, ddof=0).over("symbol")
sy0 = v.rolling_std(10, min_samples=10, ddof=0).over("symbol")
raw = (mxy0 - mx0 * my0) / (sx0 * sy0).over("symbol")
w = pl.when(raw.is_infinite()).then(None).otherwise(raw)
-1 * w | 10 | Y | NaN=暖机不足/无数据 | GTJA105 量价相关性(修复inf) | 值级审计 | 3 |
| uf_alpha101_004 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(uf_csr_low, 9) | -1 * ts_rank(uf_csr_low, 9) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_004 低价时序 | 未审计 | 1 |
| uf_alpha101_005 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_mean(close / (1 + vwap_bias), 10)) * (-1 * abs(rank(close - close / (1 + vwap_bias)))) | rank(open - ts_mean(close / (1 + vwap_bias), 10)) * (-1 * abs(rank(close - close / (1 + vwap_bias)))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_005 开盘偏离 | 未审计 | 1 |
| uf_alpha101_011 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_max(close / (1 + vwap_bias) - close, 3)) + rank(ts_min(close / (1 + vwap_bias) - close, 3))) * rank(ts_delta(vo | (rank(ts_max(close / (1 + vwap_bias) - close, 3)) + rank(ts_min(close / (1 + vwap_bias) - close, 3))) * rank(ts_delta(volume, 3)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_011 量价位置 | 未审计 | 1 |
| uf_alpha101_013 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_close, uf_csr_volume, 5)) | -1 * rank(ts_cov(uf_csr_close, uf_csr_volume, 5)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_013 收量协变 | 未审计 | 1 |
| uf_alpha101_016 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_high, uf_csr_volume, 5)) | -1 * rank(ts_cov(uf_csr_high, uf_csr_volume, 5)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_016 高量协变 | 未审计 | 1 |
| uf_alpha101_022 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 原: -1*(ts_delta(ts_corr(high,vol,5),5)*rank(ts_std(close,20)))。修复: corr 段移入 uf_mid_022_delta + is_finite (2026-11-17) | -1 * (uf_mid_022_delta * rank(ts_std(close, 20))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_022 量价相关变化(修复inf) | 未审计 | 3 |
| uf_alpha101_025 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((-1 * change_pct) * ts_mean(amount, 20) * (close / (1 + vwap_bias)) * (high - close)) | rank((-1 * change_pct) * ts_mean(amount, 20) * (close / (1 + vwap_bias)) * (high - close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_025 量额反转 | 未审计 | 1 |
| uf_csr_vwap | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias)) | rank(close / (1 + vwap_bias)) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_VWAP | 未审计 | 1 |
| uf_alpha101_040 | Float64 | 无量纲 | - | L4 侧表 | 原: -1*rank(ts_std(high,10))*ts_corr(high,volume,10)。修复: corr 段移入 uf_mid_040_corr + is_finite (2026-11-17) | -1 * rank(ts_std(high, 10)) * uf_mid_040_corr | 0 | Y | NaN=暖机不足/无数据 | Alpha101_040 高低std相关(修复inf) | 未审计 | 2 |
| uf_alpha101_041 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：sqrt(high * low) - close / (1 + vwap_bias) | sqrt(high * low) - close / (1 + vwap_bias) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_041 几何均价差 | 未审计 | 1 |
| uf_alpha101_044 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_corr(high, uf_csr_volume, 5) | -1 * ts_corr(high, uf_csr_volume, 5) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_044 高量相关 | 未审计 | 1 |
| uf_alpha101_061 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(close / (1 + vwap_bias) - ts_min(close / (1 + vwap_bias), 16)) < rank(ts_corr(close / (1 + vwap_bias), ts_m | if_else(rank(close / (1 + vwap_bias) - ts_min(close / (1 + vwap_bias), 16)) < rank(ts_corr(close / (1 + vwap_bias), ts_mean(amount, 180), 18)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_061 VWAP趋势 | 未审计 | 1 |
| uf_alpha101_062 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(amount, 20), 22), 9)) < rank(if_else(rank(open) + rank(open | if_else(rank(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(amount, 20), 22), 9)) < rank(if_else(rank(open) + rank(open) < rank((high + low) / 2) + rank(high), 1, 0)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_062 VWAP量额 | 未审计 | 1 |
| uf_alpha101_064 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum(open * 0.178 + low * 0.822, 12), ts_sum(ts_mean(amount, 120), 12), 17)) < rank(ts_delta((hig | if_else(rank(ts_corr(ts_sum(open * 0.178 + low * 0.822, 12), ts_sum(ts_mean(amount, 120), 12), 17)) < rank(ts_delta((high + low) / 2 * 0.178 + (close / (1 + vwap_bias)) * 0.822, 3)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_064 开盘低点量额 | 未审计 | 1 |
| uf_alpha101_065 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(open * 0.008 + (close / (1 + vwap_bias)) * 0.992, ts_sum(ts_mean(amount, 60), 9), 6)) < rank(open - | if_else(rank(ts_corr(open * 0.008 + (close / (1 + vwap_bias)) * 0.992, ts_sum(ts_mean(amount, 60), 9), 6)) < rank(open - ts_min(open, 14)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_065 开盘量额 | 未审计 | 1 |
| uf_alpha101_068 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_rank(ts_corr(uf_csr_high, uf_csr_adv15, 9), 14) < rank(ts_delta(close*0.518 + low*0.482, 1)), -1, 1) | if_else(ts_rank(ts_corr(uf_csr_high, uf_csr_adv15, 9), 14) < rank(ts_delta(close*0.518 + low*0.482, 1)), -1, 1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_068 高低价相关判断 | 未审计 | 1 |
| uf_alpha101_072 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 9), 10)) / rank(decay_linear(ts_corr(ts_rank(close / (1 | rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 9), 10)) / rank(decay_linear(ts_corr(ts_rank(close / (1 + vwap_bias), 4), ts_rank(volume, 19), 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_072 均价量额比 | 未审计 | 1 |
| uf_alpha101_073 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(ts_delta(close / (1 + vwap_bias), 5), 3)), ts_rank(decay_linear(-ts_delta(open * 0.147 + low  | -1 * max(rank(decay_linear(ts_delta(close / (1 + vwap_bias), 5), 3)), ts_rank(decay_linear(-ts_delta(open * 0.147 + low * 0.853, 2) / (open * 0.147 + low * 0.853), 3), 17)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_073 VWAP动量 | 未审计 | 1 |
| uf_rank_hvw | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high * 0.026 + (close / (1 + vwap_bias)) * 0.974) | rank(high * 0.026 + (close / (1 + vwap_bias)) * 0.974) | 0 | Y | NaN=暖机不足/无数据 | 中间_高VWAP混合排名 | 未审计 | 1 |
| uf_alpha101_075 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias), volume, 4)) - rank(ts_corr(uf_csr_low, ts_mean(amount, 50), 12)) | rank(ts_corr(close / (1 + vwap_bias), volume, 4)) - rank(ts_corr(uf_csr_low, ts_mean(amount, 50), 12)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_075 量价对比 | 未审计 | 1 |
| uf_alpha101_077 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear((high + low) / 2 - close / (1 + vwap_bias), 20)), rank(decay_linear(ts_corr((high + low) / 2, ts_m | min(rank(decay_linear((high + low) / 2 - close / (1 + vwap_bias), 20)), rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 3), 6))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_077 均价压缩 | 未审计 | 1 |
| uf_alpha101_083 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_delay((high - low) / (ts_sum(close, 5) / 5), 2)) * rank(volume)) / (((high - low) / (ts_sum(close, 5) / 5)) / ( | (rank(ts_delay((high - low) / (ts_sum(close, 5) / 5), 2)) * rank(volume)) / (((high - low) / (ts_sum(close, 5) / 5)) / (close / (1 + vwap_bias) - close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_083 振幅修正 | 未审计 | 1 |
| uf_alpha101_086 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(ts_rank(ts_corr(close, ts_sum(ts_mean(amount,20), 15), 6), 20) < rank(close - close / (1 + vwap_bias)), 1,  | -1 * if_else(ts_rank(ts_corr(close, ts_sum(ts_mean(amount,20), 15), 6), 20) < rank(close - close / (1 + vwap_bias)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_086 价格异动排名 | 未审计 | 1 |
| uf_alpha101_092 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(ts_rank(decay_linear(if_else((high + low) / 2 + close < low + open, 1, 0), 15), 19), ts_rank(decay_linear(ts_corr(uf | min(ts_rank(decay_linear(if_else((high + low) / 2 + close < low + open, 1, 0), 15), 19), ts_rank(decay_linear(ts_corr(uf_csr_low, uf_csr_adv30, 8), 7), 7)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_092 形态量额 | 未审计 | 1 |
| uf_gtja_001 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_corr(uf_mid_709caf11, uf_mid_b660f8e5, 6)) | (-1 * ts_corr(uf_mid_709caf11, uf_mid_b660f8e5, 6)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-1 | 未审计 | 1 |
| uf_gtja_005 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_max(uf_mid_b850fd75, 3)) | (-1 * ts_max(uf_mid_b850fd75, 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-5 | 未审计 | 1 |
| uf_rank_corr_hv3 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_high, uf_csr_volume, 3)) | rank(ts_corr(uf_csr_high, uf_csr_volume, 3)) | 0 | Y | NaN=暖机不足/无数据 | 中间_高量相关排名3 | 未审计 | 1 |
| uf_gtja_061 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：max(rank(decay_linear(ts_delta((amount / (volume * 100)), 1), 12)), rank(decay_linear(uf_mid_c6984c61, 17))) * -1 | max(rank(decay_linear(ts_delta((amount / (volume * 100)), 1), 12)), rank(decay_linear(uf_mid_c6984c61, 17))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-61 | 未审计 | 1 |
| uf_gtja_062 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-ts_corr(high, uf_mid_3f2a4f93, 5) | -ts_corr(high, uf_mid_3f2a4f93, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-62 | 未审计 | 1 |
| uf_gtja_064 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 4), 4)), rank(decay_linear(max(ts_corr(uf_mid_21c1d760, | max( rank(decay_linear(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 4), 4)), rank(decay_linear(max(ts_corr(uf_mid_21c1d760, uf_mid_fa80feb2, 4), 13), 14)) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-64 | 未审计 | 1 |
| uf_gtja_069 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_sdtm_69 > uf_mid_sdbm_69, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdtm_69, if_else(uf_mid_sdtm_69 == u | if_else(uf_mid_sdtm_69 > uf_mid_sdbm_69, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdtm_69, if_else(uf_mid_sdtm_69 == uf_mid_sdbm_69, 0, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdbm_69)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_069 开盘动量差 | 未审计 | 1 |
| uf_gtja_074 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_sum(low*0.35 + (amount / (volume * 100))*0.65, 20), ts_sum(ts_mean(volume, 40), 20), 7)) + rank(ts_corr( | rank(ts_corr(ts_sum(low*0.35 + (amount / (volume * 100))*0.65, 20), ts_sum(ts_mean(volume, 40), 20), 7)) + rank(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 6)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-74 | 未审计 | 1 |
| uf_gtja_101 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：((rank(ts_corr(close, ts_sum(ts_mean(volume, 30), 37), 15)) < rank(ts_corr(uf_mid_58939b52, uf_mid_6634eeb8, 11))) * -1) | ((rank(ts_corr(close, ts_sum(ts_mean(volume, 30), 37), 15)) < rank(ts_corr(uf_mid_58939b52, uf_mid_6634eeb8, 11))) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-101 | 未审计 | 1 |
| uf_gtja_119 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(volume, 5), 26), 5), 7)) - rank(decay_linear(ts_rank(t | rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(volume, 5), 26), 5), 7)) - rank(decay_linear(ts_rank(ts_min(ts_corr(uf_csr_open, uf_csr_mv15, 21), 9), 7), 8)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_119 双衰减相关差 | 未审计 | 1 |
| uf_gtja_124 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - close / (1 + vwap_bias)) / decay_linear(uf_rank_maxc30, 2) | (close - close / (1 + vwap_bias)) / decay_linear(uf_rank_maxc30, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA_124 价差/排名衰减 | 未审计 | 1 |
| uf_gtja_125 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_mean(volume, 80), 20), 20)) / rank(decay_linear(ts_delta(0.5*close | rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_mean(volume, 80), 20), 20)) / rank(decay_linear(ts_delta(0.5*close + 0.5*close / (1 + vwap_bias), 3), 16)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_125 量价相关衰减比 | 未审计 | 1 |
| uf_gtja_138 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(decay_linear(ts_delta(0.7*low + 0.3*close / (1 + vwap_bias), 3), 20)) - ts_rank(decay_linear(ts_rank(ts_corr( | -1 * (rank(decay_linear(ts_delta(0.7*low + 0.3*close / (1 + vwap_bias), 3), 20)) - ts_rank(decay_linear(ts_rank(ts_corr(ts_rank(low, 8), ts_rank(ts_mean(volume, 60), 17), 5), 19), 16), 7)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_138 加权价量衰减差 | 未审计 | 1 |
| uf_gtja_140 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear(uf_csr_open + uf_csr_low - uf_csr_high - uf_csr_close, 8)), ts_rank(decay_linear(ts_corr(ts_rank(c | min(rank(decay_linear(uf_csr_open + uf_csr_low - uf_csr_high - uf_csr_close, 8)), ts_rank(decay_linear(ts_corr(ts_rank(close, 8), ts_rank(ts_mean(volume, 60), 20), 8), 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_140 双衰减最小 | 未审计 | 1 |
| uf_gtja_141 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(uf_csr_high, uf_csr_mv15, 9)) | -1 * rank(ts_corr(uf_csr_high, uf_csr_mv15, 9)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_141 负高低量相关 | 未审计 | 1 |
| uf_gtja_142 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * uf_rank_tsrc10_142 * uf_rank_d2_142 * uf_rank_tsrvrel_142 | -1 * uf_rank_tsrc10_142 * uf_rank_d2_142 * uf_rank_tsrvrel_142 | 0 | Y | NaN=暖机不足/无数据 | GTJA_142 三重动量排名 | 未审计 | 1 |
| uf_gtja_144 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close < ts_delay(close, 1), uf_mid_144_ar, 0), 20) / ts_sum(if_else(close < ts_delay(close, 1), 1, 0), 20 | ts_sum(if_else(close < ts_delay(close, 1), uf_mid_144_ar, 0), 20) / ts_sum(if_else(close < ts_delay(close, 1), 1, 0), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_144 下跌日收益率/成交 | 未审计 | 1 |
| uf_gtja_156 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5), 3)), rank(decay_linear(-1 * ( | -1 * max(rank(decay_linear(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5), 3)), rank(decay_linear(-1 * (uf_mid_156_bin - ts_delay(uf_mid_156_bin, 2)) / uf_mid_156_bin, 3))) | 0 | Y | NaN=暖机不足/无数据 | GTJA_156 双动量排名负向 | 未审计 | 1 |
| uf_gtja_159 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：((close - ts_sum(uf_mid_159_p2, 6)) / ts_sum(uf_mid_159_p1, 6) * 288 + (close - ts_sum(uf_mid_159_p2, 12)) / ts_sum(uf_m | ((close - ts_sum(uf_mid_159_p2, 6)) / ts_sum(uf_mid_159_p1, 6) * 288 + (close - ts_sum(uf_mid_159_p2, 12)) / ts_sum(uf_mid_159_p1, 12) * 144 + (close - ts_sum(uf_mid_159_p2, 24)) / ts_sum(uf_mid_159_p1, 24) * 144) * 100 / 504 | 0 | Y | NaN=暖机不足/无数据 | GTJA_159 三窗口区间振荡 | 未审计 | 1 |
| uf_gtja_166 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：5 * ts_sum(uf_mid_166_centered, 20) / power(ts_sum(power(uf_mid_166_mp, 2), 20), 1.5) | 5 * ts_sum(uf_mid_166_centered, 20) / power(ts_sum(power(uf_mid_166_mp, 2), 20), 1.5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_166 收益动量偏度 | 未审计 | 1 |
| uf_rank_r3_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5)) | rank(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5)) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(dvwap5) | 未审计 | 1 |
| uf_gtja_172 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100  | ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_172 波动方向不对称 | 未审计 | 1 |
| uf_gtja_176 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(uf_csr_stochk, uf_csr_volume, 6) | ts_corr(uf_csr_stochk, uf_csr_volume, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_176 随机指标量相关 | 未审计 | 1 |
| uf_gtja_179 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias), volume, 4)) * rank(ts_corr(uf_csr_low, uf_csr_mv50, 12)) | rank(ts_corr(close / (1 + vwap_bias), volume, 4)) * rank(ts_corr(uf_csr_low, uf_csr_mv50, 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_179 量价双重相关 | 未审计 | 1 |
| uf_gtja_186 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 | (ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6) + ts_delay(ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6), 6)) / 2 | 0 | Y | NaN=暖机不足/无数据 | GTJA_186 波动方向平滑 | 未审计 | 1 |
| uf_kst_signal | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(uf_kst, 9) | ts_mean(uf_kst, 9) | 0 | Y | NaN=暖机不足/无数据 | KST 信号线 | 未审计 | 1 |
| uf_quan_buy_pressure | Float64 | 无量纲 | - | L4 侧表 | cs_rank(corr(ret5, volchg5, 20)) [拆两层] | (ctx.col("uf_mid_quan_bp_corr")).rank().over("date") / (ctx.col("uf_mid_quan_bp_corr")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | buy_pressure 买入压力 | 未审计 | 1 |
| uf_quan_gap_overnight | Float64 | 无量纲 | - | L4 侧表 | cs_rank(ma20(gap)) [拆两层] | (ctx.col("uf_mid_quan_go_gapma")).rank().over("date") / (ctx.col("uf_mid_quan_go_gapma")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | gap_overnight 隔夜缺口 | 未审计 | 1 |
| uf_quan_hf_pv_corr_21 | Float64 | 无量纲 | - | L4 侧表 | cs_rank(corr(close,vol,21)) [拆两层] | (ctx.col("uf_mid_quan_hfpv_corr")).rank().over("date") / (ctx.col("uf_mid_quan_hfpv_corr")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | hf_pv_corr_21 高频量价相关 | 未审计 | 1 |
| uf_quan_lvlh2_alpha21 | Float64 | 无量纲 | - | L4 侧表 | cs_rank(sig) [拆两层] | (ctx.col("uf_mid_quan_lvlh2_sig")).rank().over("date") / (ctx.col("uf_mid_quan_lvlh2_sig")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | lvlh2_alpha21 高低区间alpha | 未审计 | 1 |
| uf_quan_quantgpt_ret_vol_mom | Float64 | 无量纲 | - | L4 侧表 | cs_rank(decay5(ret*vol/adv20)) [拆两层] | (ctx.col("uf_mid_quan_qgpt_rvdl")).rank().over("date") / (ctx.col("uf_mid_quan_qgpt_rvdl")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | quantgpt_ret_vol_mom 量价动量 | 未审计 | 1 |
| uf_quan_salience_str | Float64 | 无量纲 | - | L4 侧表 | cs_rank(max_ret20/sum_abs20) [拆两层] | (ctx.col("uf_mid_quan_str_ratio")).rank().over("date") / (ctx.col("uf_mid_quan_str_ratio")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | salience_STR 收益显著性 | 未审计 | 1 |
| uf_sequ_seq_v2_rps_breakout | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | RPS60/120 双突破 + 60日新高 [拆两层] | p60 = (ctx.col("uf_mid_sequ_r60")).rank().over("date") / (ctx.col("uf_mid_sequ_r60")).count().over("date")
p120 = (ctx.col("uf_mid_sequ_r120")).rank().over("date") / (ctx.col("uf_mid_sequ_r120")).count().over("date")
c = ctx.col("close")
hh60 = ctx.col("uf_mid_sequ_hh60")
pl.when((p60 > 0.8) & (p120 > 0.7) & (c >= hh60 * 0.999)).then(1.0).otherwise(0.0) | 0 | Y | NaN=暖机不足/无数据 | seq_v2_rps_breakout RPS突破 | 未审计 | 1 |
| uf_acad_r_beta | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 (修复: 市场均值/收益正确分组) | r = ctx.col("uf_mid_rb_ret")
mk = ctx.col("uf_mid_rb_mr")
mxyc0 = (r * mk).rolling_mean(60, min_samples=60).over("symbol")
mxc0 = r.rolling_mean(60, min_samples=60).over("symbol")
myc0 = mk.rolling_mean(60, min_samples=60).over("symbol")
cv = mxyc0 - mxc0 * myc0
vr = mk.rolling_var(60, min_samples=60).over("symbol")
pl.when(vr > 0).then(cv / vr).otherwise(None) | 60 | Y | NaN=暖机不足/无数据 | Acd-r_beta (修复) | 未审计 | 2 |
| uf_alph_alpha005_v2 | Float64 | 无量纲 | - | L4 侧表 | 从 factorlib 等价移植 (修复: 时序/截面分组拆层) | r1 = ctx.col("uf_mid_a5_r1")
r2 = ctx.col("uf_mid_a5_r2")
raw = r1 * (-1 * r2.abs())
raw | 0 | Y | NaN=暖机不足/无数据 | A2-alpha005_v2 (修复) | 未审计 | 2 |
| uf_alpha101_027 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0.5 < rank(ts_sum(ts_corr(uf_csr_volume, uf_csr_vwap, 6), 2) / 2), -1, 1) | if_else(0.5 < rank(ts_sum(ts_corr(uf_csr_volume, uf_csr_vwap, 6), 2) / 2), -1, 1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_027 量价分位 | 未审计 | 1 |
| uf_alpha101_074 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close, ts_sum(ts_mean(amount, 30), 37), 15)) < rank(ts_corr(uf_rank_hvw, uf_csr_volume, 11)), -1, 0 | if_else(rank(ts_corr(close, ts_sum(ts_mean(amount, 30), 37), 15)) < rank(ts_corr(uf_rank_hvw, uf_csr_volume, 11)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_074 高VWAP量额 | 未审计 | 1 |
| uf_rank_corr_vv5 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_vwap, 5)) | rank(ts_corr(uf_csr_volume, uf_csr_vwap, 5)) | 0 | Y | NaN=暖机不足/无数据 | 中间_量价相关排名5 | 未审计 | 1 |
| uf_gtja_032 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_sum(uf_rank_corr_hv3, 3) | -1 * ts_sum(uf_rank_corr_hv3, 3) | 0 | Y | NaN=暖机不足/无数据 | GTJA_032 高低量相关排名负向 | 未审计 | 1 |
| uf_rank_corr_vv6 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_vwap, 6)) | rank(ts_corr(uf_csr_volume, uf_csr_vwap, 6)) | 0 | Y | NaN=暖机不足/无数据 | 量价6日相关排名(中间) | 未审计 | 1 |
| uf_gtja_075 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - open > 0 and uf_mid_rb_mr < 0, 1, 0), 50) / ts_sum(if_else(abs(close - open) > 0 and uf_mid_rb_mr | ts_sum(if_else(close - open > 0 and uf_mid_rb_mr < 0, 1, 0), 50) / ts_sum(if_else(abs(close - open) > 0 and uf_mid_rb_mr < 0, 1, 0), 50) | 0 | Y | NaN=暖机不足/无数据 | GTJA_075 市场跌日上涨占比 | 未审计 | 1 |
| uf_gtja_098 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_98_cond <= 0.05, -1 * (close - ts_min(close, 100)), -1 * (close - ts_delay(close, 3))) | if_else(uf_mid_98_cond <= 0.05, -1 * (close - ts_min(close, 100)), -1 * (close - ts_delay(close, 3))) | 0 | Y | NaN=暖机不足/无数据 | GTJA_098 动量偏离条件 | 未审计 | 1 |
| uf_gtja_114 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_pd114 * power(uf_csr_volume, 2) / uf_mid_114_den | uf_rank_pd114 * power(uf_csr_volume, 2) / uf_mid_114_den | 0 | Y | NaN=暖机不足/无数据 | GTJA_114 波动比率排名 | 未审计 | 1 |
| uf_gtja_130 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume,40), 9), 10)) / rank(decay_linear(ts_corr(uf_csr_vwap, uf_csr_vol | rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume,40), 9), 10)) / rank(decay_linear(ts_corr(uf_csr_vwap, uf_csr_volume, 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_130 双量价相关比 | 未审计 | 1 |
| uf_gtja_137 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：16 * uf_mid_num137 / (if_else(uf_mid_conda_137 > 0.5, uf_mid_var1_137, if_else(uf_mid_condb_137 > 0.5, uf_mid_var2_137,  | 16 * uf_mid_num137 / (if_else(uf_mid_conda_137 > 0.5, uf_mid_var1_137, if_else(uf_mid_condb_137 > 0.5, uf_mid_var2_137, uf_mid_var3_137)) + 0.0000001) * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc) | 0 | Y | NaN=暖机不足/无数据 | GTJA_137 波动加速TR | 未审计 | 1 |
| uf_gtja_154 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_154_a < uf_mid_154_c, 1, -1) | if_else(uf_mid_154_a < uf_mid_154_c, 1, -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA_154 价量比较信号 | 未审计 | 1 |
| uf_gtja_157 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_min(uf_mid_157_lhs, 5) + ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5) | ts_min(uf_mid_157_lhs, 5) + ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_157 时序动量双层排名 | 未审计 | 1 |
| uf_gtja_163 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(uf_mid_163_inner) | rank(uf_mid_163_inner) | 0 | Y | NaN=暖机不足/无数据 | GTJA_163 负收益量价排名 | 未审计 | 1 |
| uf_gtja_170 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_r1_170 * volume / ts_mean(volume, 20) * high * uf_rank_r2_170 / (ts_sum(high, 5) / 5) - uf_rank_r3_170 | uf_rank_r1_170 * volume / ts_mean(volume, 20) * high * uf_rank_r2_170 / (ts_sum(high, 5) / 5) - uf_rank_r3_170 | 0 | Y | NaN=暖机不足/无数据 | GTJA_170 量价排名组合 | 未审计 | 1 |
| uf_gtja_182 | Float64 | 无量纲 | 复权价（同列 close） | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(if_else(close - open > 0, 1, 0) == if_else(uf_mid_rb_mr > 0, 1, 0), 1, 0), 20) / 20 | ts_sum(if_else(if_else(close - open > 0, 1, 0) == if_else(uf_mid_rb_mr > 0, 1, 0), 1, 0), 20) / 20 | 0 | Y | NaN=暖机不足/无数据 | GTJA_182 与市场同向占比 | 未审计 | 1 |
| uf_gtja_190 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：log((ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, 1, 0), 20) - 1) * ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, uf_mi | log((ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, 1, 0), 20) - 1) * ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, uf_mid_sq_190, 0), 20) / (ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, 1, 0), 20) * ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, uf_mid_sq_190, 0), 20) + 0.0000001)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_190 动量偏离对数比 | 未审计 | 1 |
| uf_kst_hist | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_kst - uf_kst_signal | uf_kst - uf_kst_signal | 0 | Y | NaN=暖机不足/无数据 | KST 柱状图 | 未审计 | 1 |
| uf_kst_state | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_kst > uf_kst_signal, 1, 0) | if_else(uf_kst > uf_kst_signal, 1, 0) | 0 | Y | NaN=暖机不足/无数据 | KST 多空状态 | 未审计 | 1 |
| uf_gtja016 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_max(uf_rank_corr_vv5, 5) | -1 * ts_max(uf_rank_corr_vv5, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA016 量价相关反转 | 未审计 | 1 |
| uf_gtja_036 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_sum(uf_rank_corr_vv6, 2)) | rank(ts_sum(uf_rank_corr_vv6, 2)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_036 量价相关排名 | 未审计 | 1 |
| uf_gtja_055 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(16 * uf_mid_num137 / uf_mid_denom_55 * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc), 20) | ts_sum(16 * uf_mid_num137 / uf_mid_denom_55 * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_055 波动加速TR20 | 未审计 | 1 |
| uf_gtja_090 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(uf_mid_corr_wv5) | -1 * rank(uf_mid_corr_wv5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_090 负量价相关排名 | 未审计 | 1 |
| uf_gtja_181 | Float64 | 无量纲 | - | L4 侧表 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(uf_mid_181_ret - ts_mean(uf_mid_181_ret, 20) - power(uf_mid_181_bcent, 2), 20) / ts_sum(power(uf_mid_181_bcent, 3 | ts_sum(uf_mid_181_ret - ts_mean(uf_mid_181_ret, 20) - power(uf_mid_181_bcent, 2), 20) / ts_sum(power(uf_mid_181_bcent, 3), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_181 市场条件偏度 | 未审计 | 1 |
| pb_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 pb_latest | factor_values[pb_latest] | 0 | Y | NaN=暖机不足/无数据 | pb_latest | 值级审计 | 1 |
| roe_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 roe_latest | factor_values[roe_latest] | 0 | Y | NaN=暖机不足/无数据 | roe_latest | 值级审计 | 1 |
| gross_margin_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 gross_margin_latest | factor_values[gross_margin_latest] | 0 | Y | NaN=暖机不足/无数据 | gross_margin_latest | 值级审计 | 1 |
| net_margin_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 net_margin_latest | factor_values[net_margin_latest] | 0 | Y | NaN=暖机不足/无数据 | net_margin_latest | 值级审计 | 1 |
| revenue_yoy_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 revenue_yoy_latest | factor_values[revenue_yoy_latest] | 0 | Y | NaN=暖机不足/无数据 | revenue_yoy_latest | 值级审计 | 1 |
| net_income_yoy_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 net_income_yoy_latest | factor_values[net_income_yoy_latest] | 0 | Y | NaN=暖机不足/无数据 | net_income_yoy_latest | 值级审计 | 1 |
| debt_ratio_latest | Float64 | 无量纲 | - | L4 侧表 | 基础技术因子 debt_ratio_latest | factor_values[debt_ratio_latest] | 0 | Y | NaN=暖机不足/无数据 | debt_ratio_latest | 值级审计 | 1 |
| uf_acad_v_bm | Float64 | 无量纲 | - | L4 侧表 | 学术 v_bm: 账面市值比 = 每股净资产/股价 = 1/PB。因 bps 在因子计算前被 drop, 改用 pb_latest(=收盘价/每股净资产) 取倒数; 无量纲, 越大越便宜。[v1 误写为 pb_latest/close = 1/bps(量纲 1/元), 已修正] | (1.0 / ctx.col("pb_latest").clip(lower_bound=1e-6)) | 0 | Y | NaN=暖机不足/无数据 | Acd-v_bm | 值级审计 | 2 |
| data_date | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |

## ext_data/hb_progress

layer=`L4 侧表` · frequency=1d（按日分区） · dedup_key=symbol,date · pit=n/a · adjust_basis=- · missing=单文件快照；无行=该表未发布

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 侧表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| section | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| seq | Int64 | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| title | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| value | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| status | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| detail | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |
| source | String | - | - | L4 侧表 | （未登记字段，待补） |  | 0 | Y |  |  | 未登记 | r16b.1 |

## factor_values

layer=`L4` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=同 yearly + 因子列 · missing=NaN=因子暖机不足/无数据；不在行=不在 PIT 宇宙

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L4 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L4 | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L4 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| raw_close | Float64 | 元 | 未复权 | L4 | 未复权收盘价（源站原始价） |  | 0 | Y |  | std_raw_close | 已审计 | r16b.1 |
| raw_high | Float64 | 元 | 未复权 | L4 | 未复权最高价 |  | 0 | Y |  | std_raw_high | 已审计 | r16b.1 |
| raw_low | Float64 | 元 | 未复权 | L4 | 未复权最低价 |  | 0 | Y |  | std_raw_low | 已审计 | r16b.1 |
| turnover_rate | Float64 | % | - | L4 | 换手率（百分比；5.0=5%） | volume(股) / float_shares(股) * 100（float_shares 由 financials_shares 万股×1e4 按 announce_date 因果对齐） | 0 | Y |  | std_turnover_rate | 已审计 | r16b.1 |
| consecutive_limit_ups | UInt32 | 天 | - | L4 | 连续涨停天数（0=非涨停） |  | 0 | Y |  | std_consecutive_limit_ups | 已审计 | r16b.1 |
| consecutive_limit_downs | UInt32 | 天 | - | L4 | 连续跌停天数（0=非跌停） |  | 0 | Y |  | std_consecutive_limit_downs | 已审计 | r16b.1 |
| quote_ts | Int64 | epoch | - | L4 | 行情快照时间戳（源站报价时间；停牌/无快照为 null） |  | 0 | Y | 大量 null；部分分区缺该列（schema 漂移） | std_quote_ts | 已审计（全空列，不可用） | r16b.1 |
| mkt_ret_1d | Float64 | 比例 | - | L4 | 全市场等权均价日收益（按 date 截面均价后 shift(1)） | mean(close over date) / shift(1) - 1 | 1 | Y |  | std_mkt_ret_1d | 已审计 | r16b.1 |
| prev_close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L4 | 前收盘价（复权序列内） |  | 1 | Y |  | std_prev_close | 已审计 | r16b.1 |
| ma5 | Float64 | 无量纲 | - | L4 | 基础技术因子 ma5 | factor_values[ma5] | 0 | Y | NaN=暖机不足/无数据 | ma5 | 值级审计 | 1 |
| ma10 | Float64 | 无量纲 | - | L4 | 基础技术因子 ma10 | factor_values[ma10] | 0 | Y | NaN=暖机不足/无数据 | ma10 | 值级审计 | 1 |
| ma20 | Float64 | 无量纲 | - | L4 | 基础技术因子 ma20 | factor_values[ma20] | 0 | Y | NaN=暖机不足/无数据 | ma20 | 值级审计 | 1 |
| ma30 | Float64 | 无量纲 | - | L4 | 基础技术因子 ma30 | factor_values[ma30] | 0 | Y | NaN=暖机不足/无数据 | ma30 | 值级审计 | 1 |
| ma60 | Float64 | 无量纲 | - | L4 | 基础技术因子 ma60 | factor_values[ma60] | 0 | Y | NaN=暖机不足/无数据 | ma60 | 值级审计 | 1 |
| ema5 | Float64 | 无量纲 | - | L4 | 基础技术因子 ema5 | factor_values[ema5] | 0 | Y | NaN=暖机不足/无数据 | ema5 | 值级审计 | 1 |
| ema10 | Float64 | 无量纲 | - | L4 | 基础技术因子 ema10 | factor_values[ema10] | 0 | Y | NaN=暖机不足/无数据 | ema10 | 值级审计 | 1 |
| ema20 | Float64 | 无量纲 | - | L4 | 基础技术因子 ema20 | factor_values[ema20] | 0 | Y | NaN=暖机不足/无数据 | ema20 | 值级审计 | 1 |
| ema30 | Float64 | 无量纲 | - | L4 | 基础技术因子 ema30 | factor_values[ema30] | 0 | Y | NaN=暖机不足/无数据 | ema30 | 值级审计 | 1 |
| ema60 | Float64 | 无量纲 | - | L4 | 基础技术因子 ema60 | factor_values[ema60] | 0 | Y | NaN=暖机不足/无数据 | ema60 | 值级审计 | 1 |
| vol_ma5 | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_ma5 | factor_values[vol_ma5] | 0 | Y | NaN=暖机不足/无数据 | vol_ma5 | 值级审计 | 1 |
| vol_ma10 | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_ma10 | factor_values[vol_ma10] | 0 | Y | NaN=暖机不足/无数据 | vol_ma10 | 值级审计 | 1 |
| high_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 high_60d | factor_values[high_60d] | 0 | Y | NaN=暖机不足/无数据 | high_60d | 值级审计 | 1 |
| low_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 low_60d | factor_values[low_60d] | 0 | Y | NaN=暖机不足/无数据 | low_60d | 值级审计 | 1 |
| macd_dif | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_dif | factor_values[macd_dif] | 0 | Y | NaN=暖机不足/无数据 | macd_dif | 值级审计 | 1 |
| boll_upper | Float64 | 无量纲 | - | L4 | 基础技术因子 boll_upper | factor_values[boll_upper] | 0 | Y | NaN=暖机不足/无数据 | boll_upper | 值级审计 | 1 |
| boll_lower | Float64 | 无量纲 | - | L4 | 基础技术因子 boll_lower | factor_values[boll_lower] | 0 | Y | NaN=暖机不足/无数据 | boll_lower | 值级审计 | 1 |
| macd_dea | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_dea | factor_values[macd_dea] | 0 | Y | NaN=暖机不足/无数据 | macd_dea | 值级审计 | 1 |
| macd_hist | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_hist | factor_values[macd_hist] | 0 | Y | NaN=暖机不足/无数据 | macd_hist | 值级审计 | 1 |
| kdj_k | Float64 | 无量纲 | - | L4 | 基础技术因子 kdj_k | factor_values[kdj_k] | 0 | Y | NaN=暖机不足/无数据 | kdj_k | 值级审计 | 1 |
| kdj_d | Float64 | 无量纲 | - | L4 | 基础技术因子 kdj_d | factor_values[kdj_d] | 0 | Y | NaN=暖机不足/无数据 | kdj_d | 值级审计 | 1 |
| kdj_j | Float64 | 无量纲 | - | L4 | 基础技术因子 kdj_j | factor_values[kdj_j] | 0 | Y | NaN=暖机不足/无数据 | kdj_j | 值级审计 | 1 |
| atr_14 | Float64 | 无量纲 | - | L4 | 基础技术因子 atr_14 | factor_values[atr_14] | 0 | Y | NaN=暖机不足/无数据 | atr_14 | 值级审计 | 1 |
| vol_ratio_5d | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_ratio_5d | factor_values[vol_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | vol_ratio_5d | 值级审计 | 1 |
| momentum_5d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_5d | factor_values[momentum_5d] | 0 | Y | NaN=暖机不足/无数据 | momentum_5d | 值级审计 | 1 |
| momentum_10d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_10d | factor_values[momentum_10d] | 0 | Y | NaN=暖机不足/无数据 | momentum_10d | 值级审计 | 1 |
| momentum_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_20d | factor_values[momentum_20d] | 0 | Y | NaN=暖机不足/无数据 | momentum_20d | 值级审计 | 1 |
| momentum_30d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_30d | factor_values[momentum_30d] | 0 | Y | NaN=暖机不足/无数据 | momentum_30d | 值级审计 | 1 |
| momentum_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_60d | factor_values[momentum_60d] | 0 | Y | NaN=暖机不足/无数据 | momentum_60d | 值级审计 | 1 |
| change_pct | Float64 | 比例 | - | L4 | 日涨跌幅（小数，0.05=5%；= close/prev_close-1） | factor_values[change_pct] | 0 | Y | NaN=暖机不足/无数据 | change_pct | 值级审计 | 1 |
| change_amount | Float64 | 无量纲 | - | L4 | 基础技术因子 change_amount | factor_values[change_amount] | 0 | Y | NaN=暖机不足/无数据 | change_amount | 值级审计 | 1 |
| amplitude | Float64 | 比例 | - | L4 | 振幅（小数；= (high-low)/prev_close） | factor_values[amplitude] | 0 | Y | NaN=暖机不足/无数据 | amplitude | 值级审计 | 1 |
| annual_vol_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 annual_vol_20d | factor_values[annual_vol_20d] | 0 | Y | NaN=暖机不足/无数据 | annual_vol_20d | 值级审计 | 1 |
| rsi_6 | Float64 | 无量纲 | - | L4 | 基础技术因子 rsi_6 | factor_values[rsi_6] | 0 | Y | NaN=暖机不足/无数据 | rsi_6 | 值级审计 | 1 |
| rsi_14 | Float64 | 无量纲 | - | L4 | 基础技术因子 rsi_14 | factor_values[rsi_14] | 0 | Y | NaN=暖机不足/无数据 | rsi_14 | 值级审计 | 1 |
| rsi_24 | Float64 | 无量纲 | - | L4 | 基础技术因子 rsi_24 | factor_values[rsi_24] | 0 | Y | NaN=暖机不足/无数据 | rsi_24 | 值级审计 | 1 |
| debt_ratio_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 debt_ratio_latest | factor_values[debt_ratio_latest] | 0 | Y | NaN=暖机不足/无数据 | debt_ratio_latest | 值级审计 | 1 |
| gross_margin_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 gross_margin_latest | factor_values[gross_margin_latest] | 0 | Y | NaN=暖机不足/无数据 | gross_margin_latest | 值级审计 | 1 |
| net_income_yoy_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 net_income_yoy_latest | factor_values[net_income_yoy_latest] | 0 | Y | NaN=暖机不足/无数据 | net_income_yoy_latest | 值级审计 | 1 |
| net_margin_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 net_margin_latest | factor_values[net_margin_latest] | 0 | Y | NaN=暖机不足/无数据 | net_margin_latest | 值级审计 | 1 |
| pb_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 pb_latest | factor_values[pb_latest] | 0 | Y | NaN=暖机不足/无数据 | pb_latest | 值级审计 | 1 |
| revenue_yoy_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 revenue_yoy_latest | factor_values[revenue_yoy_latest] | 0 | Y | NaN=暖机不足/无数据 | revenue_yoy_latest | 值级审计 | 1 |
| roe_latest | Float64 | 无量纲 | - | L4 | 基础技术因子 roe_latest | factor_values[roe_latest] | 0 | Y | NaN=暖机不足/无数据 | roe_latest | 值级审计 | 1 |
| uf_acad_l_ami | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ((ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).abs() / ctx.col("amount").clip(lower_bound=1)).rolling_mean(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Acd-l_ami | 值级审计 | 1 |
| uf_acad_l_dtva | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_mean(252).over("symbol").clip(lower_bound=1).log() | 252 | Y | NaN=暖机不足/无数据 | Acd-l_dtva | 值级审计 | 1 |
| uf_acad_l_dtvm | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_mean(21).over("symbol").clip(lower_bound=1).log() | 21 | Y | NaN=暖机不足/无数据 | Acd-l_dtvm | 值级审计 | 1 |
| uf_acad_l_size | Float64 | 无量纲 | - | L4 | 学术 l_size: log(流通市值) [circ_cap 由 amount×100/turnover 推导, 已验证平安银行 ±7%] | ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0).log() | 0 | Y | NaN=暖机不足/无数据 | Acd-l_size | 值级审计 | 1 |
| uf_acad_l_size3 | Float64 | 无量纲 | - | L4 | 学术 l_size3: log(circ_cap)^3 | ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0).log() ** 3 | 0 | Y | NaN=暖机不足/无数据 | Acd-l_size3 | 值级审计 | 1 |
| uf_acad_l_turna | Float64 | 无量纲 | - | L4 | 学术 l_turna: log(年化换手) [amount/circ_cap rolling 252] | (ctx.col("amount") / ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0)).rolling_mean(252).over("symbol").clip(lower_bound=1e-9).log() | 252 | Y | NaN=暖机不足/无数据 | Acd-l_turna | 值级审计 | 1 |
| uf_acad_l_turnm | Float64 | 无量纲 | - | L4 | 学术 l_turnm: log(月化换手) [amount/circ_cap rolling 21] | (ctx.col("amount") / ((ctx.col("amount") * 100.0 / ctx.col("turnover_rate").clip(lower_bound=1e-6))).clip(lower_bound=1.0)).rolling_mean(21).over("symbol").clip(lower_bound=1e-9).log() | 21 | Y | NaN=暖机不足/无数据 | Acd-l_turnm | 值级审计 | 1 |
| uf_acad_l_vdtv | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ctx.col("amount").rolling_std(120).over("symbol").clip(lower_bound=1).log() | 120 | Y | NaN=暖机不足/无数据 | Acd-l_vdtv | 值级审计 | 1 |
| uf_acad_p_52w | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").rolling_max(252).over("symbol")) | 252 | Y | NaN=暖机不足/无数据 | Acd-p_52w | 值级审计 | 1 |
| uf_acad_p_m1 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(42).over("symbol") - 1) | 42 | Y | NaN=暖机不足/无数据 | Acd-p_m1 | 值级审计 | 1 |
| uf_acad_p_m11 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(252).over("symbol") - 1) | 252 | Y | NaN=暖机不足/无数据 | Acd-p_m11 | 值级审计 | 1 |
| uf_acad_p_m24 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(525).over("symbol") - 1) | 525 | Y | NaN=暖机不足/无数据 | Acd-p_m24 | 值级审计 | 1 |
| uf_acad_p_m3 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(84).over("symbol") - 1) | 84 | Y | NaN=暖机不足/无数据 | Acd-p_m3 | 值级审计 | 1 |
| uf_acad_p_m6 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(147).over("symbol") - 1) | 147 | Y | NaN=暖机不足/无数据 | Acd-p_m6 | 值级审计 | 1 |
| uf_acad_p_mchg | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | ((ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(147).over("symbol") - 1) - (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(273).over("symbol") - 1)) | 273 | Y | NaN=暖机不足/无数据 | Acd-p_mchg | 值级审计 | 1 |
| uf_acad_p_mdr | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).rolling_max(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Acd-p_mdr | 值级审计 | 1 |
| uf_acad_p_season | Int8 | 无量纲 | - | L4 | 学术因子 p_season: 12月=1 (季节效应), 依赖 date 列 | (ctx.col("date").dt.month() == 12).cast(pl.Int8) | 0 | Y | NaN=暖机不足/无数据 | Acd-p_season | 值级审计 | 1 |
| uf_acad_r_tv | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1).rolling_std(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | Acd-r_tv | 值级审计 | 1 |
| uf_acad_v_bm | Float64 | 无量纲 | - | L4 | 学术 v_bm: 账面市值比 = 每股净资产/股价 = 1/PB。因 bps 在因子计算前被 drop, 改用 pb_latest(=收盘价/每股净资产) 取倒数; 无量纲, 越大越便宜。[v1 误写为 pb_latest/close = 1/bps(量纲 1/元), 已修正] | (1.0 / ctx.col("pb_latest").clip(lower_bound=1e-6)) | 0 | Y | NaN=暖机不足/无数据 | Acd-v_bm | 值级审计 | 2 |
| uf_alph_alpha026_v2 | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | v = ctx.col("volume")
h = ctx.col("high")
rv = v.rank().over("date") / v.count().over("date")
rh = h.rank().over("date") / h.count().over("date")
mxy0 = (rv * rh).rolling_mean(5, min_samples=3).over("symbol")
mx0 = rv.rolling_mean(5, min_samples=3).over("symbol")
my0 = rh.rolling_mean(5, min_samples=3).over("symbol")
sx0 = rv.rolling_std(5, min_samples=3, ddof=0).over("symbol")
sy0 = rh.rolling_std(5, min_samples=3, ddof=0).over("symbol")
c5 = (mxy0 - mx0 * my0) / (sx0 * sy0)
raw = -1 * c5.rolling_max(3, min_samples=2).over("symbol")
raw
 | 5 | Y | NaN=暖机不足/无数据 | A2-alpha026_v2 | 静态审计 | 1 |
| uf_csr_open | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) | rank(open) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_开盘 | 未审计 | 1 |
| uf_csr_volume | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(volume) | rank(volume) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_成交量 | 未审计 | 1 |
| uf_csr_low | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(low) | rank(low) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_最低 | 未审计 | 1 |
| uf_alpha101_007 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume, 20) < volume, -1 * ts_rank(abs(ts_delta(close, 7)), 60) * sign(ts_delta(close, 7)), -1) | if_else(ts_mean(volume, 20) < volume, -1 * ts_rank(abs(ts_delta(close, 7)), 60) * sign(ts_delta(close, 7)), -1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_007 放量反转 | 未审计 | 1 |
| uf_alpha101_009 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0 < ts_min(ts_delta(close, 1), 5), ts_delta(close, 1), if_else(ts_max(ts_delta(close, 1), 5) < 0, ts_delta(close | if_else(0 < ts_min(ts_delta(close, 1), 5), ts_delta(close, 1), if_else(ts_max(ts_delta(close, 1), 5) < 0, ts_delta(close, 1), -ts_delta(close, 1))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_009 短期动量 | 未审计 | 1 |
| uf_alpha101_010 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/alpha/alpha010.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
d1 = c - c.shift(1).over("symbol")
mx = d1.rolling_max(4, min_samples=4).over("symbol")
mn = d1.rolling_min(4, min_samples=4).over("symbol")
pl.when(mx < 0.0).then(d1).otherwise(pl.when(mn > 0.0).then(d1).otherwise(-1.0 * d1)) | 4 | Y | NaN=暖机不足/无数据 | Alpha010 趋势确认变化 | 值级审计 | 1 |
| uf_alpha101_012 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：sign(ts_delta(volume,1)) * (-1 * ts_delta(close,1)) | sign(ts_delta(volume,1)) * (-1 * ts_delta(close,1)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_012 量价方向 | 未审计 | 1 |
| uf_csr_close | Float64 | 无量纲 | 复权价（同列 close） | L4 | 两段注册试验 | rank(close) | 0 | Y | NaN=暖机不足/无数据 | 收盘截面排名 | 值级审计 | 1 |
| uf_csr_high | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high) | rank(high) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_最高 | 未审计 | 1 |
| uf_alpha101_018 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close - open), 5) + (close - open) + ts_corr(close, open, 10)) | -1 * rank(ts_std(abs(close - open), 5) + (close - open) + ts_corr(close, open, 10)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_018 日内反转 | 未审计 | 2 |
| uf_alpha101_019 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * sign(close - ts_delay(close, 7) + ts_delta(close, 7))) * (1 + rank(1 + ts_sum(change_pct, 250))) | (-1 * sign(close - ts_delay(close, 7) + ts_delta(close, 7))) * (1 + rank(1 + ts_sum(change_pct, 250))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_019 长期反转 | 未审计 | 1 |
| uf_alpha101_020 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(open - ts_delay(high, 1))) * rank(open - ts_delay(close, 1)) * rank(open - ts_delay(low, 1)) | (-1 * rank(open - ts_delay(high, 1))) * rank(open - ts_delay(close, 1)) * rank(open - ts_delay(low, 1)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_020 跳空反转 | 未审计 | 1 |
| uf_alpha101_021 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_sum(close,8)/8 + ts_std(close,8) < ts_sum(close,2)/2, -1, if_else(ts_sum(close,2)/2 < ts_sum(close,8)/8 - ts_ | if_else(ts_sum(close,8)/8 + ts_std(close,8) < ts_sum(close,2)/2, -1, if_else(ts_sum(close,2)/2 < ts_sum(close,8)/8 - ts_std(close,8), 1, if_else(volume/ts_mean(amount,20) >= 1, 1, -1))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_021 波动动量切换 | 未审计 | 1 |
| uf_alpha101_028 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale(ts_corr(ts_mean(volume, 20), low, 5) + (high + low) / 2 - close) | scale(ts_corr(ts_mean(volume, 20), low, 5) + (high + low) / 2 - close) | 0 | Y | NaN=暖机不足/无数据 | A101-28 | 未审计 | 1 |
| uf_alpha101_030 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(1 - rank(sign(ts_delta(close,1)) + sign(ts_delta(close,2)) + sign(ts_delta(close,3)))) * ts_sum(volume, 5) / ts_sum(vol | (1 - rank(sign(ts_delta(close,1)) + sign(ts_delta(close,2)) + sign(ts_delta(close,3)))) * ts_sum(volume, 5) / ts_sum(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_030 量能方向 | 未审计 | 1 |
| uf_alpha101_032 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：scale((ts_sum(close, 7) / 7 - close)) + 20 * scale(ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230)) | scale((ts_sum(close, 7) / 7 - close)) + 20 * scale(ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230)) | 0 | Y | NaN=暖机不足/无数据 | A101-32 | 未审计 | 1 |
| uf_alpha101_034 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((1 - rank(ts_std(change_pct, 2) / ts_std(change_pct, 5))) + (1 - rank(ts_delta(close, 1)))) | rank((1 - rank(ts_std(change_pct, 2) / ts_std(change_pct, 5))) + (1 - rank(ts_delta(close, 1)))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_034 波动比反转 | 未审计 | 1 |
| uf_alpha101_036 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：2.21 * rank(ts_corr((close - open), ts_delay(volume, 1), 15)) + 0.7 * rank(open - close) + 0.73 * rank(ts_rank(ts_delay( | 2.21 * rank(ts_corr((close - open), ts_delay(volume, 1), 15)) + 0.7 * rank(open - close) + 0.73 * rank(ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5)) + rank(abs(ts_corr((amount / (volume * 100)), ts_mean(volume, 20), 6))) + 0.6 * rank((ts_sum(close, 200) / 200 - open) * (close - open)) | 0 | Y | NaN=暖机不足/无数据 | A101-36 | 未审计 | 1 |
| uf_alpha101_037 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_delay(open - close, 1), close, 200)) + rank(open - close) | rank(ts_corr(ts_delay(open - close, 1), close, 200)) + rank(open - close) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_037 开收时序 | 未审计 | 1 |
| uf_alpha101_038 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_rank(close, 10)) * rank(close / open) | -1 * rank(ts_rank(close, 10)) * rank(close / open) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_038 收盘反转 | 未审计 | 1 |
| uf_alpha101_039 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9)))) * (1 + rank(ts_sum(change_pct, | -1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9)))) * (1 + rank(ts_sum(change_pct, 250))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_039 缩量反转 | 未审计 | 1 |
| uf_alpha101_045 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 2) * rank(ts_corr(ts_sum(close, 5), ts_sum(clos | -1 * (rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 2) * rank(ts_corr(ts_sum(close, 5), ts_sum(close, 20), 2))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_045 量价多层 | 未审计 | 1 |
| uf_alpha101_049 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 [repair2: per-symbol grouping] | c = ctx.col("close")
cond = ((c.shift(20).over("symbol") - c.shift(10).over("symbol")) / 10 - (c.shift(10).over("symbol") - c) / 10) < -0.1
pl.when(cond).then(1.0).otherwise(-1.0 * (c - c.shift(1).over("symbol"))) | 20 | Y | NaN=暖机不足/无数据 | ALPHA101_049 | 值级审计 | 1 |
| uf_alpha101_051 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/alpha/alpha051.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
p10 = c.shift(10).over("symbol")
p20 = c.shift(20).over("symbol")
p1 = c.shift(1).over("symbol")
sa = (p20 - p10) / 10.0
sb = (p10 - c) / 10.0
cur = sa - sb
pl.when(cur < -0.05).then(1.0).otherwise(-1.0 * (c - p1)) | 20 | Y | NaN=暖机不足/无数据 | Alpha051 曲率反转 | 值级审计 | 1 |
| uf_alpha101_052 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：((-1 * ts_min(low, 5) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum(change_pct, 240) - ts_sum(change_pct, 20)) / 220)) * | ((-1 * ts_min(low, 5) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum(change_pct, 240) - ts_sum(change_pct, 20)) / 220)) * ts_rank(volume, 5) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_052 低点动量 | 未审计 | 1 |
| uf_alpha101_053 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_delta(((close - low) - (high - close)) / (close - low), 9) | -1 * ts_delta(((close - low) - (high - close)) / (close - low), 9) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_053 收盘位置 | 未审计 | 1 |
| uf_alpha101_054 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ((low - close) * (power(open,4) * open)) / ((low - high) * (power(close,4) * close)) | -1 * ((low - close) * (power(open,4) * open)) / ((low - high) * (power(close,4) * close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_054 位置反转 | 未审计 | 1 |
| uf_alpha101_060 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ( 2 * scale(rank(((close - low) - (high - close)) / (high - low) * volume)) - scale(rank(ts_argmax(close, 10))) ) | -1 * ( 2 * scale(rank(((close - low) - (high - close)) / (high - low) * volume)) - scale(rank(ts_argmax(close, 10))) ) | 0 | Y | NaN=暖机不足/无数据 | A101-60 | 未审计 | 1 |
| uf_csr_adv15 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 15)) | rank(ts_mean(amount, 15)) | 0 | Y | NaN=暖机不足/无数据 | 中间_15日均额排名 | 未审计 | 1 |
| uf_alpha101_084 | Float64 | 无量纲 | - | L4 | 由 factorlib/alpha/alpha084.py 等价改写，与其 compute() 逐值一致 (med_rel=0) | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
mx = vw.rolling_max(15, min_samples=15).over("symbol")
d = vw - mx
(((d).rolling_rank(21, method="average", min_samples=21).over("symbol") - 1.0) / 20.0) | 21 | Y | NaN=暖机不足/无数据 | Alpha084 VWAP距高点时序排名 | 值级审计 | 1 |
| uf_csr_adv30 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 30)) | rank(ts_mean(amount, 30)) | 0 | Y | NaN=暖机不足/无数据 | 中间_30日均额排名 | 未审计 | 1 |
| uf_alpha101_099 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum((high + low) / 2, 20), ts_sum(ts_mean(amount, 60), 20), 9)) < rank(ts_corr(low, volume, 6)), | if_else(rank(ts_corr(ts_sum((high + low) / 2, 20), ts_sum(ts_mean(amount, 60), 20), 9)) < rank(ts_corr(low, volume, 6)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_099 均价量额 | 未审计 | 1 |
| uf_alpha_custom_kurt_filter | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/alpha/alpha_custom_kurt_filter.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
p = c.shift(1).over("symbol")
r = c / p - 1.0
r.rolling_kurtosis(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | Alpha 峰度过滤 | 值级审计 | 1 |
| uf_alpha_custom_zscore_5d | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/alpha/alpha_custom_zscore_5d.py 等价改写，并与其 compute() 逐值/秩比对通过 | c = ctx.col("close")
m = c.rolling_mean(5, min_samples=5).over("symbol")
s = c.rolling_std(5, min_samples=5).over("symbol")
-1.0 * (c - m) / s | 5 | Y | NaN=暖机不足/无数据 | Alpha 5日 zscore 反转 | 值级审计 | 1 |
| uf_csr_adv40 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 40)) | rank(ts_mean(amount, 40)) | 0 | Y | NaN=暖机不足/无数据 | 40日成交额截面rank | 未审计 | 1 |
| uf_csr_adv60 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(amount, 60)) | rank(ts_mean(amount, 60)) | 0 | Y | NaN=暖机不足/无数据 | 60日成交额截面rank | 未审计 | 1 |
| uf_csr_mv15 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 15)) | rank(ts_mean(volume, 15)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv15 | 未审计 | 1 |
| uf_csr_mv40 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 40)) | rank(ts_mean(volume, 40)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv40 | 未审计 | 1 |
| uf_csr_mv50 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 50)) | rank(ts_mean(volume, 50)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv50 | 未审计 | 1 |
| uf_csr_mv60 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 60)) | rank(ts_mean(volume, 60)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv60 | 未审计 | 1 |
| uf_csr_mv80 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_mean(volume, 80)) | rank(ts_mean(volume, 80)) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_mv80 | 未审计 | 1 |
| uf_csr_returns | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(change_pct) | rank(change_pct) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_日涨幅 | 未审计 | 1 |
| uf_csr_stochk | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)) * 100) | rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)) * 100) | 0 | Y | NaN=暖机不足/无数据 | 中间: uf_csr_stochk | 未审计 | 1 |
| uf_gith_coskew60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | Git-coskew60 共偏度 = E[r_i·m²]/E[m²], m=全市场等权均价日收益(面板列 mkt_ret_1d, 按日期序列计算规避个股停牌错位) | m2 = ctx.col("mkt_ret_1d") * ctx.col("mkt_ret_1d")
r = ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1
erm2 = (r * m2).rolling_mean(60, min_samples=60).over("symbol")
em2 = m2.rolling_mean(60, min_samples=60).over("symbol")
pl.when(em2 > 0).then(erm2 / em2).otherwise(None) | 60 | Y | NaN=暖机不足/无数据 | Git-coskew60 | 值级审计 | 2 |
| uf_gith_efficiency_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | num = ctx.col("close").diff(20).over("symbol").abs().over("symbol")
den = ctx.col("close").diff(1).over("symbol").abs().rolling_sum(20).over("symbol")
(num / (den + 1e-12)) | 20 | Y | NaN=暖机不足/无数据 | Git-efficiency_ratio | 值级审计 | 1 |
| uf_gith_fractal_dimension | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
n = 20
hr = h.rolling_max(n, min_samples=n).over("symbol") - l.rolling_min(n, min_samples=n).over("symbol")
leg = ((1.0 / n) ** 2 + (c.diff(1).over("symbol") / (hr + 1e-9)) ** 2).sqrt()
tot = leg.rolling_sum(n, min_samples=n).over("symbol")
pl.when(tot > 0).then(1.0 + (tot.log() + 0.5772156649 * n) / n).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | Git-fractal_dimension | 值级审计 | 1 |
| uf_gith_hl_52w_disposition | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ((ctx.col("close") - ctx.col("low").rolling_min(252).over("symbol"))
                     / (ctx.col("high").rolling_max(252).over("symbol") - ctx.col("low").rolling_min(252).over("symbol") + 1e-9)) | 252 | Y | NaN=暖机不足/无数据 | Git-hl_52w_disposition | 值级审计 | 1 |
| uf_gith_idiovola_clmx | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | v_absret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0).abs()
v_absret_lag = v_absret.shift(1).over("symbol")
v_absret_lag.rolling_std(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | Git-idiovola_clmx | 值级审计 | 1 |
| uf_gith_kurt21_returns | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_kurtosis(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-kurt21_returns | 值级审计 | 3 |
| uf_gith_maxret_bcw | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_max(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-maxret_bcw | 值级审计 | 1 |
| uf_gith_mom12m_jt | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(252).over("symbol") - 1.0) | 252 | Y | NaN=暖机不足/无数据 | Git-mom12m_jt | 值级审计 | 1 |
| uf_gith_overnight_intraday_spread | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | (ctx.col("close") / ctx.col("open") - ctx.col("open") / ctx.col("close").shift(1).over("symbol")) | 1 | Y | NaN=暖机不足/无数据 | Git-overnight_intraday_spread | 值级审计 | 1 |
| uf_gith_pvcorr_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | c = ctx.col("close")
v = ctx.col("volume")
r = c / c.shift(1).over("symbol") - 1
vc = v / v.shift(1).over("symbol") - 1
rl = r.shift(1).over("symbol")
vl = vc.shift(1).over("symbol")
pl.rolling_corr(rl, vl, window_size=21, min_samples=21).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | Git-pvcorr_21 | 值级审计 | 3 |
| uf_gith_resmom_6m | Float64 | 无量纲 | 复权价（同列 close） | L4 | GitHub resmom_6m: 个股6月残余动量 (动量-市场截面均值) [warmup ~127d] \| 2026-12-13 改为分步物化: 原单表达式形式在 polars 中形成嵌套窗口(截面 over 套时序窗口), 静默返回全 null。 | mom = ctx.col("close").shift(21).over("symbol") / ctx.col("close").shift(126).over("symbol") - 1.0
mom - mom.mean().over("date") | 126 | Y | NaN=暖机不足/无数据 | Git-resmom_6m | 已审计（全空列，不可用） | 1 |
| uf_gith_skew21_lottery | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | v_ret = (ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1.0)
v_ret_lag = v_ret.shift(1).over("symbol")
v_ret_lag.rolling_skew(21).over("symbol") | 21 | Y | NaN=暖机不足/无数据 | Git-skew21_lottery | 值级审计 | 1 |
| uf_gith_winner_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 | 30日上涨占比 (sum_horizontal 30 项展开为单表达式) | c = ctx.col("close")
((c < c.shift(1).over("symbol")).cast(pl.Float64) + (c < c.shift(2).over("symbol")).cast(pl.Float64) + (c < c.shift(3).over("symbol")).cast(pl.Float64) + (c < c.shift(4).over("symbol")).cast(pl.Float64) + (c < c.shift(5).over("symbol")).cast(pl.Float64) + (c < c.shift(6).over("symbol")).cast(pl.Float64) + (c < c.shift(7).over("symbol")).cast(pl.Float64) + (c < c.shift(8).over("symbol")).cast(pl.Float64) + (c < c.shift(9).over("symbol")).cast(pl.Float64) + (c < c.shift(10).over("symbol")).cast(pl.Float64) + (c < c.shift(11).over("symbol")).cast(pl.Float64) + (c < c.shift(12).over("symbol")).cast(pl.Float64) + (c < c.shift(13).over("symbol")).cast(pl.Float64) + (c < c.shift(14).over("symbol")).cast(pl.Float64) + (c < c.shift(15).over("symbol")).cast(pl.Float64) + (c < c.shift(16).over("symbol")).cast(pl.Float64) + (c < c.shift(17).over("symbol")).cast(pl.Float64) + (c < c.shift(18).over("symbol")).cast(pl.Float64) + (c < c.shift(19).over("symbol")).cast(pl.Float64) + (c < c.shift(20).over("symbol")).cast(pl.Float64) + (c < c.shift(21).over("symbol")).cast(pl.Float64) + (c < c.shift(22).over("symbol")).cast(pl.Float64) + (c < c.shift(23).over("symbol")).cast(pl.Float64) + (c < c.shift(24).over("symbol")).cast(pl.Float64) + (c < c.shift(25).over("symbol")).cast(pl.Float64) + (c < c.shift(26).over("symbol")).cast(pl.Float64) + (c < c.shift(27).over("symbol")).cast(pl.Float64) + (c < c.shift(28).over("symbol")).cast(pl.Float64) + (c < c.shift(29).over("symbol")).cast(pl.Float64) + (c < c.shift(30).over("symbol")).cast(pl.Float64)) / 30.0 | 30 | Y | NaN=暖机不足/无数据 | winner_ratio 30日上涨占比 | 值级审计 | 1 |
| uf_gtja086 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 > 0.25, -1, if_else((ts_de | if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 > 0.25, -1, if_else((ts_delay(close, 20) - ts_delay(close, 10)) / 10 - (ts_delay(close, 10) - close) / 10 < 0, 1, -1 * ts_delta(close, 1))) | 0 | Y | NaN=暖机不足/无数据 | GTJA086 趋势形态反转 | 未审计 | 1 |
| uf_gtja095 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_std(amount, 20)) | rank(ts_std(amount, 20)) | 0 | Y | NaN=暖机不足/无数据 | GTJA095 成交额波动 | 未审计 | 1 |
| uf_gtja_002 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_delta((((close - low) - (high - close)) / (high - low)), 1)) | (-1 * ts_delta((((close - low) - (high - close)) / (high - low)), 1)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-2 | 未审计 | 1 |
| uf_gtja_003 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
inner = pl.when(c > pc).then(pl.min_horizontal(l, pc)).otherwise(pl.max_horizontal(h, pc))
x = pl.when(c == pc).then(0.0).otherwise(c - inner)
x.rolling_sum(6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA_003 | 值级审计 | 1 |
| uf_gtja_004 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
v = ctx.col("volume")
m8 = c.rolling_mean(8, min_samples=8).over("symbol")
s8 = c.rolling_std(8, min_samples=8).over("symbol")
m2 = c.rolling_mean(2, min_samples=2).over("symbol")
mv = v.rolling_mean(20, min_samples=20).over("symbol")
pl.when(m8 + s8 < m2).then(-1.0).when(m2 < m8 - s8).then(1.0).when(v / mv >= 1.0).then(1.0).otherwise(-1.0) | 20 | Y | NaN=暖机不足/无数据 | GTJA004 波动区间择向 | 值级审计 | 1 |
| uf_gtja_006 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(sign(ts_delta((open * 0.85 + high * 0.15), 4))) * -1) | (rank(sign(ts_delta((open * 0.85 + high * 0.15), 4))) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-6 | 未审计 | 1 |
| uf_gtja_008 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(((high+low)/2)*0.2 + (amount / (volume * 100))*0.8, 4) * -1) | rank(ts_delta(((high+low)/2)*0.2 + (amount / (volume * 100))*0.8, 4) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-8 | 未审计 | 1 |
| uf_gtja_009 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 7, 2) | ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 7, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA-9 | 未审计 | 1 |
| uf_gtja_010 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
p = c.shift(1).over("symbol")
r = c / p - 1.0
sd = r.rolling_std(20, min_samples=20).over("symbol")
x = pl.when(r < 0.0).then(sd).otherwise(c)
pl.max_horizontal(x * x, pl.lit(5.0)) | 20 | Y | NaN=暖机不足/无数据 | GTJA010 波动平方下限 | 值级审计 | 1 |
| uf_gtja_011 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum((2*close - low - high) / (high - low) * volume, 6) | ts_sum((2*close - low - high) / (high - low) * volume, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA-11 | 未审计 | 1 |
| uf_gtja_012 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_sum((amount / (volume * 100)),10)/10) * (-1 * rank(abs(close - (amount / (volume * 100))))) | rank(open - ts_sum((amount / (volume * 100)),10)/10) * (-1 * rank(abs(close - (amount / (volume * 100))))) | 0 | Y | NaN=暖机不足/无数据 | GTJA-12 | 未审计 | 1 |
| uf_gtja_014 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 5) | close - ts_delay(close, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-14 | 未审计 | 1 |
| uf_gtja_019 | Float64 | 无量纲 | - | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
p = vw.shift(6).over("symbol")
pl.when(vw < p).then((vw - p) / p).when(vw == p).then(0.0).otherwise((vw - p) / vw) | 6 | Y | NaN=暖机不足/无数据 | GTJA019 VWAP非对称变动 | 值级审计 | 1 |
| uf_gtja_020 | Float64 | 无量纲 | - | L4 | 补齐缺口 factor_dsl_v3_prev ok | ((amount / (volume * 100)) - ts_delay((amount / (volume * 100)), 6)) / ts_delay((amount / (volume * 100)), 6) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA020 成交额变化 | 值级审计 | 2 |
| uf_gtja_021 | Float64 | 无量纲 | - | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
y = vw.rolling_mean(6, min_samples=6).over("symbol")
(2.5*y.shift(0).over("symbol") + 1.5*y.shift(1).over("symbol") + 0.5*y.shift(2).over("symbol") + -0.5*y.shift(3).over("symbol") + -1.5*y.shift(4).over("symbol") + -2.5*y.shift(5).over("symbol")) / 17.5 | 6 | Y | NaN=暖机不足/无数据 | GTJA021 VWAP回归斜率 | 值级审计 | 1 |
| uf_gtja_022 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma((close - ts_mean(close,6))/ts_mean(close,6) - ts_delay((close - ts_mean(close,6))/ts_mean(close,6), 3), 12, 1) | ts_sma((close - ts_mean(close,6))/ts_mean(close,6) - ts_delay((close - ts_mean(close,6))/ts_mean(close,6), 3), 12, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-22 | 未审计 | 1 |
| uf_gtja_023 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
pc = c.shift(1).over("symbol")
s = c.rolling_std(20).over("symbol")
up = pl.when(c > pc).then(s).otherwise(0.0).ewm_mean(alpha=1/20, adjust=False).over("symbol")
dn = pl.when(c <= pc).then(s).otherwise(0.0).ewm_mean(alpha=1/20, adjust=False).over("symbol")
pl.when((up + dn) > 0).then(up / (up + dn) * 100).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | GTJA_023 | 值级审计 | 1 |
| uf_gtja_024 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 5), 5, 1) | ts_sma(close - ts_delay(close, 5), 5, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-24 | 未审计 | 1 |
| uf_gtja_025 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9))))) * (1 + rank(ts_sum((close /  | (-1 * rank(ts_delta(close, 7) * (1 - rank(decay_linear(volume / ts_mean(volume, 20), 9))))) * (1 + rank(ts_sum((close / ts_delay(close, 1) - 1), 250))) | 0 | Y | NaN=暖机不足/无数据 | GTJA-25 | 未审计 | 1 |
| uf_gtja_026 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close, 7) - close) + ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230) | (ts_mean(close, 7) - close) + ts_corr((amount / (volume * 100)), ts_delay(close, 5), 230) | 0 | Y | NaN=暖机不足/无数据 | GTJA-26 | 未审计 | 1 |
| uf_gtja_027 | Float64 | 无量纲 | - | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | a = ctx.col("amount")
v = ctx.col("volume")
vw = a / v.clip(lower_bound=1e-9)
p3 = vw.shift(3).over("symbol")
p6 = vw.shift(6).over("symbol")
x = (vw / p3 - 1.0) * 100.0 + (vw / p6 - 1.0) * 100.0
x.ewm_mean(alpha=1.0/12.0, ignore_nulls=True).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA027 SMA12(vwap 3d+6d 动量) | 值级审计 | 1 |
| uf_gtja_029 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 6)) / ts_delay(close, 6) * volume | (close - ts_delay(close, 6)) / ts_delay(close, 6) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA-29 | 未审计 | 1 |
| uf_gtja_031 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 12)) / ts_mean(close, 12) * 100 | (close - ts_mean(close, 12)) / ts_mean(close, 12) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-31 | 未审计 | 1 |
| uf_gtja_033 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(((-1 * ts_min(low, 5)) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum((close / ts_delay(close, 1) - 1), 240) - ts_sum((c | (((-1 * ts_min(low, 5)) + ts_delay(ts_min(low, 5), 5)) * rank((ts_sum((close / ts_delay(close, 1) - 1), 240) - ts_sum((close / ts_delay(close, 1) - 1), 20)) / 220)) * ts_rank(volume, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-33 | 未审计 | 1 |
| uf_gtja_034 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 12) / close | ts_mean(close, 12) / close | 0 | Y | NaN=暖机不足/无数据 | GTJA-34 | 未审计 | 1 |
| uf_gtja_035 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(ts_delta(open, 1), 15)), rank(decay_linear(ts_corr(volume, open*0.65 + close*0.35, 17), 7)) ) * - | min( rank(decay_linear(ts_delta(open, 1), 15)), rank(decay_linear(ts_corr(volume, open*0.65 + close*0.35, 17), 7)) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-35 | 未审计 | 1 |
| uf_gtja_037 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank((ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5)) - ts_delay(ts_sum(open, 5) * ts_sum((close / t | -1 * rank((ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5)) - ts_delay(ts_sum(open, 5) * ts_sum((close / ts_delay(close, 1) - 1), 5), 10)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-37 | 未审计 | 1 |
| uf_gtja_038 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else((ts_mean(high, 20) < high), (-1 * ts_delta(high, 2)), 0) | if_else((ts_mean(high, 20) < high), (-1 * ts_delta(high, 2)), 0) | 0 | Y | NaN=暖机不足/无数据 | GTJA-38 | 未审计 | 1 |
| uf_gtja_039 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta(close, 2), 8)) - rank(decay_linear(ts_corr((amount / (volume * 100))*0.3 + open*0.7, ts_sum( | (rank(decay_linear(ts_delta(close, 2), 8)) - rank(decay_linear(ts_corr((amount / (volume * 100))*0.3 + open*0.7, ts_sum(ts_mean(volume, 180), 37), 14), 12))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-39 | 未审计 | 1 |
| uf_gtja_040 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
a = pl.when(c > pc).then(v).otherwise(0.0).rolling_sum(26).over("symbol")
b = pl.when(c <= pc).then(v).otherwise(0.0).rolling_sum(26).over("symbol")
pl.when(b > 0).then(a / b * 100).otherwise(None) | 26 | Y | NaN=暖机不足/无数据 | GTJA_040 | 值级审计 | 1 |
| uf_gtja_041 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(max(ts_delta((amount / (volume * 100)), 3), 5)) * -1 | rank(max(ts_delta((amount / (volume * 100)), 3), 5)) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-41 | 未审计 | 1 |
| uf_gtja_043 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | GTJA_043 | 值级审计 | 1 |
| uf_gtja_044 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(decay_linear(ts_corr(low, ts_mean(volume, 10), 7), 6), 4) + ts_rank(decay_linear(ts_delta((amount / (volume * 10 | ts_rank(decay_linear(ts_corr(low, ts_mean(volume, 10), 7), 6), 4) + ts_rank(decay_linear(ts_delta((amount / (volume * 100)), 3), 10), 15) | 0 | Y | NaN=暖机不足/无数据 | GTJA-44 | 未审计 | 1 |
| uf_gtja_045 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(close*0.6 + open*0.4, 1)) * rank(ts_corr((amount / (volume * 100)), ts_mean(volume, 150), 15)) | rank(ts_delta(close*0.6 + open*0.4, 1)) * rank(ts_corr((amount / (volume * 100)), ts_mean(volume, 150), 15)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-45 | 未审计 | 1 |
| uf_gtja_046 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(close,3) + ts_mean(close,6) + ts_mean(close,12) + ts_mean(close,24)) / (4 * close) | (ts_mean(close,3) + ts_mean(close,6) + ts_mean(close,12) + ts_mean(close,24)) / (4 * close) | 0 | Y | NaN=暖机不足/无数据 | GTJA-46 | 未审计 | 1 |
| uf_gtja_048 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(sign(close - ts_delay(close,1)) + sign(ts_delay(close,1) - ts_delay(close,2)) + sign(ts_delay(close,2) - ts_de | -1 * rank(sign(close - ts_delay(close,1)) + sign(ts_delay(close,1) - ts_delay(close,2)) + sign(ts_delay(close,2) - ts_delay(close,3))) * ts_sum(volume,5) / ts_sum(volume,20) | 0 | Y | NaN=暖机不足/无数据 | GTJA-48 | 未审计 | 1 |
| uf_gtja_049 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_del | ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1)))), 12) / (ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), 0, max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1)))), 12) + ts_sum(if_else(high + low >= ts_delay(high, 1) + ts_delay(low, 1), max(abs(high - ts_delay(high,1)), abs(low - ts_delay(low,1))), 0), 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_049 下跌区间占比 | 未审计 | 1 |
| uf_gtja_052 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(max(0, high - ts_delay((high+low+close)/3, 1)), 26) / ts_sum(max(0, ts_delay((high+low+close)/3, 1) - low), 26) * | ts_sum(max(0, high - ts_delay((high+low+close)/3, 1)), 26) / ts_sum(max(0, ts_delay((high+low+close)/3, 1) - low), 26) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-52 | 未审计 | 1 |
| uf_gtja_053 | Float64 | 无量纲 | 复权价（同列 close） | L4 | COUNT 类；修正为按股票分组滚动 | c = ctx.col("close")
up = (c > c.shift(1).over("symbol")).cast(pl.Float64)
up.rolling_sum(12).over("symbol") / 12 * 100 | 12 | Y | NaN=暖机不足/无数据 | GTJA-53 上涨日占比12 | 值级审计 | 2 |
| uf_gtja_054 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_std(abs(close-open) + (close-open), 10) + ts_corr(close, open, 10)) | -1 * rank(ts_std(abs(close-open) + (close-open), 10) + ts_corr(close, open, 10)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-54 | 未审计 | 1 |
| uf_gtja_056 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(ts_sum((high+low)/2, 19), ts_sum(ts_mean(volume,40), 19), 13)) | -1 * rank(ts_corr(ts_sum((high+low)/2, 19), ts_sum(ts_mean(volume,40), 19), 13)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_056 高低量相关负向 | 未审计 | 1 |
| uf_gtja_059 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
inner = pl.when(c > pc).then(pl.min_horizontal(l, pc)).otherwise(pl.max_horizontal(h, pc))
x = pl.when(c == pc).then(0.0).otherwise(c - inner)
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_059 | 值级审计 | 1 |
| uf_gtja_060 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(((close - low) - (high - close)) / (high - low) * volume, 20) | ts_sum(((close - low) - (high - close)) / (high - low) * volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA-60 | 未审计 | 1 |
| uf_gtja_065 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(close, 6) / close | ts_mean(close, 6) / close | 0 | Y | NaN=暖机不足/无数据 | GTJA_065 6日均价/价格 | 未审计 | 1 |
| uf_gtja_066 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 6)) / ts_mean(close, 6) * 100 | (close - ts_mean(close, 6)) / ts_mean(close, 6) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_066 6日乖离率 | 未审计 | 1 |
| uf_gtja_067 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), 0), 24, 1) / ts_sma(abs(close-ts_delay(close,1)), 24, 1) * 100 | ts_sma(max(close-ts_delay(close,1), 0), 24, 1) / ts_sma(abs(close-ts_delay(close,1)), 24, 1) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-67 | 未审计 | 1 |
| uf_gtja_068 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 15, 2) | ts_sma(((high+low)/2 - (ts_delay(high,1)+ts_delay(low,1))/2) * (high-low)/volume, 15, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA-68 | 未审计 | 1 |
| uf_gtja_070 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(amount, 6) | ts_std(amount, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_070 6日成交额标准差 | 未审计 | 1 |
| uf_gtja_071 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_mean(close, 24)) / ts_mean(close, 24) * 100 | (close - ts_mean(close, 24)) / ts_mean(close, 24) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_071 24日乖离率 | 未审计 | 1 |
| uf_gtja_073 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(decay_linear(decay_linear(ts_corr(close, volume, 10), 16), 4), 5) - rank(decay_linear(ts_corr((amount / (vo | -1 * ts_rank(decay_linear(decay_linear(ts_corr(close, volume, 10), 16), 4), 5) - rank(decay_linear(ts_corr((amount / (volume * 100)), ts_mean(volume, 30), 4), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-73 | 未审计 | 1 |
| uf_gtja_076 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(abs(close / ts_delay(close, 1) - 1) / volume, 20) / ts_mean(abs(close / ts_delay(close, 1) - 1) / volume, 20) | ts_std(abs(close / ts_delay(close, 1) - 1) / volume, 20) / ts_mean(abs(close / ts_delay(close, 1) - 1) / volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_076 波动/相对量比 | 未审计 | 1 |
| uf_gtja_077 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：min( rank(decay_linear(((high+low)/2 + high) - ((amount / (volume * 100)) + high), 20)), rank(decay_linear(ts_corr((high | min( rank(decay_linear(((high+low)/2 + high) - ((amount / (volume * 100)) + high), 20)), rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume, 40), 3), 6)) ) | 0 | Y | NaN=暖机不足/无数据 | GTJA-77 | 未审计 | 1 |
| uf_gtja_078 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：((high+low+close)/3 - ts_mean((high+low+close)/3, 12)) / (0.015 * ts_mean(abs(close - ts_mean((high+low+close)/3, 12)),  | ((high+low+close)/3 - ts_mean((high+low+close)/3, 12)) / (0.015 * ts_mean(abs(close - ts_mean((high+low+close)/3, 12)), 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-78 | 未审计 | 1 |
| uf_gtja_079 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(close-ts_delay(close,1), 0), 12, 1) / ts_sma(abs(close-ts_delay(close,1)), 12, 1) * 100 | ts_sma(max(close-ts_delay(close,1), 0), 12, 1) / ts_sma(abs(close-ts_delay(close,1)), 12, 1) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-79 | 未审计 | 1 |
| uf_gtja_080 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(volume - ts_delay(volume, 5)) / ts_delay(volume, 5) * 100 | (volume - ts_delay(volume, 5)) / ts_delay(volume, 5) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_080 量5日变化率 | 未审计 | 1 |
| uf_gtja_084 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_084 | 值级审计 | 1 |
| uf_gtja_085 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume / ts_mean(volume, 20), 20) * ts_rank(-1 * ts_delta(close, 7), 8) | ts_rank(volume / ts_mean(volume, 20), 20) * ts_rank(-1 * ts_delta(close, 7), 8) | 0 | Y | NaN=暖机不足/无数据 | GTJA-85 | 未审计 | 1 |
| uf_gtja_087 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(decay_linear(ts_delta((amount / (volume * 100)), 4), 7)) + ts_rank(decay_linear(((low*0.9 + low*0.1) - (amount / ( | (rank(decay_linear(ts_delta((amount / (volume * 100)), 4), 7)) + ts_rank(decay_linear(((low*0.9 + low*0.1) - (amount / (volume * 100))) / (open - (high+low)/2), 11), 7)) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-87 | 未审计 | 1 |
| uf_gtja_091 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(close - ts_max(close, 5)) * rank(ts_corr(ts_mean(volume, 40), low, 5)) | -1 * rank(close - ts_max(close, 5)) * rank(ts_corr(ts_mean(volume, 40), low, 5)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-91 | 未审计 | 1 |
| uf_gtja_092 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_delta(close*0.35 + (amount / (volume * 100))*0.65, 2), 3)), ts_rank(decay_linear(abs(ts_corr(t | max( rank(decay_linear(ts_delta(close*0.35 + (amount / (volume * 100))*0.65, 2), 3)), ts_rank(decay_linear(abs(ts_corr(ts_mean(volume, 180), close, 13)), 5), 15) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-92 | 未审计 | 1 |
| uf_gtja_093 | Float64 | 无量纲 | - | L4 | 旧库公式 T2 Python 移植 | o = ctx.col("open")
l = ctx.col("low")
po = o.shift(1).over("symbol")
x = pl.when(o >= po).then(0.0).otherwise(pl.max_horizontal(o - l, o - po))
x.rolling_sum(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | GTJA_093 | 值级审计 | 1 |
| uf_gtja_094 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 旧库公式 T2 Python 移植 | c = ctx.col("close")
v = ctx.col("volume")
pc = c.shift(1).over("symbol")
x = pl.when(c > pc).then(v).otherwise(pl.when(c < pc).then(-v).otherwise(0.0))
x.rolling_sum(30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | GTJA_094 | 值级审计 | 1 |
| uf_gtja_097 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 10) | ts_std(volume, 10) | 0 | Y | NaN=暖机不足/无数据 | GTJA_097 10日量标准差 | 未审计 | 1 |
| uf_gtja_100 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_std(volume, 20) | ts_std(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_100 20日量标准差 | 未审计 | 1 |
| uf_gtja_102 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(max(volume-ts_delay(volume,1),0),6,1)/ ts_sma(abs(volume-ts_delay(volume,1)),6,1)*100 | ts_sma(max(volume-ts_delay(volume,1),0),6,1)/ ts_sma(abs(volume-ts_delay(volume,1)),6,1)*100 | 0 | Y | NaN=暖机不足/无数据 | GTJA-102 | 未审计 | 1 |
| uf_gtja_103 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_max(high, 20) - close) / (ts_max(high, 20) - ts_min(low, 20) + 0.0000001) * 100 | (ts_max(high, 20) - close) / (ts_max(high, 20) - ts_min(low, 20) + 0.0000001) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_103 20日相对低位(近似) | 未审计 | 1 |
| uf_gtja_106 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：close - ts_delay(close, 20) | close - ts_delay(close, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_106 20日动量 | 未审计 | 1 |
| uf_gtja_110 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(high - ts_delay(close,1) > 0, high - ts_delay(close,1), 0), 20) / ts_sum(if_else(ts_delay(close,1) - low  | ts_sum(if_else(high - ts_delay(close,1) > 0, high - ts_delay(close,1), 0), 20) / ts_sum(if_else(ts_delay(close,1) - low > 0, ts_delay(close,1) - low, 0), 20) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_110 上下影线比 | 未审计 | 1 |
| uf_gtja_112 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) - ts_sum(if_else(close - ts_delay(clos | (ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) - ts_sum(if_else(close - ts_delay(close,1) < 0, ts_delay(close,1) - close, 0), 12)) / (ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) + ts_sum(if_else(close - ts_delay(close,1) < 0, ts_delay(close,1) - close, 0), 12)) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_112 上涨下跌动能差 | 未审计 | 1 |
| uf_gtja_113 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 20) * rank(ts_corr(ts_sum(ts_delay(close,5), 5), | -1 * rank(ts_sum(ts_delay(close, 5), 20) / 20) * ts_corr(close, volume, 20) * rank(ts_corr(ts_sum(ts_delay(close,5), 5), ts_sum(ts_delay(close, 5), 20), 20)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_113 三重量价相关 | 未审计 | 1 |
| uf_rank_pd114 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delay((high - low) / ts_mean(close, 5), 2)) | rank(ts_delay((high - low) / ts_mean(close, 5), 2)) | 0 | Y | NaN=暖机不足/无数据 | 114: rank(delay(rng/ma5,2)) | 未审计 | 1 |
| uf_gtja_117 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_rank(volume, 32) * (1 - ts_rank(close + high - low, 16)) * (1 - ts_rank(close / ts_delay(close, 1) - 1, 32)) | ts_rank(volume, 32) * (1 - ts_rank(close + high - low, 16)) * (1 - ts_rank(close / ts_delay(close, 1) - 1, 32)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_117 量价时序综合 | 未审计 | 1 |
| uf_gtja_118 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(high - open, 20) / ts_sum(open - low, 20) * 100 | ts_sum(high - open, 20) / ts_sum(open - low, 20) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_118 开口相对区间偏度 | 未审计 | 1 |
| uf_gtja_122 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
lg = c.log()
e1 = lg.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
s3 = e2.ewm_mean(alpha=0.15384615384615385, ignore_nulls=True).over("symbol")
d = s3.shift(1).over("symbol")
(s3 - d) / d | 1 | Y | NaN=暖机不足/无数据 | GTJA122 三次SMA对数动量 | 值级审计 | 1 |
| uf_gtja_123 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_corr(ts_sum((high+low)/2, 20), ts_sum(ts_mean(volume,60), 20), 9)) < rank(ts_corr(low, volume, 6))) * -1 | (rank(ts_corr(ts_sum((high+low)/2, 20), ts_sum(ts_mean(volume,60), 20), 9)) < rank(ts_corr(low, volume, 6))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-123 | 未审计 | 1 |
| uf_rank_maxc30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_max(close, 30)) | rank(ts_max(close, 30)) | 0 | Y | NaN=暖机不足/无数据 | 124: rank(ts_max(close,30)) | 未审计 | 1 |
| uf_gtja_127 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(power(100 * (close - ts_max(close, 12)) / ts_max(close, 12), 2), 12) | ts_mean(power(100 * (close - ts_max(close, 12)) / ts_max(close, 12), 2), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_127 12日波动强度 | 未审计 | 1 |
| uf_gtja_128 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
pt = tp.shift(1).over("symbol")
up = pl.when(tp > pt).then(tp * v).otherwise(0.0)
dn = pl.when(tp <= pt).then(tp * v).otherwise(0.0)
a = up.rolling_sum(14, min_samples=14).over("symbol")
b = dn.rolling_sum(14, min_samples=14).over("symbol")
100.0 - 100.0 / (1.0 + a / (b + 1e-07)) | 14 | Y | NaN=暖机不足/无数据 | GTJA128 加权资金流 | 值级审计 | 1 |
| uf_gtja_129 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(close,1) < 0, abs(close - ts_delay(close,1)), 0), 12) | ts_sum(if_else(close - ts_delay(close,1) < 0, abs(close - ts_delay(close,1)), 0), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_129 12日跌幅和 | 未审计 | 1 |
| uf_gtja_134 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 12)) / ts_delay(close, 12) * volume | (close - ts_delay(close, 12)) / ts_delay(close, 12) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA_134 12日动量×量 | 未审计 | 1 |
| uf_gtja_136 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_delta(close / ts_delay(close, 1) - 1, 3)) * ts_corr(open, volume, 10) | -1 * rank(ts_delta(close / ts_delay(close, 1) - 1, 3)) * ts_corr(open, volume, 10) | 0 | Y | NaN=暖机不足/无数据 | GTJA_136 负动量×开量相关 | 未审计 | 1 |
| uf_rank_d2_142 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close - 2 * ts_delay(close, 1) + ts_delay(close, 2)) | rank(close - 2 * ts_delay(close, 1) + ts_delay(close, 2)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(d2) | 未审计 | 1 |
| uf_rank_tsrc10_142 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(close, 10)) | rank(ts_rank(close, 10)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(tsr(c,10)) | 未审计 | 1 |
| uf_rank_tsrvrel_142 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_rank(volume / ts_mean(volume, 20), 5)) | rank(ts_rank(volume / ts_mean(volume, 20), 5)) | 0 | Y | NaN=暖机不足/无数据 | 142: rank(tsr(vrel,5)) | 未审计 | 1 |
| uf_gtja_145 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(volume, 9) - ts_mean(volume, 26)) / ts_mean(volume, 12) * 100 | (ts_mean(volume, 9) - ts_mean(volume, 26)) / ts_mean(volume, 12) * 100 | 0 | Y | NaN=暖机不足/无数据 | GTJA_145 量均线动能 | 未审计 | 1 |
| uf_gtja_148 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(rank(ts_corr(open, ts_sum(ts_mean(volume, 60), 9), 6)) < rank(open - ts_min(open, 14)), 1, 0) | -1 * if_else(rank(ts_corr(open, ts_sum(ts_mean(volume, 60), 9), 6)) < rank(open - ts_min(open, 14)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | GTJA_148 开量相关判断 | 未审计 | 1 |
| uf_gtja_150 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close + high + low) / 3 * log(volume) | (close + high + low) / 3 * log(volume) | 0 | Y | NaN=暖机不足/无数据 | GTJA_150 典型价×量 | 未审计 | 1 |
| uf_gtja_151 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sma(close - ts_delay(close, 20), 20, 1) | ts_sma(close - ts_delay(close, 20), 20, 1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-151 | 未审计 | 1 |
| uf_gtja_161 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 12) | ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_161 12日真实波幅均值 | 未审计 | 1 |
| uf_gtja_165 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_max(ts_sum(close - ts_mean(close, 48), 48), 48) - ts_min(ts_sum(close - ts_mean(close, 48), 48), 48) / ts_std(close,  | ts_max(ts_sum(close - ts_mean(close, 48), 48), 48) - ts_min(ts_sum(close - ts_mean(close, 48), 48), 48) / ts_std(close, 48) | 0 | Y | NaN=暖机不足/无数据 | GTJA_165 48日波动区间 | 未审计 | 1 |
| uf_gtja_167 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) | ts_sum(if_else(close - ts_delay(close,1) > 0, close - ts_delay(close,1), 0), 12) | 0 | Y | NaN=暖机不足/无数据 | GTJA_167 12日涨幅和 | 未审计 | 1 |
| uf_gtja_168 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * volume / ts_mean(volume, 20) | -1 * volume / ts_mean(volume, 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_168 负量比 | 未审计 | 1 |
| uf_rank_r1_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(1 / close) | rank(1 / close) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(1/c) | 未审计 | 1 |
| uf_rank_r2_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high - close) | rank(high - close) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(h-c) | 未审计 | 1 |
| uf_gtja_175 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 6) | ts_mean(max(max(high - low, abs(ts_delay(close,1) - high)), abs(ts_delay(close,1) - low)), 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_175 6日真实波幅 | 未审计 | 1 |
| uf_gtja_178 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - ts_delay(close, 1)) / ts_delay(close, 1) * volume | (close - ts_delay(close, 1)) / ts_delay(close, 1) * volume | 0 | Y | NaN=暖机不足/无数据 | GTJA_178 1日动量×量 | 未审计 | 1 |
| uf_gtja_180 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_mean(volume,20) < volume, -ts_rank(abs(ts_delta(close,7)),60) * sign(ts_delta(close,7)), -volume) | if_else(ts_mean(volume,20) < volume, -ts_rank(abs(ts_delta(close,7)),60) * sign(ts_delta(close,7)), -volume) | 0 | Y | NaN=暖机不足/无数据 | GTJA-180 | 未审计 | 1 |
| uf_gtja_183 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 由 factorlib/gtja 的官方实现等价改写，并与其逐值比对通过 | c = ctx.col("close")
m24 = c.rolling_mean(24, min_samples=24).over("symbol")
d = c - m24
s = d.rolling_sum(24, min_samples=24).over("symbol")
hi = s.rolling_max(24, min_samples=24).over("symbol")
lo = s.rolling_min(24, min_samples=24).over("symbol")
sd = c.rolling_std(24, min_samples=24).over("symbol")
hi - lo / sd | 24 | Y | NaN=暖机不足/无数据 | GTJA183 偏离和区间/波动 | 值级审计 | 1 |
| uf_gtja_187 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(open <= ts_delay(open, 1), 0, max(high - open, open - ts_delay(open, 1))), 20) | ts_sum(if_else(open <= ts_delay(open, 1), 0, max(high - open, open - ts_delay(open, 1))), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_187 20日上攻量 | 未审计 | 1 |
| uf_gtja_189 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(close - ts_mean(close, 6)), 6) | ts_mean(abs(close - ts_mean(close, 6)), 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_189 6日均线绝对偏差 | 未审计 | 1 |
| uf_gtja_191 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(ts_mean(volume,20), low, 5) + (high+low)/2 - close | ts_corr(ts_mean(volume,20), low, 5) + (high+low)/2 - close | 0 | Y | NaN=暖机不足/无数据 | GTJA-191 | 未审计 | 1 |
| uf_idio20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 20日特质波动率=std(r-rm,20), rm=当日横截面等权市场收益. 复现旧策略V17排序键 | r = ctx.col("close") / ctx.col("close").shift(1).over("symbol") - 1
rm = r.mean().over("date")
idio = (r - rm).rolling_std(20, min_samples=20).over("symbol")
idio | 20 | Y | NaN=暖机不足/无数据 | IDIO20_特质波动率20日 | 已审计（全空列，不可用） | 1 |
| uf_kst | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：1 * ts_mean(100 * ts_delta(close, 10) / ts_delay(close, 10), 10) + 2 * ts_mean(100 * ts_delta(close, 15) / ts_delay(clos | 1 * ts_mean(100 * ts_delta(close, 10) / ts_delay(close, 10), 10) + 2 * ts_mean(100 * ts_delta(close, 15) / ts_delay(close, 15), 10) + 3 * ts_mean(100 * ts_delta(close, 20) / ts_delay(close, 20), 10) + 4 * ts_mean(100 * ts_delta(close, 30) / ts_delay(close, 30), 15) | 0 | Y | NaN=暖机不足/无数据 | KST 确然指标 | 未审计 | 1 |
| uf_rank_dlogvol2 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_delta(log(volume), 2)) | rank(ts_delta(log(volume), 2)) | 0 | Y | NaN=暖机不足/无数据 | 中间_量变化排名 | 未审计 | 1 |
| uf_rank_ocratio | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - open) / open) | rank((close - open) / open) | 0 | Y | NaN=暖机不足/无数据 | 中间_开收比排名 | 未审计 | 1 |
| uf_quan_amp_20d_std | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
amp_std = amp.rolling_std(window_size=20, min_samples=10).over("symbol")
v_asd = amp_std
v_asd
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_20d_std | 值级审计 | 1 |
| uf_quan_amp_ratio_20d | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
amp_20d = amp.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_amp20 = amp_20d
v_amp20
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_ratio_20d | 值级审计 | 1 |
| uf_quan_amp_skew_20d | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | amp = ctx.col("high") / ctx.col("low") - 1
mean20 = amp.rolling_mean(window_size=20, min_samples=10).over("symbol")
std20 = amp.rolling_std(window_size=20, min_samples=10).over("symbol")
skew = ((amp - mean20) ** 3) / (std20 ** 3 + 1e-8)
skew_ma = skew.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_ask = skew_ma
v_ask
 | 0 | Y | NaN=暖机不足/无数据 | QPB-amp_skew_20d | 值级审计 | 1 |
| uf_quan_high_tight_flag_score | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | high40 = ctx.col("high").rolling_max(window_size=40, min_samples=20).over("symbol").shift(1).over("symbol")
low40 = ctx.col("low").rolling_min(window_size=40, min_samples=20).over("symbol").shift(1).over("symbol")
mom40 = high40 / (low40 + 1e-8) - 1
high10 = ctx.col("high").rolling_max(window_size=10, min_samples=7).over("symbol").shift(1).over("symbol")
low10 = ctx.col("low").rolling_min(window_size=10, min_samples=7).over("symbol").shift(1).over("symbol")
cons10 = high10 / (low10 + 1e-8) - 1
score = mom40 * 0.6 - cons10 * 0.4
v_htf = score
v_htf
 | 1 | Y | NaN=暖机不足/无数据 | QPB-high_tight_flag_score | 值级审计 | 1 |
| uf_quan_limit_up_shakeout_score | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ret2 = ctx.col("close").shift(1).over("symbol") / ctx.col("close").shift(2).over("symbol") - 1
is_limitup = (ret2 >= 0.095).cast(pl.Float64)
is_red = (ctx.col("close") < ctx.col("open")).cast(pl.Float64)
vol_yest = ctx.col("volume").shift(1).over("symbol")
vol_ratio = ctx.col("volume") / (vol_yest + 1e-8)
support_hold = (ctx.col("low") >= ctx.col("close").shift(1).over("symbol")).cast(pl.Float64)
score = is_limitup * pl.max_horizontal(vol_ratio - 1, pl.lit(0.0)) * is_red * support_hold
score_smooth = score.rolling_mean(window_size=5, min_samples=2).over("symbol")
v_lush = score_smooth
v_lush
 | 2 | Y | NaN=暖机不足/无数据 | QPB-limit_up_shakeout_score | 值级审计 | 1 |
| uf_quan_ma5_ma20_diff | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ma5 = ctx.col("close").rolling_mean(window_size=5, min_samples=3).over("symbol")
ma20 = ctx.col("close").rolling_mean(window_size=20, min_samples=10).over("symbol")
diff = (ma5 - ma20) / (ctx.col("close") + 1e-8)
v_m5m20 = diff
v_m5m20
 | 0 | Y | NaN=暖机不足/无数据 | QPB-ma5_ma20_diff | 值级审计 | 1 |
| uf_quan_money_flow_20d | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 | c = ctx.col("close")
v = ctx.col("volume")
h = ctx.col("high")
l = ctx.col("low")
tp = (h + l + c) / 3
mf = tp * v
pc = c.shift(1).over("symbol")
pos = pl.when(c > pc).then(mf).otherwise(0.0).rolling_sum(20, min_samples=20).over("symbol")
neg = pl.when(c < pc).then(mf).otherwise(0.0).rolling_sum(20, min_samples=20).over("symbol")
pl.when((pos + neg) > 0).then(100 * pos / (pos + neg)).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | QPB-money_flow_20d | 值级审计 | 1 |
| uf_quan_quantgpt_vwap_decay | Float64 | 无量纲 | 复权价（同列 close） | L4 | QuantGPT vwap_decay: close/vwap 10日衰减均量比 [vwap=amount/volume] | (ctx.col("close") / (ctx.col("amount") / ctx.col("volume").clip(lower_bound=1.0))).rolling_mean(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | Q-gpt_vwap_decay | 值级审计 | 1 |
| uf_quan_std_lower_shadow | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | lower = pl.min_horizontal(ctx.col("open"), ctx.col("close")) - ctx.col("low")
lower_ma5 = lower.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = lower / (lower_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_sls = raw_ts
v_sls
 | 1 | Y | NaN=暖机不足/无数据 | QPB-std_lower_shadow | 值级审计 | 1 |
| uf_quan_std_upper_shadow | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | upper = ctx.col("high") - pl.max_horizontal(ctx.col("open"), ctx.col("close"))
upper_ma5 = upper.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = upper / (upper_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_sus = raw_ts
v_sus
 | 1 | Y | NaN=暖机不足/无数据 | QPB-std_upper_shadow | 值级审计 | 1 |
| uf_quan_turtle_breakout_20d | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | new_high = ctx.col("high").rolling_max(window_size=20, min_samples=15).over("symbol").shift(1).over("symbol")
brk = (ctx.col("close") - new_high) / (new_high + 1e-8)
brk_clip = pl.max_horizontal(brk, pl.lit(-0.05))
brk_clip = pl.min_horizontal(brk_clip, pl.lit(0.10))
sm = brk_clip.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_tur = sm
v_tur
 | 1 | Y | NaN=暖机不足/无数据 | QPB-turtle_breakout_20d | 值级审计 | 1 |
| uf_quan_upper_shadow_ratio | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | body = ctx.col("close") - ctx.col("open")
upper_shadow = ctx.col("high") - pl.max_horizontal(ctx.col("open"), ctx.col("close"))
lower_shadow = pl.min_horizontal(ctx.col("open"), ctx.col("close")) - ctx.col("low")
raw = (upper_shadow - lower_shadow) / (ctx.col("high") - ctx.col("low") + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=5).over("symbol")
v_usr = raw_ts
v_usr
 | 0 | Y | NaN=暖机不足/无数据 | QPB-upper_shadow_ratio | 值级审计 | 1 |
| uf_quan_vol_price_trend | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | ma20 = ctx.col("close").rolling_mean(window_size=20, min_samples=10).over("symbol")
ma50 = ctx.col("close").rolling_mean(window_size=50, min_samples=25).over("symbol")
trend = (ma20 - ma50) / (ctx.col("close") + 1e-8)
vol_ma20 = ctx.col("volume").rolling_mean(window_size=20, min_samples=10).over("symbol").shift(1).over("symbol")
vol_ratio = ctx.col("volume") / (vol_ma20 + 1e-8)
vol_clip = pl.max_horizontal(vol_ratio, pl.lit(0.3))
vol_clip = pl.min_horizontal(vol_clip, pl.lit(3.0))
score = trend * 0.6 + (vol_clip - 1.0) * 0.4
v_vpt = score
v_vpt
 | 1 | Y | NaN=暖机不足/无数据 | QPB-vol_price_trend | 值级审计 | 1 |
| uf_quan_vol_ratio_5d | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | vol_ma5 = ctx.col("volume").rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
ratio = ctx.col("volume") / (vol_ma5 + 1e-8)
ratio_clip = pl.max_horizontal(ratio, pl.lit(0.1))
ratio_clip = pl.min_horizontal(ratio_clip, pl.lit(5.0))
sm = ratio_clip.rolling_mean(window_size=5, min_samples=3).over("symbol")
v_vr = sm
v_vr
 | 1 | Y | NaN=暖机不足/无数据 | QPB-vol_ratio_5d | 值级审计 | 1 |
| uf_quan_williams_lower | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | lower = ctx.col("close") - ctx.col("low")
lower_ma5 = lower.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = lower / (lower_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_wlo = raw_ts
v_wlo
 | 1 | Y | NaN=暖机不足/无数据 | QPB-williams_lower | 值级审计 | 1 |
| uf_quan_williams_upper | Float64 | 无量纲 | 复权价（同列 close） | L4 | 从 factorlib 等价移植 [repair2: per-symbol grouping] | upper = ctx.col("high") - ctx.col("close")
upper_ma5 = upper.rolling_mean(window_size=5, min_samples=3).over("symbol").shift(1).over("symbol")
raw = upper / (upper_ma5 + 1e-8)
raw_ts = raw.rolling_mean(window_size=20, min_samples=10).over("symbol")
v_wup = raw_ts
v_wup
 | 1 | Y | NaN=暖机不足/无数据 | QPB-williams_upper | 值级审计 | 1 |
| uf_rank_corr_ov10 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(open, volume, 10)) | rank(ts_corr(open, volume, 10)) | 0 | Y | NaN=暖机不足/无数据 | 中间_开量相关排名10 | 未审计 | 1 |
| uf_rank_olhc | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open) + rank(low) - rank(high) - rank(close) | rank(open) + rank(low) - rank(high) - rank(close) | 0 | Y | NaN=暖机不足/无数据 | 中间_开低减高低排名 | 未审计 | 1 |
| uf_rank_pos12 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12))) | rank((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12))) | 0 | Y | NaN=暖机不足/无数据 | 中间_收盘位置排名12 | 未审计 | 1 |
| uf_sequ_seq_v2_htf | Float64 | 无量纲 | - | L4 | 高紧致旗形 4 条件 | h = ctx.col("high")
l = ctx.col("low")
v = ctx.col("volume")
hm40 = h.rolling_max(40, min_samples=40).over("symbol")
lm40 = l.rolling_min(40, min_samples=40).over("symbol")
hm10 = h.rolling_max(10, min_samples=10).over("symbol")
lm10 = l.rolling_min(10, min_samples=10).over("symbol")
vm20 = v.rolling_mean(20, min_samples=20).over("symbol")
pl.when((hm40 / (lm40 + 1e-9) > 1.6) & (hm10 / (lm10 + 1e-9) < 1.15) & (lm10 >= hm40 * 0.80) & (v < vm20 * 0.60)).then(1.0).otherwise(0.0) | 40 | Y | NaN=暖机不足/无数据 | seq_v2_htf 高紧致旗形 | 值级审计 | 1 |
| uf_sequ_seq_v2_limitup_shakeout | Float64 | 无量纲 | 复权价（同列 close） | L4 | 前日涨停+今日洗盘 4 条件 | o = ctx.col("open")
c = ctx.col("close")
l = ctx.col("low")
v = ctx.col("volume")
c1 = c.shift(1).over("symbol")
c2 = c.shift(2).over("symbol")
v1 = v.shift(1).over("symbol")
pl.when((c1 >= c2 * 1.095) & (c < o) & (v > v1 * 2.0) & (l >= c1)).then(1.0).otherwise(0.0) | 2 | Y | NaN=暖机不足/无数据 | seq_v2_limitup_shakeout 涨停洗盘 | 值级审计 | 1 |
| uf_sequ_seq_v2_turtle | Float64 | 无量纲 | 复权价（同列 close） | L4 | 收盘破 20 日高点 | h = ctx.col("high")
c = ctx.col("close")
hh = h.rolling_max(20, min_samples=20).over("symbol").shift(1).over("symbol")
pl.when(c > hh).then(1.0).otherwise(0.0) | 20 | Y | NaN=暖机不足/无数据 | seq_v2_turtle 唐奇安突破 | 值级审计 | 1 |
| uf_sequ_seq_v2_uptrend_limitdown | Float64 | 无量纲 | 复权价（同列 close） | L4 | 多头排列中跌停 | c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
ma60 = c.rolling_mean(60, min_samples=60).over("symbol")
prev = c.shift(1).over("symbol")
pl.when((ma20 > ma60) & (c <= prev * 0.905)).then(1.0).otherwise(0.0) | 60 | Y | NaN=暖机不足/无数据 | seq_v2_uptrend_limitdown 上行跌停 | 值级审计 | 1 |
| uf_talib_ad | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ad) | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
rng = h - l
mfv = pl.when(rng != 0).then(((c - l) - (h - c)) / rng * v).otherwise(0.0)
adv = mfv.cum_sum().over("symbol")
adv | 0 | Y | NaN=暖机不足/无数据 | TA-Lib AD | 值级审计 | 1 |
| uf_talib_adosc | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adosc) | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
rng = h - l
mfv = pl.when(rng != 0).then(((c - l) - (h - c)) / rng * v).otherwise(0.0)
adv = mfv.cum_sum().over("symbol")
pl.when(adv.is_not_null()).then(adv.ewm_mean(alpha=2.0/(3+1), adjust=False).over("symbol") - adv.ewm_mean(alpha=2.0/(10+1), adjust=False).over("symbol")).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib ADOSC | 值级审计 | 1 |
| uf_talib_adx | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adx) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
dx = pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None)
dx.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | TA-Lib ADX | 值级审计 | 1 |
| uf_talib_adxr | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_adxr) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
dx = pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None)
adx = dx.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
(adx + adx.shift(14).over("symbol")) / 2 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib ADXR | 值级审计 | 1 |
| uf_talib_atr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/30, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(30) | 值级审计 | 1 |
| uf_talib_atr_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/5, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(5) | 值级审计 | 1 |
| uf_talib_atr_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/60, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(60) | 值级审计 | 1 |
| uf_talib_atr_7 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
tr.ewm_mean(alpha=1.0/7, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ATR(7) | 值级审计 | 1 |
| uf_talib_avgprice | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_avgprice) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
v = ctx.col("volume")
(o + h + l + c) / 4 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib 均价 | 值级审计 | 1 |
| uf_talib_bbands_lower_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(10, min_samples=10).over("symbol")
sd = c.rolling_std(10, min_samples=10, ddof=0).over("symbol")
ma - 2.0 * sd | 10 | Y | NaN=暖机不足/无数据 | BBANDS(10) lower | 值级审计 | 1 |
| uf_talib_bbands_lower_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(30, min_samples=30).over("symbol")
sd = c.rolling_std(30, min_samples=30, ddof=0).over("symbol")
ma - 2.0 * sd | 30 | Y | NaN=暖机不足/无数据 | BBANDS(30) lower | 值级审计 | 1 |
| uf_talib_bbands_lower_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(60, min_samples=60).over("symbol")
sd = c.rolling_std(60, min_samples=60, ddof=0).over("symbol")
ma - 2.0 * sd | 60 | Y | NaN=暖机不足/无数据 | BBANDS(60) lower | 值级审计 | 1 |
| uf_talib_bbands_upper_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(10, min_samples=10).over("symbol")
sd = c.rolling_std(10, min_samples=10, ddof=0).over("symbol")
ma + 2.0 * sd | 10 | Y | NaN=暖机不足/无数据 | BBANDS(10) upper | 值级审计 | 1 |
| uf_talib_bbands_upper_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(30, min_samples=30).over("symbol")
sd = c.rolling_std(30, min_samples=30, ddof=0).over("symbol")
ma + 2.0 * sd | 30 | Y | NaN=暖机不足/无数据 | BBANDS(30) upper | 值级审计 | 1 |
| uf_talib_bbands_upper_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
ma = c.rolling_mean(60, min_samples=60).over("symbol")
sd = c.rolling_std(60, min_samples=60, ddof=0).over("symbol")
ma + 2.0 * sd | 60 | Y | NaN=暖机不足/无数据 | BBANDS(60) upper | 值级审计 | 1 |
| uf_talib_beta | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_beta) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
cv = pl.rolling_cov(h, c, window_size=20, ddof=0).over("symbol")
vr = c.rolling_var(20, min_samples=20, ddof=0).over("symbol")
pl.when(vr > 0).then(cv / vr).otherwise(None) | 20 | Y | NaN=暖机不足/无数据 | TA-Lib BETA | 值级审计 | 1 |
| uf_talib_bop | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_bop) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
v = ctx.col("volume")
pl.when((h - l) != 0).then((c - o) / (h - l)).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib BOP | 值级审计 | 1 |
| uf_talib_cmo | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_cmo) | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0).rolling_sum(14, min_samples=14).over("symbol")
dn = pl.when(d < 0).then(-d).otherwise(0.0).rolling_sum(14, min_samples=14).over("symbol")
pl.when((up + dn) > 0).then(100 * (up - dn) / (up + dn)).otherwise(None) | 14 | Y | NaN=暖机不足/无数据 | TA-Lib CMO | 值级审计 | 1 |
| uf_talib_cmo_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(10) | 值级审计 | 1 |
| uf_talib_cmo_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(20) | 值级审计 | 1 |
| uf_talib_cmo_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(30) | 值级审计 | 1 |
| uf_talib_cmo_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/5, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/5, adjust=False).over("symbol")
100.0 * (au - ad) / (au + ad) | 1 | Y | NaN=暖机不足/无数据 | CMO(5) | 值级审计 | 1 |
| uf_talib_correl | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_correl) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pl.rolling_corr(h, c, window_size=20).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | TA-Lib CORREL | 值级审计 | 1 |
| uf_talib_covar | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_covar) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pl.rolling_cov(h, c, window_size=20, ddof=0).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | TA-Lib COVAR | 值级审计 | 1 |
| uf_talib_dema | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dema) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
2 * e1 - e2 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib DEMA双指数 | 值级审计 | 1 |
| uf_talib_dx | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_dx) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
pl.when((pdi + mdi) > 0).then(100 * (pdi - mdi).abs() / (pdi + mdi)).otherwise(None) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib DX | 值级审计 | 1 |
| uf_talib_ema_144 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.ewm_mean(alpha=2.0/145, adjust=False).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | EMA(144) | 值级审计 | 1 |
| uf_talib_ema_34 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.ewm_mean(alpha=2.0/35, adjust=False).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | EMA(34) | 值级审计 | 1 |
| uf_talib_linearreg | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 + s * 13 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 线性回归 | 值级审计 | 1 |
| uf_talib_linearreg_angle | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_angle) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
s.arctan() * 180 / 3.141592653589793 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 回归角度 | 值级审计 | 3 |
| uf_talib_linearreg_intercept | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_linearreg_intercept) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 回归截距 | 值级审计 | 1 |
| uf_talib_linearreg_slope | Float64 | 无量纲 | 复权价（同列 close） | L4 | 补齐缺口 (talib_py_defs) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
s | 14 | Y | NaN=暖机不足/无数据 | TA linearreg_slope | 值级审计 | 1 |
| uf_talib_linearreg_slope_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
(4.5*s0 + 3.5*s1 + 2.5*s2 + 1.5*s3 + 0.5*s4 + -0.5*s5 + -1.5*s6 + -2.5*s7 + -3.5*s8 + -4.5*s9) / 82.5 | 9 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(10) | 值级审计 | 1 |
| uf_talib_linearreg_slope_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
s10 = c.shift(10).over("symbol")
s11 = c.shift(11).over("symbol")
s12 = c.shift(12).over("symbol")
s13 = c.shift(13).over("symbol")
s14 = c.shift(14).over("symbol")
s15 = c.shift(15).over("symbol")
s16 = c.shift(16).over("symbol")
s17 = c.shift(17).over("symbol")
s18 = c.shift(18).over("symbol")
s19 = c.shift(19).over("symbol")
(9.5*s0 + 8.5*s1 + 7.5*s2 + 6.5*s3 + 5.5*s4 + 4.5*s5 + 3.5*s6 + 2.5*s7 + 1.5*s8 + 0.5*s9 + -0.5*s10 + -1.5*s11 + -2.5*s12 + -3.5*s13 + -4.5*s14 + -5.5*s15 + -6.5*s16 + -7.5*s17 + -8.5*s18 + -9.5*s19) / 665.0 | 19 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(20) | 值级审计 | 1 |
| uf_talib_linearreg_slope_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
sn = p - p.shift(30).over("symbol")
sum_prev = (29.0 * p - (q.shift(1).over("symbol") - q.shift(30).over("symbol")))
num = sum_prev - 14.5 * sn
num / 2247.5 | 30 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(30) | 值级审计 | 2 |
| uf_talib_linearreg_slope_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
sn = p - p.shift(60).over("symbol")
sum_prev = (59.0 * p - (q.shift(1).over("symbol") - q.shift(60).over("symbol")))
num = sum_prev - 29.5 * sn
num / 17995.0 | 60 | Y | NaN=暖机不足/无数据 | LINEARREG_SLOPE(60) | 值级审计 | 2 |
| uf_talib_max | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_max) | c = ctx.col("close")
c.rolling_max(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 最高 | 值级审计 | 1 |
| uf_talib_max_10 | Float64 | 无量纲 | - | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
h.rolling_max(10, min_samples=10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | MAX(10) | 值级审计 | 1 |
| uf_talib_max_30 | Float64 | 无量纲 | - | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
h.rolling_max(30, min_samples=30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | MAX(30) | 值级审计 | 1 |
| uf_talib_mfi_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(21, min_samples=21).over("symbol")
b = neg.rolling_sum(21, min_samples=21).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 21 | Y | NaN=暖机不足/无数据 | MFI(21) | 值级审计 | 1 |
| uf_talib_mfi_40 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(40, min_samples=40).over("symbol")
b = neg.rolling_sum(40, min_samples=40).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 40 | Y | NaN=暖机不足/无数据 | MFI(40) | 值级审计 | 1 |
| uf_talib_mfi_7 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
p = tp.shift(1).over("symbol")
pos = pl.when(tp > p).then(tp * v).otherwise(0.0)
neg = pl.when(tp < p).then(tp * v).otherwise(0.0)
a = pos.rolling_sum(7, min_samples=7).over("symbol")
b = neg.rolling_sum(7, min_samples=7).over("symbol")
100.0 - 100.0 / (1.0 + a / b) | 7 | Y | NaN=暖机不足/无数据 | MFI(7) | 值级审计 | 1 |
| uf_talib_midpoint | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_midpoint) | c = ctx.col("close")
hi = c.rolling_max(20, min_samples=20).over("symbol")
lo = c.rolling_min(20, min_samples=20).over("symbol")
(hi + lo) / 2 | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 中点 | 值级审计 | 1 |
| uf_talib_min | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_min) | c = ctx.col("close")
c.rolling_min(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA-Lib 最低 | 值级审计 | 1 |
| uf_talib_min_10 | Float64 | 无量纲 | - | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | l = ctx.col("low")
l.rolling_min(10, min_samples=10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | MIN(10) | 值级审计 | 1 |
| uf_talib_min_30 | Float64 | 无量纲 | - | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | l = ctx.col("low")
l.rolling_min(30, min_samples=30).over("symbol") | 30 | Y | NaN=暖机不足/无数据 | MIN(30) | 值级审计 | 1 |
| uf_talib_minus_di | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_di) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi | 1 | Y | NaN=暖机不足/无数据 | TA-Lib -DI | 值级审计 | 1 |
| uf_talib_minus_dm | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_minus_dm) [repair2: per-symbol grouping] | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib -DM | 值级审计 | 1 |
| uf_talib_mom | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_mom) [repair2: per-symbol grouping] | c = ctx.col("close")
c - c.shift(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | TA-Lib MOM动量 | 值级审计 | 1 |
| uf_talib_mom_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c - c.shift(60).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | MOM(60) | 值级审计 | 1 |
| uf_talib_natr_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/10, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(10) | 值级审计 | 1 |
| uf_talib_natr_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/20, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(20) | 值级审计 | 1 |
| uf_talib_natr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/30, adjust=False).over("symbol")
100.0 * atr / c | 1 | Y | NaN=暖机不足/无数据 | NATR(30) | 值级审计 | 1 |
| uf_talib_plus_di | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_di) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14, adjust=False).over("symbol")
pdi = 100 * pdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
mdi = 100 * mdm.ewm_mean(alpha=1.0/14, adjust=False).over("symbol") / pl.when(atr > 0).then(atr).otherwise(None)
pdi | 1 | Y | NaN=暖机不足/无数据 | TA-Lib +DI | 值级审计 | 1 |
| uf_talib_plus_dm | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_plus_dm) [repair2: per-symbol grouping] | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib +DM | 值级审计 | 1 |
| uf_talib_ppo | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ppo) | c = ctx.col("close")
e12 = c.ewm_mean(alpha=2.0/(12+1), adjust=False).over("symbol")
e26 = c.ewm_mean(alpha=2.0/(26+1), adjust=False).over("symbol")
m = e12 - e26
pl.when(e26 != 0).then(100 * m / e26).otherwise(None) | 0 | Y | NaN=暖机不足/无数据 | TA-Lib PPO | 值级审计 | 1 |
| uf_talib_roc_120 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
p = c.shift(120).over("symbol")
100.0 * (c - p) / p | 120 | Y | NaN=暖机不足/无数据 | ROC(120) | 值级审计 | 1 |
| uf_talib_rsi_21 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/21, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/21, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | RSI(21) | 值级审计 | 1 |
| uf_talib_rsi_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/60, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/60, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | RSI(60) | 值级审计 | 1 |
| uf_talib_stddev_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(10, min_samples=10, ddof=0).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | STDDEV(10) | 值级审计 | 1 |
| uf_talib_stddev_120 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(120, min_samples=120, ddof=0).over("symbol") | 120 | Y | NaN=暖机不足/无数据 | STDDEV(120) | 值级审计 | 1 |
| uf_talib_stddev_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
c.rolling_std(5, min_samples=5, ddof=0).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | STDDEV(5) | 值级审计 | 1 |
| uf_talib_stoch_d | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_d) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
fk = pl.when((hh - ll) > 0).then(100 * (c - ll) / (hh - ll)).otherwise(None)
sk = fk.rolling_mean(3, min_samples=3).over("symbol")
sk.rolling_mean(3, min_samples=3).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | TA-Lib STOCH慢D | 值级审计 | 1 |
| uf_talib_stoch_k | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_stoch_k) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
fk = pl.when((hh - ll) > 0).then(100 * (c - ll) / (hh - ll)).otherwise(None)
fk.rolling_mean(3, min_samples=3).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | TA-Lib STOCH慢K | 值级审计 | 1 |
| uf_talib_t3 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_t3) | c = ctx.col("close")
a = 0.7
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e4 = e3.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e5 = e4.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e6 = e5.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
(0 - a*a*a) * e6 + (3*a*a + 3*a*a*a) * e5 + (0 - 6*a*a - 3*a - 3*a*a*a) * e4 + (1 + 3*a + 3*a*a + a*a*a) * e3 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib T3 | 值级审计 | 1 |
| uf_talib_tema | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tema) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(20+1), adjust=False).over("symbol")
3 * e1 - 3 * e2 + e3 | 0 | Y | NaN=暖机不足/无数据 | TA-Lib TEMA三指数 | 值级审计 | 1 |
| uf_talib_trima | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trima) | c = ctx.col("close")
s1 = c.rolling_mean(10, min_samples=10).over("symbol")
s1.rolling_mean(11, min_samples=11).over("symbol") | 11 | Y | NaN=暖机不足/无数据 | TA-Lib TRIMA三角均线 | 值级审计 | 1 |
| uf_talib_trix | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_trix) | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/(14+1), adjust=False).over("symbol")
pl.when(e3.shift(1).over("symbol") != 0).then(100 * (e3 / e3.shift(1).over("symbol") - 1)).otherwise(None) | 1 | Y | NaN=暖机不足/无数据 | TA-Lib TRIX | 值级审计 | 1 |
| uf_talib_trix_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/21, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(20) | 值级审计 | 1 |
| uf_talib_trix_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/31, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(30) | 值级审计 | 1 |
| uf_talib_trix_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=2.0/6, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | TRIX(5) | 值级审计 | 1 |
| uf_talib_tsf | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_tsf) | c = ctx.col("close")
s = ((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185
(c.rolling_sum(14, min_samples=14).over("symbol") - (((14) * (13 * c.shift(0).over("symbol") + 12 * c.shift(1).over("symbol") + 11 * c.shift(2).over("symbol") + 10 * c.shift(3).over("symbol") + 9 * c.shift(4).over("symbol") + 8 * c.shift(5).over("symbol") + 7 * c.shift(6).over("symbol") + 6 * c.shift(7).over("symbol") + 5 * c.shift(8).over("symbol") + 4 * c.shift(9).over("symbol") + 3 * c.shift(10).over("symbol") + 2 * c.shift(11).over("symbol") + 1 * c.shift(12).over("symbol") + 0 * c.shift(13).over("symbol")) - (91) * (c.rolling_sum(14, min_samples=14).over("symbol"))) / 3185) * 91) / 14 + s * 14 | 14 | Y | NaN=暖机不足/无数据 | TA-Lib TSF | 值级审计 | 1 |
| uf_talib_ultosc | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_ultosc) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
pc = c.shift(1).over("symbol")
bp = c - pl.min_horizontal(l, pc)
tr = pl.max_horizontal(h, pc) - pl.min_horizontal(l, pc)
b7 = bp.rolling_sum(7, min_samples=7).over("symbol")
t7 = tr.rolling_sum(7, min_samples=7).over("symbol")
b14 = bp.rolling_sum(14, min_samples=14).over("symbol")
t14 = tr.rolling_sum(14, min_samples=14).over("symbol")
b28 = bp.rolling_sum(28, min_samples=28).over("symbol")
t28 = tr.rolling_sum(28, min_samples=28).over("symbol")
a7 = pl.when(t7 > 0).then(b7 / t7).otherwise(None)
a14 = pl.when(t14 > 0).then(b14 / t14).otherwise(None)
a28 = pl.when(t28 > 0).then(b28 / t28).otherwise(None)
100 * (4 * a7 + 2 * a14 + a28) / 7 | 28 | Y | NaN=暖机不足/无数据 | TA-Lib ULTOSC | 值级审计 | 1 |
| uf_talib_var | Float64 | 无量纲 | 复权价（同列 close） | L4 | 补齐缺口 (talib_py_defs) | c = ctx.col("close")
c.rolling_var(20, min_samples=20, ddof=0).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | TA var | 值级审计 | 1 |
| uf_talib_willr | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 TA-Lib 规范用 Polars 表达式重写 (uf_talib_willr) | c = ctx.col("close")
h = ctx.col("high")
l = ctx.col("low")
hh = h.rolling_max(14, min_samples=14).over("symbol")
ll = l.rolling_min(14, min_samples=14).over("symbol")
pl.when((hh - ll) > 0).then(-100 * (hh - c) / (hh - ll)).otherwise(None) | 14 | Y | NaN=暖机不足/无数据 | TA-Lib 威廉%R | 值级审计 | 1 |
| uf_talib_willr_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(30, min_samples=30).over("symbol")
ll = l.rolling_min(30, min_samples=30).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 30 | Y | NaN=暖机不足/无数据 | WILLR(30) | 值级审计 | 1 |
| uf_talib_willr_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(5, min_samples=5).over("symbol")
ll = l.rolling_min(5, min_samples=5).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 5 | Y | NaN=暖机不足/无数据 | WILLR(5) | 值级审计 | 1 |
| uf_talib_willr_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(60, min_samples=60).over("symbol")
ll = l.rolling_min(60, min_samples=60).over("symbol")
-100.0 * (hh - c) / (hh - ll) | 60 | Y | NaN=暖机不足/无数据 | WILLR(60) | 值级审计 | 1 |
| uf_talib_wma_30 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
num = 30.0 * p - (q.shift(1).over("symbol") - q.shift(31).over("symbol"))
num / 465.0 | 31 | Y | NaN=暖机不足/无数据 | WMA(30) | 值级审计 | 2 |
| uf_talib_wma_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 同一 TA-Lib 函数的多窗口版本；已与该参数下的 talib 输出逐值比对 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
(5*s0 + 4*s1 + 3*s2 + 2*s3 + 1*s4) / 15.0 | 4 | Y | NaN=暖机不足/无数据 | WMA(5) | 值级审计 | 1 |
| uf_talib_wma_60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 前缀和恒等式实现的大窗口版本；已与 talib 同参数逐值比对 | c = ctx.col("close")
p = c.cum_sum().over("symbol")
q = p.cum_sum().over("symbol")
num = 60.0 * p - (q.shift(1).over("symbol") - q.shift(61).over("symbol"))
num / 1830.0 | 61 | Y | NaN=暖机不足/无数据 | WMA(60) | 值级审计 | 2 |
| uf_zb_asi_asi | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
o = ctx.col("open")
c1 = c.shift(1).over("symbol")
o1 = o.shift(1).over("symbol")
hh = (h - c1).abs()
ll = (l - c1).abs()
aa = pl.max_horizontal(hh, ll)
bb = h - l
cc = hh + ll
rr = bb + 0.5 * cc
c2 = c.shift(2).over("symbol")
si = 50.0 * ((c1 - o1) + 0.5 * (c - o) + 0.25 * (c1 - c2)) / rr.clip(lower_bound=1e-9) * (h - l) / c.clip(lower_bound=1e-9)
si.cum_sum().over("symbol") | 2 | Y | NaN=暖机不足/无数据 | ZB ASI | 值级审计 | 2 |
| uf_zb_asi_asit | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
o = ctx.col("open")
c1 = c.shift(1).over("symbol")
o1 = o.shift(1).over("symbol")
hh = (h - c1).abs()
ll = (l - c1).abs()
aa = pl.max_horizontal(hh, ll)
bb = h - l
cc = hh + ll
rr = bb + 0.5 * cc
c2 = c.shift(2).over("symbol")
si = 50.0 * ((c1 - o1) + 0.5 * (c - o) + 0.25 * (c1 - c2)) / rr.clip(lower_bound=1e-9) * (h - l) / c.clip(lower_bound=1e-9)
a = si.cum_sum().over("symbol")
a.rolling_mean(6, min_samples=6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB ASI MA6 | 值级审计 | 2 |
| uf_zb_atr10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
(tr.ewm_mean(alpha=1.0/10, adjust=False)).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB ATR10 | 值级审计 | 2 |
| uf_zb_atr20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
(tr.ewm_mean(alpha=1.0/20, adjust=False)).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB ATR20 | 值级审计 | 2 |
| uf_zb_bias6_b1 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(3, min_samples=3).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA3 | 值级审计 | 2 |
| uf_zb_bias6_b2 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(6, min_samples=6).over("symbol") | 6 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA6 | 值级审计 | 2 |
| uf_zb_bias6_b3 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(6, min_samples=6).over("symbol")
b = 100.0 * (c - m) / m.clip(lower_bound=1e-9)
b.rolling_mean(12, min_samples=12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB BIAS6 MA12 | 值级审计 | 2 |
| uf_zb_brar_ar_ar | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
o = ctx.col("open")
a = (h - o).rolling_mean(26, min_samples=26).over("symbol")
b = (o - l).rolling_mean(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB BRAR AR | 值级审计 | 2 |
| uf_zb_brar_ar_br | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
p = c.shift(1).over("symbol")
a = pl.max_horizontal(0.0, h - p).rolling_mean(26, min_samples=26).over("symbol")
b = pl.max_horizontal(0.0, p - l).rolling_mean(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB BRAR BR | 值级审计 | 2 |
| uf_zb_cci14 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
ma = tp.rolling_mean(14, min_samples=14).over("symbol")
dev = (tp - ma).abs()
md = dev.rolling_mean(14, min_samples=14).over("symbol")
(tp - ma) / (0.015 * md) | 14 | Y | NaN=暖机不足/无数据 | ZB CCI14 | 值级审计 | 3 |
| uf_zb_cci20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
ma = tp.rolling_mean(20, min_samples=20).over("symbol")
dev = (tp - ma).abs()
md = dev.rolling_mean(20, min_samples=20).over("symbol")
(tp - ma) / (0.015 * md) | 20 | Y | NaN=暖机不足/无数据 | ZB CCI20 | 值级审计 | 3 |
| uf_zb_cr20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
tp = (h + l + c) / 3.0
pm = tp.shift(1).over("symbol")
a = pl.max_horizontal(0.0, h - pm).rolling_mean(20, min_samples=20).over("symbol")
b = pl.max_horizontal(0.0, pm - l).rolling_mean(20, min_samples=20).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 20 | Y | NaN=暖机不足/无数据 | ZB CR20 | 值级审计 | 2 |
| uf_zb_dfma_dif | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
a = c.rolling_mean(10, min_samples=10).over("symbol")
b = c.rolling_mean(50, min_samples=50).over("symbol")
a - b | 50 | Y | NaN=暖机不足/无数据 | ZB DFMA DIF | 值级审计 | 2 |
| uf_zb_dfma_difma | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
a = c.rolling_mean(10, min_samples=10).over("symbol")
b = c.rolling_mean(50, min_samples=50).over("symbol")
d = a - b
d.rolling_mean(10, min_samples=10).over("symbol") | 50 | Y | NaN=暖机不足/无数据 | ZB DFMA DIFMA | 值级审计 | 2 |
| uf_zb_dmi_pdi_adx | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
pdi = 100.0 * pdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
mdi = 100.0 * mdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi)
dx.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB DMI ADX | 静态审计 | 2 |
| uf_zb_dmi_pdi_adxr | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
up = h - h.shift(1).over("symbol")
dn = l.shift(1).over("symbol") - l
pdm = pl.when((up > dn) & (up > 0)).then(up).otherwise(0.0)
mdm = pl.when((dn > up) & (dn > 0)).then(dn).otherwise(0.0)
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr = tr.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
pdi = 100.0 * pdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
mdi = 100.0 * mdm.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol") / atr
dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi)
adx = dx.ewm_mean(alpha=1.0/14.0, adjust=False).over("symbol")
0.5 * (adx + adx.shift(14).over("symbol")) | 14 | Y | NaN=暖机不足/无数据 | ZB DMI ADXR | 静态审计 | 2 |
| uf_zb_dpo20_dpo | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(20, min_samples=20).over("symbol")
c - m.shift(11).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB DPO20 | 值级审计 | 2 |
| uf_zb_dpo20_madpo | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c.rolling_mean(20, min_samples=20).over("symbol")
d = c - m.shift(11).over("symbol")
d.rolling_mean(6, min_samples=6).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB DPO20 MA6 | 值级审计 | 2 |
| uf_zb_ema100 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.019801980198019802, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA100 | 值级审计 | 2 |
| uf_zb_ema200 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.009950248756218905, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA200 | 值级审计 | 2 |
| uf_zb_ema50 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.0392156862745098, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB EMA50 | 值级审计 | 2 |
| uf_zb_emv14_emv | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = ctx.col("amount")
mp = (h + l) / 2.0
d = mp - mp.shift(1).over("symbol")
d * (h - l) / a.clip(lower_bound=1.0) | 1 | Y | NaN=暖机不足/无数据 | ZB EMV14 | 值级审计 | 2 |
| uf_zb_emv14_maemv | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = ctx.col("amount")
mp = (h + l) / 2.0
d = mp - mp.shift(1).over("symbol")
e = d * (h - l) / a.clip(lower_bound=1.0)
e.rolling_mean(14, min_samples=14).over("symbol") | 14 | Y | NaN=暖机不足/无数据 | ZB EMV14 MA | 值级审计 | 2 |
| uf_zb_hhv20 | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
(h.rolling_max(20, min_samples=20)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB HHV20 | 值级审计 | 2 |
| uf_zb_hhv60 | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
(h.rolling_max(60, min_samples=60)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB HHV60 | 值级审计 | 2 |
| uf_zb_kdj_k_d | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
d | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ D | 值级审计 | 3 |
| uf_zb_kdj_k_j | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
3.0 * k - 2.0 * d | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ J | 值级审计 | 3 |
| uf_zb_kdj_k_k | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(9, min_samples=9).over("symbol")
ll = l.rolling_min(9, min_samples=9).over("symbol")
rsv = 100.0 * (c - ll) / (hh - ll).clip(lower_bound=1e-9)
k = rsv.rolling_mean(3, min_samples=3).over("symbol")
d = k.rolling_mean(3, min_samples=3).over("symbol")
k | 9 | Y | NaN=暖机不足/无数据 | ZB KDJ K | 值级审计 | 3 |
| uf_zb_ktn_up_down | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr10 = tr.ewm_mean(alpha=0.1, adjust=False).over("symbol")
ma20 - 2.0 * atr10 | 20 | Y | NaN=暖机不足/无数据 | ZB KTN DOWN | 值级审计 | 2 |
| uf_zb_ktn_up_up | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
ma20 = c.rolling_mean(20, min_samples=20).over("symbol")
pc = c.shift(1).over("symbol")
tr = pl.max_horizontal(h - l, (h - pc).abs(), (l - pc).abs())
atr10 = tr.ewm_mean(alpha=0.1, adjust=False).over("symbol")
ma20 + 2.0 * atr10 | 20 | Y | NaN=暖机不足/无数据 | ZB KTN UP | 值级审计 | 2 |
| uf_zb_llv20 | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | l = ctx.col("low")
(l.rolling_min(20, min_samples=20)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB LLV20 | 值级审计 | 2 |
| uf_zb_llv60 | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | l = ctx.col("low")
(l.rolling_min(60, min_samples=60)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB LLV60 | 值级审计 | 2 |
| uf_zb_ma120 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_mean(120, min_samples=120)).over("symbol") | 120 | Y | NaN=暖机不足/无数据 | ZB MA120 | 值级审计 | 2 |
| uf_zb_ma250 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_mean(250, min_samples=250)).over("symbol") | 250 | Y | NaN=暖机不足/无数据 | ZB MA250 | 值级审计 | 2 |
| uf_zb_mass_mamass | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
hl = h - l
e = hl.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ee = e.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ratio = e / ee.clip(lower_bound=1e-9)
mass = ratio.rolling_mean(25, min_samples=25).over("symbol")
mass.rolling_mean(9, min_samples=9).over("symbol") | 25 | Y | NaN=暖机不足/无数据 | ZB MASS MA9 | 值级审计 | 2 |
| uf_zb_mass_mass | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
hl = h - l
e = hl.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ee = e.ewm_mean(alpha=0.2, adjust=False).over("symbol")
ratio = e / ee.clip(lower_bound=1e-9)
ratio.rolling_mean(25, min_samples=25).over("symbol") | 25 | Y | NaN=暖机不足/无数据 | ZB MASS | 值级审计 | 2 |
| uf_zb_mfi14 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
v = ctx.col("volume")
tp = (h + l + c) / 3.0
d = tp - tp.shift(1).over("symbol")
pos = pl.when(d > 0).then(tp * v).otherwise(0.0)
neg = pl.when(d < 0).then(tp * v).otherwise(0.0)
p = pos.rolling_sum(14, min_samples=14).over("symbol")
ng = neg.rolling_sum(14, min_samples=14).over("symbol")
100.0 - 100.0 / (1.0 + p / ng) | 14 | Y | NaN=暖机不足/无数据 | ZB MFI14 | 值级审计 | 2 |
| uf_zb_mtm12_mtm | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c - c.shift(12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB MTM12 | 值级审计 | 2 |
| uf_zb_mtm12_mtmma | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
m = c - c.shift(12).over("symbol")
m.rolling_mean(12, min_samples=12).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB MTM12 MA12 | 值级审计 | 2 |
| uf_zb_obv | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
grp = c.shift(1).over("symbol")
s = pl.when(c > grp).then(v).otherwise(pl.when(c < grp).then(-v).otherwise(0.0))
s.cum_sum().over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB OBV | 值级审计 | 3 |
| uf_zb_psy12_psyma | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
p = u.rolling_mean(12, min_samples=12).over("symbol")
p.rolling_mean(6, min_samples=6).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB PSY12 MA6 | 值级审计 | 2 |
| uf_zb_psy24_psy | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
u.rolling_mean(24, min_samples=24).over("symbol") | 24 | Y | NaN=暖机不足/无数据 | ZB PSY24 | 值级审计 | 2 |
| uf_zb_psy24_psyma | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
o = c.shift(1).over("symbol")
u = pl.when(c > o).then(100.0).otherwise(0.0)
p = u.rolling_mean(24, min_samples=24).over("symbol")
p.rolling_mean(6, min_samples=6).over("symbol") | 24 | Y | NaN=暖机不足/无数据 | ZB PSY24 MA6 | 值级审计 | 2 |
| uf_zb_ref_c_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(1).over("symbol") | 1 | Y | NaN=暖机不足/无数据 | ZB REF(C,1) | 值级审计 | 2 |
| uf_zb_ref_c_10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(10).over("symbol") | 10 | Y | NaN=暖机不足/无数据 | ZB REF(C,10) | 值级审计 | 2 |
| uf_zb_ref_c_20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB REF(C,20) | 值级审计 | 2 |
| uf_zb_ref_c_5 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
c.shift(5).over("symbol") | 5 | Y | NaN=暖机不足/无数据 | ZB REF(C,5) | 值级审计 | 2 |
| uf_zb_roc12_maroc | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
p = c.shift(12).over("symbol")
r = 100.0 * (c - p) / p
r.rolling_mean(6, min_samples=6).over("symbol") | 12 | Y | NaN=暖机不足/无数据 | ZB ROC12 MA6 | 值级审计 | 2 |
| uf_zb_roc12_roc | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
p = c.shift(12).over("symbol")
100.0 * (c - p) / p | 12 | Y | NaN=暖机不足/无数据 | ZB ROC12 | 值级审计 | 2 |
| uf_zb_rsi12 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/12, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/12, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | ZB RSI12 | 值级审计 | 2 |
| uf_zb_rsi36 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
d = c - c.shift(1).over("symbol")
up = pl.when(d > 0).then(d).otherwise(0.0)
dn = pl.when(d < 0).then(-d).otherwise(0.0)
au = up.ewm_mean(alpha=1.0/36, adjust=False).over("symbol")
ad = dn.ewm_mean(alpha=1.0/36, adjust=False).over("symbol")
100.0 - 100.0 / (1.0 + au / ad) | 1 | Y | NaN=暖机不足/无数据 | ZB RSI36 | 值级审计 | 2 |
| uf_zb_sma20_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.05, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB SMA(20,1) | 值级审计 | 2 |
| uf_zb_sma60_1 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.ewm_mean(alpha=0.016666666666666666, adjust=False)).over("symbol") | 0 | Y | NaN=暖机不足/无数据 | ZB SMA(60,1) | 值级审计 | 2 |
| uf_zb_std20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_std(20, min_samples=20, ddof=0)).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB STD20 | 值级审计 | 4 |
| uf_zb_std60 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
(c.rolling_std(60, min_samples=60, ddof=0)).over("symbol") | 60 | Y | NaN=暖机不足/无数据 | ZB STD60 | 值级审计 | 4 |
| uf_zb_taq_up_mid | Float64 | 无量纲 | - | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
a = h.rolling_max(20, min_samples=20).over("symbol")
b = l.rolling_min(20, min_samples=20).over("symbol")
(a + b) / 2.0 | 20 | Y | NaN=暖机不足/无数据 | ZB TAQ MID | 值级审计 | 2 |
| uf_zb_trix_trix | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
100.0 * (e3 - p) / p | 1 | Y | NaN=暖机不足/无数据 | ZB TRIX | 值级审计 | 2 |
| uf_zb_trix_trma | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
e1 = c.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e2 = e1.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
e3 = e2.ewm_mean(alpha=0.15384615384615385, adjust=False).over("symbol")
p = e3.shift(1).over("symbol")
t = 100.0 * (e3 - p) / p
t.rolling_mean(20, min_samples=20).over("symbol") | 20 | Y | NaN=暖机不足/无数据 | ZB TRIX MA20 | 值级审计 | 2 |
| uf_zb_vr26 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
p = c.shift(1).over("symbol")
up = pl.when(c > p).then(v).otherwise(0.0)
dn = pl.when(c < p).then(v).otherwise(0.0)
fl = pl.when(c == p).then(v / 2.0).otherwise(0.0)
a = (up + fl).rolling_sum(26, min_samples=26).over("symbol")
b = (dn + fl).rolling_sum(26, min_samples=26).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 26 | Y | NaN=暖机不足/无数据 | ZB VR26 | 值级审计 | 2 |
| uf_zb_vr40 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
v = ctx.col("volume")
p = c.shift(1).over("symbol")
up = pl.when(c > p).then(v).otherwise(0.0)
dn = pl.when(c < p).then(v).otherwise(0.0)
fl = pl.when(c == p).then(v / 2.0).otherwise(0.0)
a = (up + fl).rolling_sum(40, min_samples=40).over("symbol")
b = (dn + fl).rolling_sum(40, min_samples=40).over("symbol")
100.0 * a / b.clip(lower_bound=1e-9) | 40 | Y | NaN=暖机不足/无数据 | ZB VR40 | 值级审计 | 2 |
| uf_zb_wma10 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
(10*s0 + 9*s1 + 8*s2 + 7*s3 + 6*s4 + 5*s5 + 4*s6 + 3*s7 + 2*s8 + 1*s9) / 55.0 | 9 | Y | NaN=暖机不足/无数据 | ZB WMA10 | 值级审计 | 2 |
| uf_zb_wma20 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
s0 = c.shift(0).over("symbol")
s1 = c.shift(1).over("symbol")
s2 = c.shift(2).over("symbol")
s3 = c.shift(3).over("symbol")
s4 = c.shift(4).over("symbol")
s5 = c.shift(5).over("symbol")
s6 = c.shift(6).over("symbol")
s7 = c.shift(7).over("symbol")
s8 = c.shift(8).over("symbol")
s9 = c.shift(9).over("symbol")
s10 = c.shift(10).over("symbol")
s11 = c.shift(11).over("symbol")
s12 = c.shift(12).over("symbol")
s13 = c.shift(13).over("symbol")
s14 = c.shift(14).over("symbol")
s15 = c.shift(15).over("symbol")
s16 = c.shift(16).over("symbol")
s17 = c.shift(17).over("symbol")
s18 = c.shift(18).over("symbol")
s19 = c.shift(19).over("symbol")
(20*s0 + 19*s1 + 18*s2 + 17*s3 + 16*s4 + 15*s5 + 14*s6 + 13*s7 + 12*s8 + 11*s9 + 10*s10 + 9*s11 + 8*s12 + 7*s13 + 6*s14 + 5*s15 + 4*s16 + 3*s17 + 2*s18 + 1*s19) / 210.0 | 19 | Y | NaN=暖机不足/无数据 | ZB WMA20 | 值级审计 | 2 |
| uf_zb_wr10_wr | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | h = ctx.col("high")
l = ctx.col("low")
c = ctx.col("close")
hh = h.rolling_max(10, min_samples=10).over("symbol")
ll = l.rolling_min(10, min_samples=10).over("symbol")
100.0 * (hh - c) / (hh - ll) | 10 | Y | NaN=暖机不足/无数据 | ZB WR10 | 值级审计 | 2 |
| uf_zb_xsii_x2 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
ma = c.rolling_mean(20, min_samples=20).over("symbol")
sd = c.rolling_std(20, min_samples=20, ddof=0).over("symbol")
ma + sd | 20 | Y | NaN=暖机不足/无数据 | ZB XSII +1σ | 值级审计 | 4 |
| uf_zb_xsii_x3 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 按 factorlib/zb/_core.py 逐行等价改写为 polars 表达式 | c = ctx.col("close")
ma = c.rolling_mean(20, min_samples=20).over("symbol")
sd = c.rolling_std(20, min_samples=20, ddof=0).over("symbol")
ma - sd | 20 | Y | NaN=暖机不足/无数据 | ZB XSII -1σ | 值级审计 | 4 |
| amihud_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 amihud_20d | factor_values[amihud_20d] | 0 | Y | NaN=暖机不足/无数据 | amihud_20d | 值级审计 | 1 |
| amount_mean_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 amount_mean_20d | factor_values[amount_mean_20d] | 0 | Y | NaN=暖机不足/无数据 | amount_mean_20d | 值级审计 | 1 |
| amount_ratio_5d | Float64 | 无量纲 | - | L4 | 基础技术因子 amount_ratio_5d | factor_values[amount_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | amount_ratio_5d | 值级审计 | 1 |
| amplitude_trend_20_60 | Float64 | 无量纲 | - | L4 | 基础技术因子 amplitude_trend_20_60 | factor_values[amplitude_trend_20_60] | 0 | Y | NaN=暖机不足/无数据 | amplitude_trend_20_60 | 值级审计 | 1 |
| atr_pct | Float64 | 无量纲 | - | L4 | 基础技术因子 atr_pct | factor_values[atr_pct] | 0 | Y | NaN=暖机不足/无数据 | atr_pct | 值级审计 | 1 |
| boll_position | Float64 | 无量纲 | - | L4 | 基础技术因子 boll_position | factor_values[boll_position] | 0 | Y | NaN=暖机不足/无数据 | boll_position | 值级审计 | 1 |
| boll_width | Float64 | 无量纲 | - | L4 | 基础技术因子 boll_width | factor_values[boll_width] | 0 | Y | NaN=暖机不足/无数据 | boll_width | 值级审计 | 1 |
| close_position | Float64 | 无量纲 | - | L4 | 基础技术因子 close_position | factor_values[close_position] | 0 | Y | NaN=暖机不足/无数据 | close_position | 值级审计 | 1 |
| distance_from_low_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 distance_from_low_60d | factor_values[distance_from_low_60d] | 0 | Y | NaN=暖机不足/无数据 | distance_from_low_60d | 值级审计 | 1 |
| distance_to_high_240d | Float64 | 无量纲 | - | L4 | 基础技术因子 distance_to_high_240d | factor_values[distance_to_high_240d] | 0 | Y | NaN=暖机不足/无数据 | distance_to_high_240d | 值级审计 | 1 |
| distance_to_high_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 distance_to_high_60d | factor_values[distance_to_high_60d] | 0 | Y | NaN=暖机不足/无数据 | distance_to_high_60d | 值级审计 | 1 |
| downside_vol_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 downside_vol_20d | factor_values[downside_vol_20d] | 0 | Y | NaN=暖机不足/无数据 | downside_vol_20d | 值级审计 | 1 |
| ema10_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ema10_bias | factor_values[ema10_bias] | 0 | Y | NaN=暖机不足/无数据 | ema10_bias | 值级审计 | 1 |
| ema20_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ema20_bias | factor_values[ema20_bias] | 0 | Y | NaN=暖机不足/无数据 | ema20_bias | 值级审计 | 1 |
| ema30_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ema30_bias | factor_values[ema30_bias] | 0 | Y | NaN=暖机不足/无数据 | ema30_bias | 值级审计 | 1 |
| ema5_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ema5_bias | factor_values[ema5_bias] | 0 | Y | NaN=暖机不足/无数据 | ema5_bias | 值级审计 | 1 |
| ema60_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ema60_bias | factor_values[ema60_bias] | 0 | Y | NaN=暖机不足/无数据 | ema60_bias | 值级审计 | 1 |
| gap_return | Float64 | 无量纲 | - | L4 | 基础技术因子 gap_return | factor_values[gap_return] | 0 | Y | NaN=暖机不足/无数据 | gap_return | 值级审计 | 1 |
| intraday_ret_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 intraday_ret_20d | factor_values[intraday_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | intraday_ret_20d | 值级审计 | 1 |
| intraday_return | Float64 | 无量纲 | - | L4 | 基础技术因子 intraday_return | factor_values[intraday_return] | 0 | Y | NaN=暖机不足/无数据 | intraday_return | 值级审计 | 1 |
| kdj_kd_diff | Float64 | 无量纲 | - | L4 | 基础技术因子 kdj_kd_diff | factor_values[kdj_kd_diff] | 0 | Y | NaN=暖机不足/无数据 | kdj_kd_diff | 值级审计 | 1 |
| limit_up_count_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 limit_up_count_20d | factor_values[limit_up_count_20d] | 0 | Y | NaN=暖机不足/无数据 | limit_up_count_20d | 值级审计 | 1 |
| limit_up_count_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 limit_up_count_60d | factor_values[limit_up_count_60d] | 0 | Y | NaN=暖机不足/无数据 | limit_up_count_60d | 值级审计 | 1 |
| log_amount | Float64 | log(元) | - | L4 | log 成交额 | factor_values[log_amount] | 0 | Y | NaN=暖机不足/无数据 | log_amount | 值级审计 | 1 |
| log_float_mv | Float64 | log(元) | - | L4 | log 流通市值 | factor_values[log_float_mv] | 0 | Y | NaN=暖机不足/无数据 | log_float_mv | 值级审计 | 1 |
| ma10_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ma10_bias | factor_values[ma10_bias] | 0 | Y | NaN=暖机不足/无数据 | ma10_bias | 值级审计 | 1 |
| ma20_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ma20_bias | factor_values[ma20_bias] | 0 | Y | NaN=暖机不足/无数据 | ma20_bias | 值级审计 | 1 |
| ma30_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ma30_bias | factor_values[ma30_bias] | 0 | Y | NaN=暖机不足/无数据 | ma30_bias | 值级审计 | 1 |
| ma5_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ma5_bias | factor_values[ma5_bias] | 0 | Y | NaN=暖机不足/无数据 | ma5_bias | 值级审计 | 1 |
| ma60_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 ma60_bias | factor_values[ma60_bias] | 0 | Y | NaN=暖机不足/无数据 | ma60_bias | 值级审计 | 1 |
| macd_dea_pct | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_dea_pct | factor_values[macd_dea_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_dea_pct | 值级审计 | 1 |
| macd_dif_pct | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_dif_pct | factor_values[macd_dif_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_dif_pct | 值级审计 | 1 |
| macd_hist_pct | Float64 | 无量纲 | - | L4 | 基础技术因子 macd_hist_pct | factor_values[macd_hist_pct] | 0 | Y | NaN=暖机不足/无数据 | macd_hist_pct | 值级审计 | 1 |
| max_ret_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 max_ret_20d | factor_values[max_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | max_ret_20d | 值级审计 | 1 |
| mom_accel_20_60 | Float64 | 无量纲 | - | L4 | 基础技术因子 mom_accel_20_60 | factor_values[mom_accel_20_60] | 0 | Y | NaN=暖机不足/无数据 | mom_accel_20_60 | 值级审计 | 1 |
| momentum_120d | Float64 | 无量纲 | - | L4 | 基础技术因子 momentum_120d | factor_values[momentum_120d] | 0 | Y | NaN=暖机不足/无数据 | momentum_120d | 值级审计 | 1 |
| obv_trend_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 obv_trend_20d | factor_values[obv_trend_20d] | 0 | Y | NaN=暖机不足/无数据 | obv_trend_20d | 值级审计 | 1 |
| overnight_ret_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 overnight_ret_20d | factor_values[overnight_ret_20d] | 0 | Y | NaN=暖机不足/无数据 | overnight_ret_20d | 值级审计 | 1 |
| position_240d | Float64 | 无量纲 | - | L4 | 基础技术因子 position_240d | factor_values[position_240d] | 0 | Y | NaN=暖机不足/无数据 | position_240d | 值级审计 | 1 |
| ret_skew_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 ret_skew_20d | factor_values[ret_skew_20d] | 0 | Y | NaN=暖机不足/无数据 | ret_skew_20d | 值级审计 | 1 |
| rsi_14_delta_5d | Float64 | 无量纲 | - | L4 | 基础技术因子 rsi_14_delta_5d | factor_values[rsi_14_delta_5d] | 0 | Y | NaN=暖机不足/无数据 | rsi_14_delta_5d | 值级审计 | 1 |
| turnover_mean_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 turnover_mean_20d | factor_values[turnover_mean_20d] | 0 | Y | NaN=暖机不足/无数据 | turnover_mean_20d | 值级审计 | 1 |
| turnover_ratio_5d | Float64 | 无量纲 | - | L4 | 基础技术因子 turnover_ratio_5d | factor_values[turnover_ratio_5d] | 0 | Y | NaN=暖机不足/无数据 | turnover_ratio_5d | 值级审计 | 1 |
| turnover_std_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 turnover_std_20d | factor_values[turnover_std_20d] | 0 | Y | NaN=暖机不足/无数据 | turnover_std_20d | 值级审计 | 1 |
| turnover_z_60d | Float64 | 无量纲 | - | L4 | 基础技术因子 turnover_z_60d | factor_values[turnover_z_60d] | 0 | Y | NaN=暖机不足/无数据 | turnover_z_60d | 值级审计 | 1 |
| vwap_bias | Float64 | 无量纲 | - | L4 | 基础技术因子 vwap_bias | factor_values[vwap_bias] | 0 | Y | NaN=暖机不足/无数据 | vwap_bias | 值级审计 | 1 |
| up_days_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 up_days_20d | factor_values[up_days_20d] | 0 | Y | NaN=暖机不足/无数据 | up_days_20d | 值级审计 | 1 |
| vol_price_corr_20d | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_price_corr_20d | factor_values[vol_price_corr_20d] | 0 | Y | NaN=暖机不足/无数据 | vol_price_corr_20d | 值级审计 | 1 |
| vol_ratio_10d | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_ratio_10d | factor_values[vol_ratio_10d] | 0 | Y | NaN=暖机不足/无数据 | vol_ratio_10d | 值级审计 | 1 |
| vol_regime_5_60 | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_regime_5_60 | factor_values[vol_regime_5_60] | 0 | Y | NaN=暖机不足/无数据 | vol_regime_5_60 | 值级审计 | 1 |
| vol_trend_5_10 | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_trend_5_10 | factor_values[vol_trend_5_10] | 0 | Y | NaN=暖机不足/无数据 | vol_trend_5_10 | 值级审计 | 1 |
| vol_trend_5_60 | Float64 | 无量纲 | - | L4 | 基础技术因子 vol_trend_5_60 | factor_values[vol_trend_5_60] | 0 | Y | NaN=暖机不足/无数据 | vol_trend_5_60 | 值级审计 | 1 |
| uf_alph_alpha052_v2 | Float64 | 无量纲 | - | L4 | -1*d_min5*rank_long*ts_rv [拆两层] | -1 * ctx.col("uf_mid_a052_dmin5") * (ctx.col("uf_mid_a052_longret")).rank().over("date") / (ctx.col("uf_mid_a052_longret")).count().over("date") * ctx.col("uf_mid_a052_tsrv") | 0 | Y | NaN=暖机不足/无数据 | alpha052_v2 低点轮动 | 未审计 | 1 |
| uf_alpha101_003 | Float64 | 无量纲 | - | L4 | 原: -1*ts_corr(rank(open),rank(volume),10)。修复: T2 + is_finite 消除 ±inf 污染截面归一化 (2026-11-17 审计) [修正: is_infinite 只杀±inf, 保留NaN/null] | o = ctx.col("uf_csr_open")
v = ctx.col("uf_csr_volume")
mxy0 = (o * v).rolling_mean(10, min_samples=10).over("symbol")
mx0 = o.rolling_mean(10, min_samples=10).over("symbol")
my0 = v.rolling_mean(10, min_samples=10).over("symbol")
sx0 = o.rolling_std(10, min_samples=10, ddof=0).over("symbol")
sy0 = v.rolling_std(10, min_samples=10, ddof=0).over("symbol")
raw = (mxy0 - mx0 * my0) / (sx0 * sy0).over("symbol")
w = pl.when(raw.is_infinite()).then(None).otherwise(raw)
-1 * w | 10 | Y | NaN=暖机不足/无数据 | GTJA105 量价相关性(修复inf) | 值级审计 | 3 |
| uf_alpha101_004 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_rank(uf_csr_low, 9) | -1 * ts_rank(uf_csr_low, 9) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_004 低价时序 | 未审计 | 1 |
| uf_alpha101_005 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(open - ts_mean(close / (1 + vwap_bias), 10)) * (-1 * abs(rank(close - close / (1 + vwap_bias)))) | rank(open - ts_mean(close / (1 + vwap_bias), 10)) * (-1 * abs(rank(close - close / (1 + vwap_bias)))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_005 开盘偏离 | 未审计 | 1 |
| uf_alpha101_011 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_max(close / (1 + vwap_bias) - close, 3)) + rank(ts_min(close / (1 + vwap_bias) - close, 3))) * rank(ts_delta(vo | (rank(ts_max(close / (1 + vwap_bias) - close, 3)) + rank(ts_min(close / (1 + vwap_bias) - close, 3))) * rank(ts_delta(volume, 3)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_011 量价位置 | 未审计 | 1 |
| uf_alpha101_013 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_close, uf_csr_volume, 5)) | -1 * rank(ts_cov(uf_csr_close, uf_csr_volume, 5)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_013 收量协变 | 未审计 | 1 |
| uf_alpha101_016 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_cov(uf_csr_high, uf_csr_volume, 5)) | -1 * rank(ts_cov(uf_csr_high, uf_csr_volume, 5)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_016 高量协变 | 未审计 | 1 |
| uf_alpha101_022 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 原: -1*(ts_delta(ts_corr(high,vol,5),5)*rank(ts_std(close,20)))。修复: corr 段移入 uf_mid_022_delta + is_finite (2026-11-17) | -1 * (uf_mid_022_delta * rank(ts_std(close, 20))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_022 量价相关变化(修复inf) | 未审计 | 3 |
| uf_alpha101_025 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank((-1 * change_pct) * ts_mean(amount, 20) * (close / (1 + vwap_bias)) * (high - close)) | rank((-1 * change_pct) * ts_mean(amount, 20) * (close / (1 + vwap_bias)) * (high - close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_025 量额反转 | 未审计 | 1 |
| uf_csr_vwap | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias)) | rank(close / (1 + vwap_bias)) | 0 | Y | NaN=暖机不足/无数据 | 截面排名_VWAP | 未审计 | 1 |
| uf_alpha101_040 | Float64 | 无量纲 | - | L4 | 原: -1*rank(ts_std(high,10))*ts_corr(high,volume,10)。修复: corr 段移入 uf_mid_040_corr + is_finite (2026-11-17) | -1 * rank(ts_std(high, 10)) * uf_mid_040_corr | 0 | Y | NaN=暖机不足/无数据 | Alpha101_040 高低std相关(修复inf) | 未审计 | 2 |
| uf_alpha101_041 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：sqrt(high * low) - close / (1 + vwap_bias) | sqrt(high * low) - close / (1 + vwap_bias) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_041 几何均价差 | 未审计 | 1 |
| uf_alpha101_044 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_corr(high, uf_csr_volume, 5) | -1 * ts_corr(high, uf_csr_volume, 5) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_044 高量相关 | 未审计 | 1 |
| uf_alpha101_061 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(close / (1 + vwap_bias) - ts_min(close / (1 + vwap_bias), 16)) < rank(ts_corr(close / (1 + vwap_bias), ts_m | if_else(rank(close / (1 + vwap_bias) - ts_min(close / (1 + vwap_bias), 16)) < rank(ts_corr(close / (1 + vwap_bias), ts_mean(amount, 180), 18)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_061 VWAP趋势 | 未审计 | 1 |
| uf_alpha101_062 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(amount, 20), 22), 9)) < rank(if_else(rank(open) + rank(open | if_else(rank(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(amount, 20), 22), 9)) < rank(if_else(rank(open) + rank(open) < rank((high + low) / 2) + rank(high), 1, 0)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_062 VWAP量额 | 未审计 | 1 |
| uf_alpha101_064 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(ts_sum(open * 0.178 + low * 0.822, 12), ts_sum(ts_mean(amount, 120), 12), 17)) < rank(ts_delta((hig | if_else(rank(ts_corr(ts_sum(open * 0.178 + low * 0.822, 12), ts_sum(ts_mean(amount, 120), 12), 17)) < rank(ts_delta((high + low) / 2 * 0.178 + (close / (1 + vwap_bias)) * 0.822, 3)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_064 开盘低点量额 | 未审计 | 1 |
| uf_alpha101_065 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(open * 0.008 + (close / (1 + vwap_bias)) * 0.992, ts_sum(ts_mean(amount, 60), 9), 6)) < rank(open - | if_else(rank(ts_corr(open * 0.008 + (close / (1 + vwap_bias)) * 0.992, ts_sum(ts_mean(amount, 60), 9), 6)) < rank(open - ts_min(open, 14)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_065 开盘量额 | 未审计 | 1 |
| uf_alpha101_068 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(ts_rank(ts_corr(uf_csr_high, uf_csr_adv15, 9), 14) < rank(ts_delta(close*0.518 + low*0.482, 1)), -1, 1) | if_else(ts_rank(ts_corr(uf_csr_high, uf_csr_adv15, 9), 14) < rank(ts_delta(close*0.518 + low*0.482, 1)), -1, 1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_068 高低价相关判断 | 未审计 | 1 |
| uf_alpha101_072 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 9), 10)) / rank(decay_linear(ts_corr(ts_rank(close / (1 | rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 9), 10)) / rank(decay_linear(ts_corr(ts_rank(close / (1 + vwap_bias), 4), ts_rank(volume, 19), 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_072 均价量额比 | 未审计 | 1 |
| uf_alpha101_073 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(ts_delta(close / (1 + vwap_bias), 5), 3)), ts_rank(decay_linear(-ts_delta(open * 0.147 + low  | -1 * max(rank(decay_linear(ts_delta(close / (1 + vwap_bias), 5), 3)), ts_rank(decay_linear(-ts_delta(open * 0.147 + low * 0.853, 2) / (open * 0.147 + low * 0.853), 3), 17)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_073 VWAP动量 | 未审计 | 1 |
| uf_rank_hvw | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(high * 0.026 + (close / (1 + vwap_bias)) * 0.974) | rank(high * 0.026 + (close / (1 + vwap_bias)) * 0.974) | 0 | Y | NaN=暖机不足/无数据 | 中间_高VWAP混合排名 | 未审计 | 1 |
| uf_alpha101_075 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias), volume, 4)) - rank(ts_corr(uf_csr_low, ts_mean(amount, 50), 12)) | rank(ts_corr(close / (1 + vwap_bias), volume, 4)) - rank(ts_corr(uf_csr_low, ts_mean(amount, 50), 12)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_075 量价对比 | 未审计 | 1 |
| uf_alpha101_077 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear((high + low) / 2 - close / (1 + vwap_bias), 20)), rank(decay_linear(ts_corr((high + low) / 2, ts_m | min(rank(decay_linear((high + low) / 2 - close / (1 + vwap_bias), 20)), rank(decay_linear(ts_corr((high + low) / 2, ts_mean(amount, 40), 3), 6))) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_077 均价压缩 | 未审计 | 1 |
| uf_alpha101_083 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(rank(ts_delay((high - low) / (ts_sum(close, 5) / 5), 2)) * rank(volume)) / (((high - low) / (ts_sum(close, 5) / 5)) / ( | (rank(ts_delay((high - low) / (ts_sum(close, 5) / 5), 2)) * rank(volume)) / (((high - low) / (ts_sum(close, 5) / 5)) / (close / (1 + vwap_bias) - close)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_083 振幅修正 | 未审计 | 1 |
| uf_alpha101_086 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * if_else(ts_rank(ts_corr(close, ts_sum(ts_mean(amount,20), 15), 6), 20) < rank(close - close / (1 + vwap_bias)), 1,  | -1 * if_else(ts_rank(ts_corr(close, ts_sum(ts_mean(amount,20), 15), 6), 20) < rank(close - close / (1 + vwap_bias)), 1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_086 价格异动排名 | 未审计 | 1 |
| uf_alpha101_092 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(ts_rank(decay_linear(if_else((high + low) / 2 + close < low + open, 1, 0), 15), 19), ts_rank(decay_linear(ts_corr(uf | min(ts_rank(decay_linear(if_else((high + low) / 2 + close < low + open, 1, 0), 15), 19), ts_rank(decay_linear(ts_corr(uf_csr_low, uf_csr_adv30, 8), 7), 7)) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_092 形态量额 | 未审计 | 1 |
| uf_gtja_001 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_corr(uf_mid_709caf11, uf_mid_b660f8e5, 6)) | (-1 * ts_corr(uf_mid_709caf11, uf_mid_b660f8e5, 6)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-1 | 未审计 | 1 |
| uf_gtja_005 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(-1 * ts_max(uf_mid_b850fd75, 3)) | (-1 * ts_max(uf_mid_b850fd75, 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-5 | 未审计 | 1 |
| uf_rank_corr_hv3 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_high, uf_csr_volume, 3)) | rank(ts_corr(uf_csr_high, uf_csr_volume, 3)) | 0 | Y | NaN=暖机不足/无数据 | 中间_高量相关排名3 | 未审计 | 1 |
| uf_gtja_061 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：max(rank(decay_linear(ts_delta((amount / (volume * 100)), 1), 12)), rank(decay_linear(uf_mid_c6984c61, 17))) * -1 | max(rank(decay_linear(ts_delta((amount / (volume * 100)), 1), 12)), rank(decay_linear(uf_mid_c6984c61, 17))) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-61 | 未审计 | 1 |
| uf_gtja_062 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-ts_corr(high, uf_mid_3f2a4f93, 5) | -ts_corr(high, uf_mid_3f2a4f93, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA-62 | 未审计 | 1 |
| uf_gtja_064 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：max( rank(decay_linear(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 4), 4)), rank(decay_linear(max(ts_corr(uf_mid_21c1d760, | max( rank(decay_linear(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 4), 4)), rank(decay_linear(max(ts_corr(uf_mid_21c1d760, uf_mid_fa80feb2, 4), 13), 14)) ) * -1 | 0 | Y | NaN=暖机不足/无数据 | GTJA-64 | 未审计 | 1 |
| uf_gtja_069 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_sdtm_69 > uf_mid_sdbm_69, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdtm_69, if_else(uf_mid_sdtm_69 == u | if_else(uf_mid_sdtm_69 > uf_mid_sdbm_69, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdtm_69, if_else(uf_mid_sdtm_69 == uf_mid_sdbm_69, 0, (uf_mid_sdtm_69 - uf_mid_sdbm_69) / uf_mid_sdbm_69)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_069 开盘动量差 | 未审计 | 1 |
| uf_gtja_074 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(ts_sum(low*0.35 + (amount / (volume * 100))*0.65, 20), ts_sum(ts_mean(volume, 40), 20), 7)) + rank(ts_corr( | rank(ts_corr(ts_sum(low*0.35 + (amount / (volume * 100))*0.65, 20), ts_sum(ts_mean(volume, 40), 20), 7)) + rank(ts_corr(uf_mid_3615043f, uf_mid_6634eeb8, 6)) | 0 | Y | NaN=暖机不足/无数据 | GTJA-74 | 未审计 | 1 |
| uf_gtja_101 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：((rank(ts_corr(close, ts_sum(ts_mean(volume, 30), 37), 15)) < rank(ts_corr(uf_mid_58939b52, uf_mid_6634eeb8, 11))) * -1) | ((rank(ts_corr(close, ts_sum(ts_mean(volume, 30), 37), 15)) < rank(ts_corr(uf_mid_58939b52, uf_mid_6634eeb8, 11))) * -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA-101 | 未审计 | 1 |
| uf_gtja_119 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(volume, 5), 26), 5), 7)) - rank(decay_linear(ts_rank(t | rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_sum(ts_mean(volume, 5), 26), 5), 7)) - rank(decay_linear(ts_rank(ts_min(ts_corr(uf_csr_open, uf_csr_mv15, 21), 9), 7), 8)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_119 双衰减相关差 | 未审计 | 1 |
| uf_gtja_124 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(close - close / (1 + vwap_bias)) / decay_linear(uf_rank_maxc30, 2) | (close - close / (1 + vwap_bias)) / decay_linear(uf_rank_maxc30, 2) | 0 | Y | NaN=暖机不足/无数据 | GTJA_124 价差/排名衰减 | 未审计 | 1 |
| uf_gtja_125 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_mean(volume, 80), 20), 20)) / rank(decay_linear(ts_delta(0.5*close | rank(decay_linear(ts_corr(close / (1 + vwap_bias), ts_mean(volume, 80), 20), 20)) / rank(decay_linear(ts_delta(0.5*close + 0.5*close / (1 + vwap_bias), 3), 16)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_125 量价相关衰减比 | 未审计 | 1 |
| uf_gtja_138 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * (rank(decay_linear(ts_delta(0.7*low + 0.3*close / (1 + vwap_bias), 3), 20)) - ts_rank(decay_linear(ts_rank(ts_corr( | -1 * (rank(decay_linear(ts_delta(0.7*low + 0.3*close / (1 + vwap_bias), 3), 20)) - ts_rank(decay_linear(ts_rank(ts_corr(ts_rank(low, 8), ts_rank(ts_mean(volume, 60), 17), 5), 19), 16), 7)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_138 加权价量衰减差 | 未审计 | 1 |
| uf_gtja_140 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：min(rank(decay_linear(uf_csr_open + uf_csr_low - uf_csr_high - uf_csr_close, 8)), ts_rank(decay_linear(ts_corr(ts_rank(c | min(rank(decay_linear(uf_csr_open + uf_csr_low - uf_csr_high - uf_csr_close, 8)), ts_rank(decay_linear(ts_corr(ts_rank(close, 8), ts_rank(ts_mean(volume, 60), 20), 8), 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_140 双衰减最小 | 未审计 | 1 |
| uf_gtja_141 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(ts_corr(uf_csr_high, uf_csr_mv15, 9)) | -1 * rank(ts_corr(uf_csr_high, uf_csr_mv15, 9)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_141 负高低量相关 | 未审计 | 1 |
| uf_gtja_142 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * uf_rank_tsrc10_142 * uf_rank_d2_142 * uf_rank_tsrvrel_142 | -1 * uf_rank_tsrc10_142 * uf_rank_d2_142 * uf_rank_tsrvrel_142 | 0 | Y | NaN=暖机不足/无数据 | GTJA_142 三重动量排名 | 未审计 | 1 |
| uf_gtja_144 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close < ts_delay(close, 1), uf_mid_144_ar, 0), 20) / ts_sum(if_else(close < ts_delay(close, 1), 1, 0), 20 | ts_sum(if_else(close < ts_delay(close, 1), uf_mid_144_ar, 0), 20) / ts_sum(if_else(close < ts_delay(close, 1), 1, 0), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_144 下跌日收益率/成交 | 未审计 | 1 |
| uf_gtja_156 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * max(rank(decay_linear(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5), 3)), rank(decay_linear(-1 * ( | -1 * max(rank(decay_linear(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5), 3)), rank(decay_linear(-1 * (uf_mid_156_bin - ts_delay(uf_mid_156_bin, 2)) / uf_mid_156_bin, 3))) | 0 | Y | NaN=暖机不足/无数据 | GTJA_156 双动量排名负向 | 未审计 | 1 |
| uf_gtja_159 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：((close - ts_sum(uf_mid_159_p2, 6)) / ts_sum(uf_mid_159_p1, 6) * 288 + (close - ts_sum(uf_mid_159_p2, 12)) / ts_sum(uf_m | ((close - ts_sum(uf_mid_159_p2, 6)) / ts_sum(uf_mid_159_p1, 6) * 288 + (close - ts_sum(uf_mid_159_p2, 12)) / ts_sum(uf_mid_159_p1, 12) * 144 + (close - ts_sum(uf_mid_159_p2, 24)) / ts_sum(uf_mid_159_p1, 24) * 144) * 100 / 504 | 0 | Y | NaN=暖机不足/无数据 | GTJA_159 三窗口区间振荡 | 未审计 | 1 |
| uf_gtja_166 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：5 * ts_sum(uf_mid_166_centered, 20) / power(ts_sum(power(uf_mid_166_mp, 2), 20), 1.5) | 5 * ts_sum(uf_mid_166_centered, 20) / power(ts_sum(power(uf_mid_166_mp, 2), 20), 1.5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_166 收益动量偏度 | 未审计 | 1 |
| uf_rank_r3_170 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5)) | rank(close / (1 + vwap_bias) - ts_delay(close / (1 + vwap_bias), 5)) | 0 | Y | NaN=暖机不足/无数据 | 170: rank(dvwap5) | 未审计 | 1 |
| uf_gtja_172 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100  | ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_172 波动方向不对称 | 未审计 | 1 |
| uf_gtja_176 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_corr(uf_csr_stochk, uf_csr_volume, 6) | ts_corr(uf_csr_stochk, uf_csr_volume, 6) | 0 | Y | NaN=暖机不足/无数据 | GTJA_176 随机指标量相关 | 未审计 | 1 |
| uf_gtja_179 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(close / (1 + vwap_bias), volume, 4)) * rank(ts_corr(uf_csr_low, uf_csr_mv50, 12)) | rank(ts_corr(close / (1 + vwap_bias), volume, 4)) * rank(ts_corr(uf_csr_low, uf_csr_mv50, 12)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_179 量价双重相关 | 未审计 | 1 |
| uf_gtja_186 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：(ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 | (ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6) + ts_delay(ts_mean(abs(uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 - uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) / (uf_mid_pos_ld14 * 100 / uf_mid_sum_tr14 + uf_mid_pos_hd14 * 100 / uf_mid_sum_tr14) * 100, 6), 6)) / 2 | 0 | Y | NaN=暖机不足/无数据 | GTJA_186 波动方向平滑 | 未审计 | 1 |
| uf_kst_signal | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_mean(uf_kst, 9) | ts_mean(uf_kst, 9) | 0 | Y | NaN=暖机不足/无数据 | KST 信号线 | 未审计 | 1 |
| uf_quan_buy_pressure | Float64 | 无量纲 | - | L4 | cs_rank(corr(ret5, volchg5, 20)) [拆两层] | (ctx.col("uf_mid_quan_bp_corr")).rank().over("date") / (ctx.col("uf_mid_quan_bp_corr")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | buy_pressure 买入压力 | 未审计 | 1 |
| uf_quan_gap_overnight | Float64 | 无量纲 | - | L4 | cs_rank(ma20(gap)) [拆两层] | (ctx.col("uf_mid_quan_go_gapma")).rank().over("date") / (ctx.col("uf_mid_quan_go_gapma")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | gap_overnight 隔夜缺口 | 未审计 | 1 |
| uf_quan_hf_pv_corr_21 | Float64 | 无量纲 | - | L4 | cs_rank(corr(close,vol,21)) [拆两层] | (ctx.col("uf_mid_quan_hfpv_corr")).rank().over("date") / (ctx.col("uf_mid_quan_hfpv_corr")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | hf_pv_corr_21 高频量价相关 | 未审计 | 1 |
| uf_quan_lvlh2_alpha21 | Float64 | 无量纲 | - | L4 | cs_rank(sig) [拆两层] | (ctx.col("uf_mid_quan_lvlh2_sig")).rank().over("date") / (ctx.col("uf_mid_quan_lvlh2_sig")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | lvlh2_alpha21 高低区间alpha | 未审计 | 1 |
| uf_quan_quantgpt_ret_vol_mom | Float64 | 无量纲 | - | L4 | cs_rank(decay5(ret*vol/adv20)) [拆两层] | (ctx.col("uf_mid_quan_qgpt_rvdl")).rank().over("date") / (ctx.col("uf_mid_quan_qgpt_rvdl")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | quantgpt_ret_vol_mom 量价动量 | 未审计 | 1 |
| uf_quan_salience_str | Float64 | 无量纲 | - | L4 | cs_rank(max_ret20/sum_abs20) [拆两层] | (ctx.col("uf_mid_quan_str_ratio")).rank().over("date") / (ctx.col("uf_mid_quan_str_ratio")).count().over("date") | 0 | Y | NaN=暖机不足/无数据 | salience_STR 收益显著性 | 未审计 | 1 |
| uf_sequ_seq_v2_rps_breakout | Float64 | 无量纲 | 复权价（同列 close） | L4 | RPS60/120 双突破 + 60日新高 [拆两层] | p60 = (ctx.col("uf_mid_sequ_r60")).rank().over("date") / (ctx.col("uf_mid_sequ_r60")).count().over("date")
p120 = (ctx.col("uf_mid_sequ_r120")).rank().over("date") / (ctx.col("uf_mid_sequ_r120")).count().over("date")
c = ctx.col("close")
hh60 = ctx.col("uf_mid_sequ_hh60")
pl.when((p60 > 0.8) & (p120 > 0.7) & (c >= hh60 * 0.999)).then(1.0).otherwise(0.0) | 0 | Y | NaN=暖机不足/无数据 | seq_v2_rps_breakout RPS突破 | 未审计 | 1 |
| uf_acad_r_beta | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 (修复: 市场均值/收益正确分组) | r = ctx.col("uf_mid_rb_ret")
mk = ctx.col("uf_mid_rb_mr")
mxyc0 = (r * mk).rolling_mean(60, min_samples=60).over("symbol")
mxc0 = r.rolling_mean(60, min_samples=60).over("symbol")
myc0 = mk.rolling_mean(60, min_samples=60).over("symbol")
cv = mxyc0 - mxc0 * myc0
vr = mk.rolling_var(60, min_samples=60).over("symbol")
pl.when(vr > 0).then(cv / vr).otherwise(None) | 60 | Y | NaN=暖机不足/无数据 | Acd-r_beta (修复) | 未审计 | 2 |
| uf_alph_alpha005_v2 | Float64 | 无量纲 | - | L4 | 从 factorlib 等价移植 (修复: 时序/截面分组拆层) | r1 = ctx.col("uf_mid_a5_r1")
r2 = ctx.col("uf_mid_a5_r2")
raw = r1 * (-1 * r2.abs())
raw | 0 | Y | NaN=暖机不足/无数据 | A2-alpha005_v2 (修复) | 未审计 | 2 |
| uf_alpha101_027 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(0.5 < rank(ts_sum(ts_corr(uf_csr_volume, uf_csr_vwap, 6), 2) / 2), -1, 1) | if_else(0.5 < rank(ts_sum(ts_corr(uf_csr_volume, uf_csr_vwap, 6), 2) / 2), -1, 1) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_027 量价分位 | 未审计 | 1 |
| uf_alpha101_074 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(rank(ts_corr(close, ts_sum(ts_mean(amount, 30), 37), 15)) < rank(ts_corr(uf_rank_hvw, uf_csr_volume, 11)), -1, 0 | if_else(rank(ts_corr(close, ts_sum(ts_mean(amount, 30), 37), 15)) < rank(ts_corr(uf_rank_hvw, uf_csr_volume, 11)), -1, 0) | 0 | Y | NaN=暖机不足/无数据 | Alpha101_074 高VWAP量额 | 未审计 | 1 |
| uf_rank_corr_vv5 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_vwap, 5)) | rank(ts_corr(uf_csr_volume, uf_csr_vwap, 5)) | 0 | Y | NaN=暖机不足/无数据 | 中间_量价相关排名5 | 未审计 | 1 |
| uf_gtja_032 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_sum(uf_rank_corr_hv3, 3) | -1 * ts_sum(uf_rank_corr_hv3, 3) | 0 | Y | NaN=暖机不足/无数据 | GTJA_032 高低量相关排名负向 | 未审计 | 1 |
| uf_rank_corr_vv6 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_corr(uf_csr_volume, uf_csr_vwap, 6)) | rank(ts_corr(uf_csr_volume, uf_csr_vwap, 6)) | 0 | Y | NaN=暖机不足/无数据 | 量价6日相关排名(中间) | 未审计 | 1 |
| uf_gtja_075 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(close - open > 0 and uf_mid_rb_mr < 0, 1, 0), 50) / ts_sum(if_else(abs(close - open) > 0 and uf_mid_rb_mr | ts_sum(if_else(close - open > 0 and uf_mid_rb_mr < 0, 1, 0), 50) / ts_sum(if_else(abs(close - open) > 0 and uf_mid_rb_mr < 0, 1, 0), 50) | 0 | Y | NaN=暖机不足/无数据 | GTJA_075 市场跌日上涨占比 | 未审计 | 1 |
| uf_gtja_098 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_98_cond <= 0.05, -1 * (close - ts_min(close, 100)), -1 * (close - ts_delay(close, 3))) | if_else(uf_mid_98_cond <= 0.05, -1 * (close - ts_min(close, 100)), -1 * (close - ts_delay(close, 3))) | 0 | Y | NaN=暖机不足/无数据 | GTJA_098 动量偏离条件 | 未审计 | 1 |
| uf_gtja_114 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_pd114 * power(uf_csr_volume, 2) / uf_mid_114_den | uf_rank_pd114 * power(uf_csr_volume, 2) / uf_mid_114_den | 0 | Y | NaN=暖机不足/无数据 | GTJA_114 波动比率排名 | 未审计 | 1 |
| uf_gtja_130 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume,40), 9), 10)) / rank(decay_linear(ts_corr(uf_csr_vwap, uf_csr_vol | rank(decay_linear(ts_corr((high+low)/2, ts_mean(volume,40), 9), 10)) / rank(decay_linear(ts_corr(uf_csr_vwap, uf_csr_volume, 7), 3)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_130 双量价相关比 | 未审计 | 1 |
| uf_gtja_137 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：16 * uf_mid_num137 / (if_else(uf_mid_conda_137 > 0.5, uf_mid_var1_137, if_else(uf_mid_condb_137 > 0.5, uf_mid_var2_137,  | 16 * uf_mid_num137 / (if_else(uf_mid_conda_137 > 0.5, uf_mid_var1_137, if_else(uf_mid_condb_137 > 0.5, uf_mid_var2_137, uf_mid_var3_137)) + 0.0000001) * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc) | 0 | Y | NaN=暖机不足/无数据 | GTJA_137 波动加速TR | 未审计 | 1 |
| uf_gtja_154 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_mid_154_a < uf_mid_154_c, 1, -1) | if_else(uf_mid_154_a < uf_mid_154_c, 1, -1) | 0 | Y | NaN=暖机不足/无数据 | GTJA_154 价量比较信号 | 未审计 | 1 |
| uf_gtja_157 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_min(uf_mid_157_lhs, 5) + ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5) | ts_min(uf_mid_157_lhs, 5) + ts_rank(ts_delay(-1 * (close / ts_delay(close, 1) - 1), 6), 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_157 时序动量双层排名 | 未审计 | 1 |
| uf_gtja_163 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(uf_mid_163_inner) | rank(uf_mid_163_inner) | 0 | Y | NaN=暖机不足/无数据 | GTJA_163 负收益量价排名 | 未审计 | 1 |
| uf_gtja_170 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_rank_r1_170 * volume / ts_mean(volume, 20) * high * uf_rank_r2_170 / (ts_sum(high, 5) / 5) - uf_rank_r3_170 | uf_rank_r1_170 * volume / ts_mean(volume, 20) * high * uf_rank_r2_170 / (ts_sum(high, 5) / 5) - uf_rank_r3_170 | 0 | Y | NaN=暖机不足/无数据 | GTJA_170 量价排名组合 | 未审计 | 1 |
| uf_gtja_182 | Float64 | 无量纲 | 复权价（同列 close） | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(if_else(if_else(close - open > 0, 1, 0) == if_else(uf_mid_rb_mr > 0, 1, 0), 1, 0), 20) / 20 | ts_sum(if_else(if_else(close - open > 0, 1, 0) == if_else(uf_mid_rb_mr > 0, 1, 0), 1, 0), 20) / 20 | 0 | Y | NaN=暖机不足/无数据 | GTJA_182 与市场同向占比 | 未审计 | 1 |
| uf_gtja_190 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：log((ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, 1, 0), 20) - 1) * ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, uf_mi | log((ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, 1, 0), 20) - 1) * ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, uf_mid_sq_190, 0), 20) / (ts_sum(if_else(uf_mid_p1_190 < uf_mid_p2_190, 1, 0), 20) * ts_sum(if_else(uf_mid_p1_190 > uf_mid_p2_190, uf_mid_sq_190, 0), 20) + 0.0000001)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_190 动量偏离对数比 | 未审计 | 1 |
| uf_kst_hist | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：uf_kst - uf_kst_signal | uf_kst - uf_kst_signal | 0 | Y | NaN=暖机不足/无数据 | KST 柱状图 | 未审计 | 1 |
| uf_kst_state | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：if_else(uf_kst > uf_kst_signal, 1, 0) | if_else(uf_kst > uf_kst_signal, 1, 0) | 0 | Y | NaN=暖机不足/无数据 | KST 多空状态 | 未审计 | 1 |
| uf_gtja016 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * ts_max(uf_rank_corr_vv5, 5) | -1 * ts_max(uf_rank_corr_vv5, 5) | 0 | Y | NaN=暖机不足/无数据 | GTJA016 量价相关反转 | 未审计 | 1 |
| uf_gtja_036 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：rank(ts_sum(uf_rank_corr_vv6, 2)) | rank(ts_sum(uf_rank_corr_vv6, 2)) | 0 | Y | NaN=暖机不足/无数据 | GTJA_036 量价相关排名 | 未审计 | 1 |
| uf_gtja_055 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(16 * uf_mid_num137 / uf_mid_denom_55 * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc), 20) | ts_sum(16 * uf_mid_num137 / uf_mid_denom_55 * if_else(uf_mid_abshc > uf_mid_abslc, uf_mid_abshc, uf_mid_abslc), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_055 波动加速TR20 | 未审计 | 1 |
| uf_gtja_090 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：-1 * rank(uf_mid_corr_wv5) | -1 * rank(uf_mid_corr_wv5) | 0 | Y | NaN=暖机不足/无数据 | GTJA_090 负量价相关排名 | 未审计 | 1 |
| uf_gtja_181 | Float64 | 无量纲 | - | L4 | 自定义 因子（自动生成定义，待人工补描述）；公式：ts_sum(uf_mid_181_ret - ts_mean(uf_mid_181_ret, 20) - power(uf_mid_181_bcent, 2), 20) / ts_sum(power(uf_mid_181_bcent, 3 | ts_sum(uf_mid_181_ret - ts_mean(uf_mid_181_ret, 20) - power(uf_mid_181_bcent, 2), 20) / ts_sum(power(uf_mid_181_bcent, 3), 20) | 0 | Y | NaN=暖机不足/无数据 | GTJA_181 市场条件偏度 | 未审计 | 1 |
| uf_val_ep | Float64 | 无量纲 | - | L4 | 1/pe_ttm（市盈率倒数，越便宜越大） | 1 / pe_ttm | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |
| uf_val_bp | Float64 | 无量纲 | - | L4 | 1/pb（市净率倒数，越便宜越大） | 1 / pb | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |
| uf_val_sp | Float64 | 无量纲 | - | L4 | 1/ps_ttm（市销率倒数，越便宜越大） | 1 / ps_ttm | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |
| uf_val_dy | Float64 | 无量纲 | - | L4 | 股息率 dv_ratio（%） | dv_ratio | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |
| uf_fin_ocf_ratio | Float64 | 无量纲 | - | L4 | 经营现金流/营收（现金转化率，越大越好） | net_operating_cash_flow / revenue | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |
| uf_fin_accrual_inv | Float64 | 无量纲 | - | L4 | 负应计质量 = -(净利润-经营现金流)/总资产（越大越好） | -(net_income - net_operating_cash_flow) / total_assets | 0 | Y | NaN=暖机不足/无数据 |  | 值级审计 | 1 |

## factor_values_mid

layer=`L4` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=同 yearly + 中间量列 · missing=NaN=暖机不足

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L4 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L4 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| mid_rb_mk | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_rb_mk 的内部中间列，拆表后列名 mid_rb_mk） |  | 0 | Y | NaN=暖机不足 | uf_mid_rb_mk | 已审计(重构拆分) | r16b.1 |
| mid_rb_ret | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_rb_ret 的内部中间列，拆表后列名 mid_rb_ret） |  | 0 | Y | NaN=暖机不足 | uf_mid_rb_ret | 已审计(重构拆分) | r16b.1 |
| mid_a5_va10 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a5_va10 的内部中间列，拆表后列名 mid_a5_va10） |  | 0 | Y | NaN=暖机不足 | uf_mid_a5_va10 | 已审计(重构拆分) | r16b.1 |
| mid_a5_r2 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a5_r2 的内部中间列，拆表后列名 mid_a5_r2） |  | 0 | Y | NaN=暖机不足 | uf_mid_a5_r2 | 已审计(重构拆分) | r16b.1 |
| mid_a052_dmin5 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a052_dmin5 的内部中间列，拆表后列名 mid_a052_dmin5） |  | 0 | Y | NaN=暖机不足 | uf_mid_a052_dmin5 | 已审计(重构拆分) | r16b.1 |
| mid_a052_longret | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a052_longret 的内部中间列，拆表后列名 mid_a052_longret） |  | 0 | Y | NaN=暖机不足 | uf_mid_a052_longret | 已审计(重构拆分) | r16b.1 |
| mid_a052_tsrv | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a052_tsrv 的内部中间列，拆表后列名 mid_a052_tsrv） |  | 0 | Y | NaN=暖机不足 | uf_mid_a052_tsrv | 已审计(重构拆分) | r16b.1 |
| mid_022_delta | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_022_delta 的内部中间列，拆表后列名 mid_022_delta） |  | 0 | Y | NaN=暖机不足 | uf_mid_022_delta | 已审计(重构拆分) | r16b.1 |
| mid_040_corr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_040_corr 的内部中间列，拆表后列名 mid_040_corr） |  | 0 | Y | NaN=暖机不足 | uf_mid_040_corr | 已审计(重构拆分) | r16b.1 |
| mid_709caf11 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_709caf11 的内部中间列，拆表后列名 mid_709caf11） |  | 0 | Y | NaN=暖机不足 | uf_mid_709caf11 | 已审计(重构拆分) | r16b.1 |
| mid_b660f8e5 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_b660f8e5 的内部中间列，拆表后列名 mid_b660f8e5） |  | 0 | Y | NaN=暖机不足 | uf_mid_b660f8e5 | 已审计(重构拆分) | r16b.1 |
| mid_b850fd75 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_b850fd75 的内部中间列，拆表后列名 mid_b850fd75） |  | 0 | Y | NaN=暖机不足 | uf_mid_b850fd75 | 已审计(重构拆分) | r16b.1 |
| mid_abshc | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_abshc 的内部中间列，拆表后列名 mid_abshc） |  | 0 | Y | NaN=暖机不足 | uf_mid_abshc | 已审计(重构拆分) | r16b.1 |
| mid_abslc | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_abslc 的内部中间列，拆表后列名 mid_abslc） |  | 0 | Y | NaN=暖机不足 | uf_mid_abslc | 已审计(重构拆分) | r16b.1 |
| mid_p3_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_p3_55 的内部中间列，拆表后列名 mid_p3_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_p3_55 | 已审计(重构拆分) | r16b.1 |
| mid_p4_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_p4_55 的内部中间列，拆表后列名 mid_p4_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_p4_55 | 已审计(重构拆分) | r16b.1 |
| mid_num137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_num137 的内部中间列，拆表后列名 mid_num137） |  | 0 | Y | NaN=暖机不足 | uf_mid_num137 | 已审计(重构拆分) | r16b.1 |
| mid_c6984c61 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_c6984c61 的内部中间列，拆表后列名 mid_c6984c61） |  | 0 | Y | NaN=暖机不足 | uf_mid_c6984c61 | 已审计(重构拆分) | r16b.1 |
| mid_3f2a4f93 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_3f2a4f93 的内部中间列，拆表后列名 mid_3f2a4f93） |  | 0 | Y | NaN=暖机不足 | uf_mid_3f2a4f93 | 已审计(重构拆分) | r16b.1 |
| mid_21c1d760 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_21c1d760 的内部中间列，拆表后列名 mid_21c1d760） |  | 0 | Y | NaN=暖机不足 | uf_mid_21c1d760 | 已审计(重构拆分) | r16b.1 |
| mid_3615043f | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_3615043f 的内部中间列，拆表后列名 mid_3615043f） |  | 0 | Y | NaN=暖机不足 | uf_mid_3615043f | 已审计(重构拆分) | r16b.1 |
| mid_6634eeb8 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_6634eeb8 的内部中间列，拆表后列名 mid_6634eeb8） |  | 0 | Y | NaN=暖机不足 | uf_mid_6634eeb8 | 已审计(重构拆分) | r16b.1 |
| mid_fa80feb2 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_fa80feb2 的内部中间列，拆表后列名 mid_fa80feb2） |  | 0 | Y | NaN=暖机不足 | uf_mid_fa80feb2 | 已审计(重构拆分) | r16b.1 |
| mid_sdbm_69 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sdbm_69 的内部中间列，拆表后列名 mid_sdbm_69） |  | 0 | Y | NaN=暖机不足 | uf_mid_sdbm_69 | 已审计(重构拆分) | r16b.1 |
| mid_sdtm_69 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sdtm_69 的内部中间列，拆表后列名 mid_sdtm_69） |  | 0 | Y | NaN=暖机不足 | uf_mid_sdtm_69 | 已审计(重构拆分) | r16b.1 |
| mid_98_s100 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_98_s100 的内部中间列，拆表后列名 mid_98_s100） |  | 0 | Y | NaN=暖机不足 | uf_mid_98_s100 | 已审计(重构拆分) | r16b.1 |
| mid_58939b52 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_58939b52 的内部中间列，拆表后列名 mid_58939b52） |  | 0 | Y | NaN=暖机不足 | uf_mid_58939b52 | 已审计(重构拆分) | r16b.1 |
| mid_abshl | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_abshl 的内部中间列，拆表后列名 mid_abshl） |  | 0 | Y | NaN=暖机不足 | uf_mid_abshl | 已审计(重构拆分) | r16b.1 |
| mid_absco | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_absco 的内部中间列，拆表后列名 mid_absco） |  | 0 | Y | NaN=暖机不足 | uf_mid_absco | 已审计(重构拆分) | r16b.1 |
| mid_144_ar | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_144_ar 的内部中间列，拆表后列名 mid_144_ar） |  | 0 | Y | NaN=暖机不足 | uf_mid_144_ar | 已审计(重构拆分) | r16b.1 |
| mid_156_bin | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_156_bin 的内部中间列，拆表后列名 mid_156_bin） |  | 0 | Y | NaN=暖机不足 | uf_mid_156_bin | 已审计(重构拆分) | r16b.1 |
| mid_157_rrd | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_157_rrd 的内部中间列，拆表后列名 mid_157_rrd） |  | 0 | Y | NaN=暖机不足 | uf_mid_157_rrd | 已审计(重构拆分) | r16b.1 |
| mid_159_p1 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_159_p1 的内部中间列，拆表后列名 mid_159_p1） |  | 0 | Y | NaN=暖机不足 | uf_mid_159_p1 | 已审计(重构拆分) | r16b.1 |
| mid_159_p2 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_159_p2 的内部中间列，拆表后列名 mid_159_p2） |  | 0 | Y | NaN=暖机不足 | uf_mid_159_p2 | 已审计(重构拆分) | r16b.1 |
| mid_166_centered | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_166_centered 的内部中间列，拆表后列名 mid_166_centered） |  | 0 | Y | NaN=暖机不足 | uf_mid_166_centered | 已审计(重构拆分) | r16b.1 |
| mid_166_mp | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_166_mp 的内部中间列，拆表后列名 mid_166_mp） |  | 0 | Y | NaN=暖机不足 | uf_mid_166_mp | 已审计(重构拆分) | r16b.1 |
| mid_pos_hd14 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_pos_hd14 的内部中间列，拆表后列名 mid_pos_hd14） |  | 0 | Y | NaN=暖机不足 | uf_mid_pos_hd14 | 已审计(重构拆分) | r16b.1 |
| mid_pos_ld14 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_pos_ld14 的内部中间列，拆表后列名 mid_pos_ld14） |  | 0 | Y | NaN=暖机不足 | uf_mid_pos_ld14 | 已审计(重构拆分) | r16b.1 |
| mid_sum_tr14 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sum_tr14 的内部中间列，拆表后列名 mid_sum_tr14） |  | 0 | Y | NaN=暖机不足 | uf_mid_sum_tr14 | 已审计(重构拆分) | r16b.1 |
| mid_181_ret | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_181_ret 的内部中间列，拆表后列名 mid_181_ret） |  | 0 | Y | NaN=暖机不足 | uf_mid_181_ret | 已审计(重构拆分) | r16b.1 |
| mid_p1_190 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_p1_190 的内部中间列，拆表后列名 mid_p1_190） |  | 0 | Y | NaN=暖机不足 | uf_mid_p1_190 | 已审计(重构拆分) | r16b.1 |
| mid_p2_190 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_p2_190 的内部中间列，拆表后列名 mid_p2_190） |  | 0 | Y | NaN=暖机不足 | uf_mid_p2_190 | 已审计(重构拆分) | r16b.1 |
| mid_006_corr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_006_corr 的内部中间列，拆表后列名 mid_006_corr） |  | 0 | Y | NaN=暖机不足 | uf_mid_006_corr | 已审计(重构拆分) | r16b.1 |
| mid_0ab7cb7d | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_0ab7cb7d 的内部中间列，拆表后列名 mid_0ab7cb7d） |  | 0 | Y | NaN=暖机不足 | uf_mid_0ab7cb7d | 已审计(重构拆分) | r16b.1 |
| mid_107128b3 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_107128b3 的内部中间列，拆表后列名 mid_107128b3） |  | 0 | Y | NaN=暖机不足 | uf_mid_107128b3 | 已审计(重构拆分) | r16b.1 |
| mid_114_part | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_114_part 的内部中间列，拆表后列名 mid_114_part） |  | 0 | Y | NaN=暖机不足 | uf_mid_114_part | 已审计(重构拆分) | r16b.1 |
| mid_114_pd | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_114_pd 的内部中间列，拆表后列名 mid_114_pd） |  | 0 | Y | NaN=暖机不足 | uf_mid_114_pd | 已审计(重构拆分) | r16b.1 |
| mid_3722c3c1 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_3722c3c1 的内部中间列，拆表后列名 mid_3722c3c1） |  | 0 | Y | NaN=暖机不足 | uf_mid_3722c3c1 | 已审计(重构拆分) | r16b.1 |
| mid_40df53e8 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_40df53e8 的内部中间列，拆表后列名 mid_40df53e8） |  | 0 | Y | NaN=暖机不足 | uf_mid_40df53e8 | 已审计(重构拆分) | r16b.1 |
| mid_489cd829 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_489cd829 的内部中间列，拆表后列名 mid_489cd829） |  | 0 | Y | NaN=暖机不足 | uf_mid_489cd829 | 已审计(重构拆分) | r16b.1 |
| mid_922fb1da | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_922fb1da 的内部中间列，拆表后列名 mid_922fb1da） |  | 0 | Y | NaN=暖机不足 | uf_mid_922fb1da | 已审计(重构拆分) | r16b.1 |
| mid_a5391fed | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a5391fed 的内部中间列，拆表后列名 mid_a5391fed） |  | 0 | Y | NaN=暖机不足 | uf_mid_a5391fed | 已审计(重构拆分) | r16b.1 |
| mid_a55_inner | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a55_inner 的内部中间列，拆表后列名 mid_a55_inner） |  | 0 | Y | NaN=暖机不足 | uf_mid_a55_inner | 已审计(重构拆分) | r16b.1 |
| mid_a90d26ef | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a90d26ef 的内部中间列，拆表后列名 mid_a90d26ef） |  | 0 | Y | NaN=暖机不足 | uf_mid_a90d26ef | 已审计(重构拆分) | r16b.1 |
| mid_b3a9f9f9 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_b3a9f9f9 的内部中间列，拆表后列名 mid_b3a9f9f9） |  | 0 | Y | NaN=暖机不足 | uf_mid_b3a9f9f9 | 已审计(重构拆分) | r16b.1 |
| mid_cd82e698 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_cd82e698 的内部中间列，拆表后列名 mid_cd82e698） |  | 0 | Y | NaN=暖机不足 | uf_mid_cd82e698 | 已审计(重构拆分) | r16b.1 |
| mid_db2e1336 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_db2e1336 的内部中间列，拆表后列名 mid_db2e1336） |  | 0 | Y | NaN=暖机不足 | uf_mid_db2e1336 | 已审计(重构拆分) | r16b.1 |
| mid_dbm_69 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_dbm_69 的内部中间列，拆表后列名 mid_dbm_69） |  | 0 | Y | NaN=暖机不足 | uf_mid_dbm_69 | 已审计(重构拆分) | r16b.1 |
| mid_din_69 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_din_69 的内部中间列，拆表后列名 mid_din_69） |  | 0 | Y | NaN=暖机不足 | uf_mid_din_69 | 已审计(重构拆分) | r16b.1 |
| mid_dtm_69 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_dtm_69 的内部中间列，拆表后列名 mid_dtm_69） |  | 0 | Y | NaN=暖机不足 | uf_mid_dtm_69 | 已审计(重构拆分) | r16b.1 |
| mid_efee085a | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_efee085a 的内部中间列，拆表后列名 mid_efee085a） |  | 0 | Y | NaN=暖机不足 | uf_mid_efee085a | 已审计(重构拆分) | r16b.1 |
| mid_fec9eed5 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_fec9eed5 的内部中间列，拆表后列名 mid_fec9eed5） |  | 0 | Y | NaN=暖机不足 | uf_mid_fec9eed5 | 已审计(重构拆分) | r16b.1 |
| mid_quan_bp_corr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_bp_corr 的内部中间列，拆表后列名 mid_quan_bp_corr） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_bp_corr | 已审计(重构拆分) | r16b.1 |
| mid_quan_go_gapma | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_go_gapma 的内部中间列，拆表后列名 mid_quan_go_gapma） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_go_gapma | 已审计(重构拆分) | r16b.1 |
| mid_quan_hfpv_corr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_hfpv_corr 的内部中间列，拆表后列名 mid_quan_hfpv_corr） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_hfpv_corr | 已审计(重构拆分) | r16b.1 |
| mid_quan_lvlh2_sig | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_lvlh2_sig 的内部中间列，拆表后列名 mid_quan_lvlh2_sig） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_lvlh2_sig | 已审计(重构拆分) | r16b.1 |
| mid_quan_qgpt_rvdl | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_qgpt_rvdl 的内部中间列，拆表后列名 mid_quan_qgpt_rvdl） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_qgpt_rvdl | 已审计(重构拆分) | r16b.1 |
| mid_quan_str_ratio | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_quan_str_ratio 的内部中间列，拆表后列名 mid_quan_str_ratio） |  | 0 | Y | NaN=暖机不足 | uf_mid_quan_str_ratio | 已审计(重构拆分) | r16b.1 |
| mid_sequ_hh60 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sequ_hh60 的内部中间列，拆表后列名 mid_sequ_hh60） |  | 0 | Y | NaN=暖机不足 | uf_mid_sequ_hh60 | 已审计(重构拆分) | r16b.1 |
| mid_sequ_r120 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sequ_r120 的内部中间列，拆表后列名 mid_sequ_r120） |  | 0 | Y | NaN=暖机不足 | uf_mid_sequ_r120 | 已审计(重构拆分) | r16b.1 |
| mid_sequ_r60 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sequ_r60 的内部中间列，拆表后列名 mid_sequ_r60） |  | 0 | Y | NaN=暖机不足 | uf_mid_sequ_r60 | 已审计(重构拆分) | r16b.1 |
| mid_tr14 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_tr14 的内部中间列，拆表后列名 mid_tr14） |  | 0 | Y | NaN=暖机不足 | uf_mid_tr14 | 已审计(重构拆分) | r16b.1 |
| mid_rb_mr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_rb_mr 的内部中间列，拆表后列名 mid_rb_mr） |  | 0 | Y | NaN=暖机不足 | uf_mid_rb_mr | 已审计(重构拆分) | r16b.1 |
| mid_a5_r1 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a5_r1 的内部中间列，拆表后列名 mid_a5_r1） |  | 0 | Y | NaN=暖机不足 | uf_mid_a5_r1 | 已审计(重构拆分) | r16b.1 |
| mid_conda_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_conda_55 的内部中间列，拆表后列名 mid_conda_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_conda_55 | 已审计(重构拆分) | r16b.1 |
| mid_condb_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_condb_55 的内部中间列，拆表后列名 mid_condb_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_condb_55 | 已审计(重构拆分) | r16b.1 |
| mid_var1_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var1_55 的内部中间列，拆表后列名 mid_var1_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_var1_55 | 已审计(重构拆分) | r16b.1 |
| mid_var2_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var2_55 的内部中间列，拆表后列名 mid_var2_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_var2_55 | 已审计(重构拆分) | r16b.1 |
| mid_var3_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var3_55 的内部中间列，拆表后列名 mid_var3_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_var3_55 | 已审计(重构拆分) | r16b.1 |
| mid_98_cond | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_98_cond 的内部中间列，拆表后列名 mid_98_cond） |  | 0 | Y | NaN=暖机不足 | uf_mid_98_cond | 已审计(重构拆分) | r16b.1 |
| mid_114_den | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_114_den 的内部中间列，拆表后列名 mid_114_den） |  | 0 | Y | NaN=暖机不足 | uf_mid_114_den | 已审计(重构拆分) | r16b.1 |
| mid_conda_137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_conda_137 的内部中间列，拆表后列名 mid_conda_137） |  | 0 | Y | NaN=暖机不足 | uf_mid_conda_137 | 已审计(重构拆分) | r16b.1 |
| mid_condb_137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_condb_137 的内部中间列，拆表后列名 mid_condb_137） |  | 0 | Y | NaN=暖机不足 | uf_mid_condb_137 | 已审计(重构拆分) | r16b.1 |
| mid_var1_137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var1_137 的内部中间列，拆表后列名 mid_var1_137） |  | 0 | Y | NaN=暖机不足 | uf_mid_var1_137 | 已审计(重构拆分) | r16b.1 |
| mid_var2_137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var2_137 的内部中间列，拆表后列名 mid_var2_137） |  | 0 | Y | NaN=暖机不足 | uf_mid_var2_137 | 已审计(重构拆分) | r16b.1 |
| mid_var3_137 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_var3_137 的内部中间列，拆表后列名 mid_var3_137） |  | 0 | Y | NaN=暖机不足 | uf_mid_var3_137 | 已审计(重构拆分) | r16b.1 |
| mid_154_a | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_154_a 的内部中间列，拆表后列名 mid_154_a） |  | 0 | Y | NaN=暖机不足 | uf_mid_154_a | 已审计(重构拆分) | r16b.1 |
| mid_154_c | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_154_c 的内部中间列，拆表后列名 mid_154_c） |  | 0 | Y | NaN=暖机不足 | uf_mid_154_c | 已审计(重构拆分) | r16b.1 |
| mid_157_lhs | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_157_lhs 的内部中间列，拆表后列名 mid_157_lhs） |  | 0 | Y | NaN=暖机不足 | uf_mid_157_lhs | 已审计(重构拆分) | r16b.1 |
| mid_163_inner | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_163_inner 的内部中间列，拆表后列名 mid_163_inner） |  | 0 | Y | NaN=暖机不足 | uf_mid_163_inner | 已审计(重构拆分) | r16b.1 |
| mid_sq_190 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_sq_190 的内部中间列，拆表后列名 mid_sq_190） |  | 0 | Y | NaN=暖机不足 | uf_mid_sq_190 | 已审计(重构拆分) | r16b.1 |
| mid_002_corr | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_002_corr 的内部中间列，拆表后列名 mid_002_corr） |  | 0 | Y | NaN=暖机不足 | uf_mid_002_corr | 已审计(重构拆分) | r16b.1 |
| mid_042_den | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_042_den 的内部中间列，拆表后列名 mid_042_den） |  | 0 | Y | NaN=暖机不足 | uf_mid_042_den | 已审计(重构拆分) | r16b.1 |
| mid_042_num | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_042_num 的内部中间列，拆表后列名 mid_042_num） |  | 0 | Y | NaN=暖机不足 | uf_mid_042_num | 已审计(重构拆分) | r16b.1 |
| mid_a55_ri | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_a55_ri 的内部中间列，拆表后列名 mid_a55_ri） |  | 0 | Y | NaN=暖机不足 | uf_mid_a55_ri | 已审计(重构拆分) | r16b.1 |
| mid_denom_55 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_denom_55 的内部中间列，拆表后列名 mid_denom_55） |  | 0 | Y | NaN=暖机不足 | uf_mid_denom_55 | 已审计(重构拆分) | r16b.1 |
| mid_corr_wv5 | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_corr_wv5 的内部中间列，拆表后列名 mid_corr_wv5） |  | 0 | Y | NaN=暖机不足 | uf_mid_corr_wv5 | 已审计(重构拆分) | r16b.1 |
| mid_181_bcent | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_181_bcent 的内部中间列，拆表后列名 mid_181_bcent） |  | 0 | Y | NaN=暖机不足 | uf_mid_181_bcent | 已审计(重构拆分) | r16b.1 |
| mid_042_div | Float64 | 无量纲 | - | L4 | 中间量列（原 uf_mid_042_div 的内部中间列，拆表后列名 mid_042_div） |  | 0 | Y | NaN=暖机不足 | uf_mid_042_div | 已审计(重构拆分) | r16b.1 |

## financials_balance_sheet

layer=`L2 财务` · frequency=1q+event · dedup_key=symbol,period_end,announce_date · pit=announce_date(真实披露日) · adjust_basis=- · missing=去重后 288,445 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 财务 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| period_end | String | - | - | L2 财务 | 报告期（YYYY-MM-DD，String） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| report_date | String | - | - | L2 财务 | 披露日（源站 report_date，String） |  | 0 | Y |  | announce_date | 已审计 | r16b.1 |
| total_assets | Float64 | 元 | - | L2 财务 | 总资产 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_current_assets | Float64 | 元 | - | L2 财务 | 流动资产合计 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_non_current_assets | Float64 | 元 | - | L2 财务 | 非流动资产合计 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| cash_and_equivalents | Float64 | 元 | - | L2 财务 | 现金及现金等价物 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| accounts_receivable | Float64 | 元 | - | L2 财务 | 应收账款 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_liabilities | Float64 | 元 | - | L2 财务 | 总负债 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_equity | Float64 | 元 | - | L2 财务 | 股东权益合计 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| announce_date | String | - | - | L2 财务 | 公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐） |  | 0 | Y |  | report_date | 已审计 | r16b.1 |

## financials_cash_flow

layer=`L2 财务` · frequency=1q+event · dedup_key=symbol,period_end,announce_date · pit=announce_date(真实披露日) · adjust_basis=- · missing=去重后 317,625 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 财务 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| period_end | String | - | - | L2 财务 | 报告期（YYYY-MM-DD，String） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| report_date | String | - | - | L2 财务 | 披露日（源站 report_date，String） |  | 0 | Y |  | announce_date | 已审计 | r16b.1 |
| net_operating_cash_flow | Float64 | 元 | - | L2 财务 | 经营活动现金流净额 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_investing_cash_flow | Float64 | 元 | - | L2 财务 | 投资活动现金流净额 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_financing_cash_flow | Float64 | 元 | - | L2 财务 | 筹资活动现金流净额 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| capex | Float64 | 元 | - | L2 财务 | 资本开支 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_cash_change | Float64 | 元 | - | L2 财务 | 现金及现金等价物净增加额 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| announce_date | String | - | - | L2 财务 | 公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐） |  | 0 | Y |  | report_date | 已审计 | r16b.1 |

## financials_income

layer=`L2 财务` · frequency=1q+event · dedup_key=symbol,period_end,announce_date · pit=announce_date(真实披露日) · adjust_basis=- · missing=去重后 357,256 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 财务 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| period_end | String | - | - | L2 财务 | 报告期（YYYY-MM-DD，String） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| report_date | String | - | - | L2 财务 | 披露日（源站 report_date，String） |  | 0 | Y |  | announce_date | 已审计 | r16b.1 |
| revenue | Float64 | 元 | - | L2 财务 | 营业收入 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| operating_cost | Float64 | 元 | - | L2 财务 | 营业成本 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| selling_expense | Float64 | 元 | - | L2 财务 | 销售费用 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| admin_expense | Float64 | 元 | - | L2 财务 | 管理费用 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| rd_expense | Float64 | 元 | - | L2 财务 | 研发费用 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| operating_profit | Float64 | 元 | - | L2 财务 | 营业利润 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| financial_expense | Float64 | 元 | - | L2 财务 | 财务费用 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_profit | Float64 | 元 | - | L2 财务 | 利润总额 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| income_tax | Float64 | 元 | - | L2 财务 | 所得税费用 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_income | Float64 | 元 | - | L2 财务 | 净利润 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_income_attributable | Float64 | 元 | - | L2 财务 | 归属于母公司股东的净利润 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| basic_eps | Float64 | 元 | - | L2 财务 | 基本每股收益（元） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| announce_date | String | - | - | L2 财务 | 公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐） |  | 0 | Y |  | report_date | 已审计 | r16b.1 |

## financials_metrics

layer=`L2 财务` · frequency=1q+event · dedup_key=symbol,period_end,announce_date · pit=announce_date(真实披露日) · adjust_basis=- · missing=按 (symbol, period_end, announce_date) 去重后 267,679 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 财务 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| period_end | String | - | - | L2 财务 | 报告期（YYYY-MM-DD，String） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| report_date | String | - | - | L2 财务 | 披露日（源站 report_date，String） |  | 0 | Y |  | announce_date | 已审计 | r16b.1 |
| roe | Float64 | % | - | L2 财务 | 净资产收益率 ROE（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| roa | Float64 | % | - | L2 财务 | 总资产收益率 ROA（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| gross_margin | Float64 | % | - | L2 财务 | 毛利率（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_margin | Float64 | % | - | L2 财务 | 净利率（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| debt_to_asset_ratio | Float64 | % | - | L2 财务 | 资产负债率（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| revenue_yoy | Float64 | % | - | L2 财务 | 营业收入同比增速（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| net_income_yoy | Float64 | % | - | L2 财务 | 归母净利润同比增速（%） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| operating_cash_to_revenue | Null | - | - | L2 财务 | 经营活动现金流 / 营业收入 |  | 0 | Y |  |  | 已审计（全空列，不可用） | r16b.1 |
| current_ratio | Float64 | - | - | L2 财务 | 流动比率 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| quick_ratio | Float64 | - | - | L2 财务 | 速动比率 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| basic_eps | Float64 | 元 | - | L2 财务 | 基本每股收益（元） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| bps | Float64 | 元 | - | L2 财务 | 每股净资产（元） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| announce_date | String | - | - | L2 财务 | 公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐） |  | 0 | Y |  | report_date | 已审计 | r16b.1 |

## financials_shares

layer=`L2 财务` · frequency=1q+event · dedup_key=symbol,period_end,announce_date · pit=period_end(近似，非真实披露日) · adjust_basis=- · missing=299,764 行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 财务 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| period_end | String | - | - | L2 财务 | 报告期（YYYY-MM-DD，String） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| float_shares | Float64 | 万股 | - | L2 财务 | 流通股本（万股；×1e4 = 股） |  | 0 | Y |  | float_shares_wan | 已审计 | r16b.1 |
| announce_date | String | - | - | L2 财务 | 公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐） |  | 0 | Y |  | report_date | 已审计 | r16b.1 |

## instruments

layer=`L0 维表` · frequency=静态维表（日更） · dedup_key=symbol · pit=n/a · adjust_basis=- · missing=5931 行；limit_up/limit_down 全空（设计）

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L0 维表 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| name | String | - | - | L0 维表 | 证券简称 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| code | String | - | - | L0 维表 | 6 位证券代码（无后缀） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| exchange | String | - | - | L0 维表 | 交易所（SZ/SH/BJ） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| region | String | - | - | L0 维表 | 地区 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| type | String | - | - | L0 维表 | 证券类型（stock / etf / index） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| listing_date | String | - | - | L0 维表 | 上市日期（字符串） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| total_shares | Float64 | 股 | - | L0 维表 | 总股本（股） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| float_shares | Float64 | 股 | - | L0 维表 | 流通股本（股） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| tick_size | Float64 | 元 | - | L0 维表 | 最小变动价位 |  | 0 | Y |  |  | 已审计 | r16b.1 |
| limit_up | Null | 元 | - | L0 维表 | 涨停价（设计上该列为空，由 pipeline 理论价降级推算） |  | 0 | Y | 100% 空（设计如此） |  | 已审计（全空列，不可用） | r16b.1 |
| limit_down | Null | 元 | - | L0 维表 | 跌停价（同 limit_up，空列） |  | 0 | Y | 100% 空（设计如此） |  | 已审计（全空列，不可用） | r16b.1 |
| as_of | Date | - | - | L0 维表 | 维表快照日期 |  | 0 | Y |  |  | 已审计 | r16b.1 |

## kline_daily

layer=`L1` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=复权价（ex_factor） · missing=停牌=无行；该日不在 PIT 宇宙=无行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L1 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L1 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L1 | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L1 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| quote_ts | Int64 | epoch | - | L1 | 行情快照时间戳（源站报价时间；停牌/无快照为 null） |  | 0 | Y | 大量 null；部分分区缺该列（schema 漂移） | std_quote_ts | 有已知缺口 | r16b.1 |

## kline_daily_enriched

layer=`L2` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=复权价 + raw_* 原始价并存 · missing=停牌=无行；quote_ts 多为 null

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L2 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L2 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L2 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L2 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L2 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L2 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L2 | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L2 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| raw_close | Float64 | 元 | 未复权 | L2 | 未复权收盘价（源站原始价） |  | 0 | Y |  | std_raw_close | 已审计 | r16b.1 |
| raw_high | Float64 | 元 | 未复权 | L2 | 未复权最高价 |  | 0 | Y |  | std_raw_high | 已审计 | r16b.1 |
| raw_low | Float64 | 元 | 未复权 | L2 | 未复权最低价 |  | 0 | Y |  | std_raw_low | 已审计 | r16b.1 |
| turnover_rate | Float64 | % | - | L2 | 换手率（百分比；5.0=5%） | volume(股) / float_shares(股) * 100（float_shares 由 financials_shares 万股×1e4 按 announce_date 因果对齐） | 0 | Y |  | std_turnover_rate | 已审计 | r16b.1 |
| consecutive_limit_ups | UInt32 | 天 | - | L2 | 连续涨停天数（0=非涨停） |  | 0 | Y |  | std_consecutive_limit_ups | 已审计 | r16b.1 |
| consecutive_limit_downs | UInt32 | 天 | - | L2 | 连续跌停天数（0=非跌停） |  | 0 | Y |  | std_consecutive_limit_downs | 已审计 | r16b.1 |
| quote_ts | Int64 | epoch | - | L2 | 行情快照时间戳（源站报价时间；停牌/无快照为 null） |  | 0 | Y | 大量 null；部分分区缺该列（schema 漂移） | std_quote_ts | 已审计（全空列，不可用） | r16b.1 |

## kline_daily_raw

layer=`L0` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=未复权（源站原样） · missing=缺失日期=未同步（12-15~12-18 缺）

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| ts_code | String | - | - | L0 | 源站证券代码（tushare ts_code 原串，L0 原样保留） |  | 0 | Y |  | symbol | 已审计 | r16b.1 |
| trade_date | Date | - | - | L0 | 源站交易日（L0 原样保留） |  | 0 | Y |  | date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L0 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L0 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L0 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L0 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| pre_close | Float64 | 元 | 未复权 | L0 | 前收盘价（源站原始） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| change | Float64 | 元 | 未复权 | L0 | 涨跌额（源站原始 = close - pre_close） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| pct_chg | Float64 | % | 未复权 | L0 | 涨跌幅（源站原始，百分数） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| vol | Float64 | 手 | 未复权 | L0 | 成交量（源站原始单位：手） |  | 0 | Y |  |  | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L0 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |

## kline_etf_daily

layer=`L1(ETF)` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=复权价 · missing=仅 2025-08-04 起 335 个分区

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L1(ETF) | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L1(ETF) | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(ETF) | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(ETF) | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(ETF) | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(ETF) | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L1(ETF) | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L1(ETF) | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |

## kline_index_daily

layer=`L1(指数)` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=复权价 · missing=仅 2025-08-04 起 335 个分区

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L1(指数) | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L1(指数) | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(指数) | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(指数) | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(指数) | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L1(指数) | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L1(指数) | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L1(指数) | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| quote_ts | Int64 | epoch | - | L1(指数) | 行情快照时间戳（源站报价时间；停牌/无快照为 null） |  | 0 | Y | 大量 null；部分分区缺该列（schema 漂移） | std_quote_ts | 有已知缺口 | r16b.1 |

## yearly

layer=`L3` · frequency=1d · dedup_key=symbol,date · pit=n/a · adjust_basis=同 enriched + mkt_ret_1d · missing=按 PIT 宇宙过滤；停牌=无行

| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |
|---|---|---|---|---|---|---|---:|---|---|---|---|---|
| symbol | String | - | - | L3 | 标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ） |  | 0 | Y | 不在面板=该日不在 PIT 宇宙 | ts_code,股票代码 | 已审计 | r16b.1 |
| date | Date | - | - | L3 | 交易日（YYYY-MM-DD，Date 类型） |  | 0 | Y |  | trade_date | 已审计 | r16b.1 |
| open | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L3 | 开盘价（复权） |  | 0 | Y |  | std_open | 已审计 | r16b.1 |
| high | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L3 | 最高价（复权） |  | 0 | Y |  | std_high | 已审计 | r16b.1 |
| low | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L3 | 最低价（复权） |  | 0 | Y |  | std_low | 已审计 | r16b.1 |
| close | Float64 | 元 | 复权价（raw × ex_factor；ex_factor 为除权日归一前复权） | L3 | 收盘价（复权） |  | 0 | Y |  | std_close | 已审计 | r16b.1 |
| volume | Float64 | 股 | - | L3 | 成交量（股） |  | 0 | Y |  | std_volume | 已审计 | r16b.1 |
| amount | Float64 | 元 | - | L3 | 成交额（元） |  | 0 | Y |  | std_amount | 已审计 | r16b.1 |
| raw_close | Float64 | 元 | 未复权 | L3 | 未复权收盘价（源站原始价） |  | 0 | Y |  | std_raw_close | 已审计 | r16b.1 |
| raw_high | Float64 | 元 | 未复权 | L3 | 未复权最高价 |  | 0 | Y |  | std_raw_high | 已审计 | r16b.1 |
| raw_low | Float64 | 元 | 未复权 | L3 | 未复权最低价 |  | 0 | Y |  | std_raw_low | 已审计 | r16b.1 |
| turnover_rate | Float64 | % | - | L3 | 换手率（百分比；5.0=5%） | volume(股) / float_shares(股) * 100（float_shares 由 financials_shares 万股×1e4 按 announce_date 因果对齐） | 0 | Y |  | std_turnover_rate | 已审计 | r16b.1 |
| consecutive_limit_ups | UInt32 | 天 | - | L3 | 连续涨停天数（0=非涨停） |  | 0 | Y |  | std_consecutive_limit_ups | 已审计 | r16b.1 |
| consecutive_limit_downs | UInt32 | 天 | - | L3 | 连续跌停天数（0=非跌停） |  | 0 | Y |  | std_consecutive_limit_downs | 已审计 | r16b.1 |
| quote_ts | Int64 | epoch | - | L3 | 行情快照时间戳（源站报价时间；停牌/无快照为 null） |  | 0 | Y | 大量 null；部分分区缺该列（schema 漂移） | std_quote_ts | 已审计（全空列，不可用） | r16b.1 |
| mkt_ret_1d | Float64 | 比例 | - | L3 | 全市场等权均价日收益（按 date 截面均价后 shift(1)） | mean(close over date) / shift(1) - 1 | 1 | Y |  | std_mkt_ret_1d | 已审计 | r16b.1 |
