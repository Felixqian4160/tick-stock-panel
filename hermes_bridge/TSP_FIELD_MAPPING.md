# 《TSP 字段映射表》（冻结）

生成时间：2026-12-31T10:02:53+08:00  
来源：`registry/field_definitions.json`（schema `hermes_bridge.field_definitions.v1`，24 表 / 1411 字段）  
时区：**Asia/Shanghai**

映射状态：verified **83** / pending 19 / blocked 271

> 状态只有三档，**不凭名字猜**：verified 表示源字段名与实际 dtype/单位对得上；pending 表示有候选但缺验证样本；blocked 表示语义不明或源字段缺失。

## 未映射 / 阻塞字段清单

| 表 | TSP 字段 | 原因 | 状态 |
|---|---|---|---|
| `adj_factor` | `adj_factor` | 源层字段但无别名记录，需人工确认源站列名 | blocked |
| `adj_factor` | `dividend` | 源层字段但无别名记录，需人工确认源站列名 | blocked |
| `adj_factor` | `bonus` | 源层字段但无别名记录，需人工确认源站列名 | blocked |
| `adj_factor` | `allot` | 源层字段但无别名记录，需人工确认源站列名 | blocked |
| `adj_factor` | `allot_price` | 源层字段但无别名记录，需人工确认源站列名 | blocked |
| `adj_factor` | `prev_close` | 源层字段但无别名记录，需人工确认源站列名 | pending |
| `ext_data/dyn_ic_score` | `score` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/dyn_ic_score` | `code` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_gn_ths` | `股票代码` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_gn_ths` | `股票简称` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_gn_ths` | `所属概念` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_gn_ths` | `code` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_hy_ths` | `股票代码` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_hy_ths` | `股票简称` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_hy_ths` | `所属同花顺行业` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/ext_hy_ths` | `code` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `strategy` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `start` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `end` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `annual_return` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `max_drawdown` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `sharpe` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `n_trades` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `total_return` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `win_rate` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_backtest_runs` | `created_at` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `round` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `name` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_start` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_end` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_cagr` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_calmar` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_sharpe` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_mdd` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `oos_calmar_min` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `p_vs_base` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `p_vs_c20` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `p_value` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_candidates` | `p_field` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `factor` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `kind` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `window` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `ic_mean` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `rank_ic_mean` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `ic_ir` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `rank_ic_ir` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `ic_pos` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `cover_rate` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `n_dates` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `turnover_proxy` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `g1_ann` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `g3_ann` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `g5_ann` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `group_monotonic` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `ls_mean` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `ls_t` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `eval_version` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_eval` | `status` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `raw_close` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `raw_high` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `raw_low` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `consecutive_limit_ups` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `consecutive_limit_downs` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `prev_close` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_001` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_005` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_064` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_069` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_166` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_172` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_186` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_alph_alpha005_v2` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_137` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_154` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_163` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_190` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_055` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_090` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `uf_gtja_181` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| `ext_data/hb_factor_values` | `data_date` | 非源层且无 inputs / 无公式，语义不明 | blocked |
| … | 其余 210 条见 JSON | | |

## 逐字段映射

| 表 | 层 | 源字段 | TSP 字段 | dtype | 单位 | 频率 | 复权 | PIT | 空值率 | 状态 |
|---|---|---|---|---|---|---|---|---|---:|---|
| `adj_factor` | L1 辅表 | `symbol` | `symbol` | String | - | 1d（事件+日频） | - | n/a | 0.000 | verified |
| `adj_factor` | L1 辅表 | `trade_date` | `trade_date` | Date | - | 1d（事件+日频） | - | n/a | 0.000 | verified |
| `adj_factor` | L1 辅表 | `date` | `date` | Date | - | 1d（事件+日频） | - | n/a | 0.000 | verified |
| `adj_factor` | L1 辅表 | `adj_factor` | `adj_factor` | Float64 | - | 1d（事件+日频） | 源站累积因子（单调递增） | n/a | 0.000 | blocked |
| `adj_factor` | L1 辅表 | `adj_factor` | `ex_factor` | Float64 | - | 1d（事件+日频） | 逐事件因子（除权日归一重置为 1.0 | n/a | 0.000 | derived |
| `adj_factor` | L1 辅表 | `dividend` | `dividend` | Float64 | - | 1d（事件+日频） | - | n/a | 1.000 | blocked |
| `adj_factor` | L1 辅表 | `bonus` | `bonus` | Float64 | - | 1d（事件+日频） | - | n/a | 1.000 | blocked |
| `adj_factor` | L1 辅表 | `allot` | `allot` | Float64 | - | 1d（事件+日频） | - | n/a | 1.000 | blocked |
| `adj_factor` | L1 辅表 | `allot_price` | `allot_price` | Float64 | - | 1d（事件+日频） | - | n/a | 1.000 | blocked |
| `adj_factor` | L1 辅表 | `std_prev_close` | `prev_close` | Float64 | 元 | 1d（事件+日频） | 复权价（raw × ex_facto | n/a | 1.000 | pending |
| `ext_data/dyn_ic_score` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/dyn_ic_score` | L4 侧表 | `score` | `score` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/dyn_ic_score` | L4 侧表 | `code` | `code` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_gn_ths` | L4 侧表 | `股票代码` | `股票代码` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_gn_ths` | L4 侧表 | `股票简称` | `股票简称` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_gn_ths` | L4 侧表 | `所属概念` | `所属概念` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_gn_ths` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/ext_gn_ths` | L4 侧表 | `code` | `code` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_hy_ths` | L4 侧表 | `股票代码` | `股票代码` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_hy_ths` | L4 侧表 | `股票简称` | `股票简称` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_hy_ths` | L4 侧表 | `所属同花顺行业` | `所属同花顺行业` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/ext_hy_ths` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/ext_hy_ths` | L4 侧表 | `code` | `code` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_backtest_runs` | L4 侧表 | `strategy` | `strategy` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `start` | `start` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `end` | `end` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `annual_return` | `annual_return` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `max_drawdown` | `max_drawdown` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `sharpe` | `sharpe` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `n_trades` | `n_trades` | Int64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `total_return` | `total_return` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `win_rate` | `win_rate` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_backtest_runs` | L4 侧表 | `created_at` | `created_at` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_candidates` | L4 侧表 | `round` | `round` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `name` | `name` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_start` | `oos_start` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_end` | `oos_end` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_cagr` | `oos_cagr` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_calmar` | `oos_calmar` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_sharpe` | `oos_sharpe` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_mdd` | `oos_mdd` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `oos_calmar_min` | `oos_calmar_min` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `p_vs_base` | `p_vs_base` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `p_vs_c20` | `p_vs_c20` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `p_value` | `p_value` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_candidates` | L4 侧表 | `p_field` | `p_field` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_factor_eval` | L4 侧表 | `factor` | `factor` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `kind` | `kind` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `window` | `window` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `ic_mean` | `ic_mean` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `rank_ic_mean` | `rank_ic_mean` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `ic_ir` | `ic_ir` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `rank_ic_ir` | `rank_ic_ir` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `ic_pos` | `ic_pos` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `cover_rate` | `cover_rate` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `n_dates` | `n_dates` | Int64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `turnover_proxy` | `turnover_proxy` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `g1_ann` | `g1_ann` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `g3_ann` | `g3_ann` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `g5_ann` | `g5_ann` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `group_monotonic` | `group_monotonic` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `ls_mean` | `ls_mean` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `ls_t` | `ls_t` | Float64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `eval_version` | `eval_version` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_eval` | L4 侧表 | `status` | `status` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `open` | `open` | Float64 | 元 | 1d（按日分区） | 复权价（raw × ex_facto | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `high` | `high` | Float64 | 元 | 1d（按日分区） | 复权价（raw × ex_facto | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `low` | `low` | Float64 | 元 | 1d（按日分区） | 复权价（raw × ex_facto | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `close` | Float64 | 元 | 1d（按日分区） | 复权价（raw × ex_facto | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `volume` | Float64 | 股 | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `amount` | Float64 | 元 | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_factor_values` | L4 侧表 | `std_raw_close` | `raw_close` | Float64 | 元 | 1d（按日分区） | 未复权 | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `std_raw_high` | `raw_high` | Float64 | 元 | 1d（按日分区） | 未复权 | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `std_raw_low` | `raw_low` | Float64 | 元 | 1d（按日分区） | 未复权 | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `announce_date + float_shares + volume` | `turnover_rate` | Float64 | % | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `std_consecutive_limit_ups` | `consecutive_limit_ups` | Float64 | 天 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `std_consecutive_limit_downs` | `consecutive_limit_downs` | Float64 | 天 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `close + date` | `mkt_ret_1d` | Float64 | 比例 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `std_prev_close` | `prev_close` | Float64 | 元 | 1d（按日分区） | 复权价（raw × ex_facto | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `ma5` | `ma5` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma10` | `ma10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma20` | `ma20` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma30` | `ma30` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma60` | `ma60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema5` | `ema5` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema10` | `ema10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema20` | `ema20` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema30` | `ema30` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema60` | `ema60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_ma5` | `vol_ma5` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_ma10` | `vol_ma10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high_60d` | `high_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low_60d` | `low_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_dif` | `macd_dif` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `boll_upper` | `boll_upper` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `boll_lower` | `boll_lower` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_dea` | `macd_dea` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_hist` | `macd_hist` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `kdj_k` | `kdj_k` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `kdj_d` | `kdj_d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `kdj_j` | `kdj_j` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `atr_14` | `atr_14` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_ratio_5d` | `vol_ratio_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_5d` | `momentum_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_10d` | `momentum_10d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_20d` | `momentum_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_30d` | `momentum_30d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_60d` | `momentum_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct` | `change_pct` | Float64 | 比例 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_amount` | `change_amount` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amplitude` | `amplitude` | Float64 | 比例 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `annual_vol_20d` | `annual_vol_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `rsi_6` | `rsi_6` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `rsi_14` | `rsi_14` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `rsi_24` | `rsi_24` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + symbol` | `uf_acad_l_ami` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol` | `uf_acad_l_dtva` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol` | `uf_acad_l_dtvm` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + turnover_rate` | `uf_acad_l_size` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + turnover_rate` | `uf_acad_l_size3` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + turnover_rate` | `uf_acad_l_turna` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + turnover_rate` | `uf_acad_l_turnm` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol` | `uf_acad_l_vdtv` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_52w` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_m1` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_m11` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_m24` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_m3` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_m6` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_mchg` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_p_mdr` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_acad_p_season` | Int64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_acad_r_tv` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date + high + symbol + volume` | `uf_alph_alpha026_v2` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `open` | `uf_csr_open` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_volume` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low` | `uf_csr_low` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_alpha101_007` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_alpha101_009` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_alpha101_010` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_alpha101_012` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_csr_close` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high` | `uf_csr_high` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_alpha101_018` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct + close` | `uf_alpha101_019` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open` | `uf_alpha101_020` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + volume` | `uf_alpha101_021` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_alpha101_028` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_alpha101_030` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + volume` | `uf_alpha101_032` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct + close` | `uf_alpha101_034` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + open + volume` | `uf_alpha101_036` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_alpha101_037` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_alpha101_038` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct + close + volume` | `uf_alpha101_039` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_alpha101_045` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_alpha101_049` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_alpha101_051` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct + low + volume` | `uf_alpha101_052` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_alpha101_053` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open` | `uf_alpha101_054` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_alpha101_060` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_csr_adv15` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + volume` | `uf_alpha101_084` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_csr_adv30` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + volume` | `uf_alpha101_099` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_alpha_custom_kurt_filter` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_alpha_custom_zscore_5d` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_csr_adv40` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_csr_adv60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_mv15` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_mv40` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_mv50` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_mv60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_csr_mv80` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `change_pct` | `uf_csr_returns` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_csr_stochk` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + mkt_ret_1d + symbol` | `uf_gith_coskew60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_efficiency_ratio` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_gith_fractal_dimension` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_gith_hl_52w_disposition` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_idiovola_clmx` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_kurt21_returns` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_maxret_bcw` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_mom12m_jt` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open + symbol` | `uf_gith_overnight_intraday_spread` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gith_pvcorr_21` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + date + symbol` | `uf_gith_resmom_6m` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_skew21_lottery` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gith_winner_ratio` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja086` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_gtja095` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_002` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_gtja_003` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gtja_004` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + open` | `uf_gtja_006` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + volume` | `uf_gtja_008` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + volume` | `uf_gtja_009` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gtja_010` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_gtja_011` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + open + volume` | `uf_gtja_012` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_014` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + volume` | `uf_gtja_019` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + volume` | `uf_gtja_020` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + volume` | `uf_gtja_021` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_022` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gtja_023` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_024` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_025` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + volume` | `uf_gtja_026` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + symbol + volume` | `uf_gtja_027` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_029` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_031` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + volume` | `uf_gtja_033` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_034` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open + volume` | `uf_gtja_035` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_gtja_037` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high` | `uf_gtja_038` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + open + volume` | `uf_gtja_039` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gtja_040` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + volume` | `uf_gtja_041` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gtja_043` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + low + volume` | `uf_gtja_044` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + open + volume` | `uf_gtja_045` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_046` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_048` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low` | `uf_gtja_049` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_052` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gtja_053` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_gtja_054` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + volume` | `uf_gtja_056` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_gtja_059` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_gtja_060` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_065` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_066` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_067` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + volume` | `uf_gtja_068` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount` | `uf_gtja_070` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_071` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + volume` | `uf_gtja_073` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_076` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + volume` | `uf_gtja_077` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_078` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_079` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_080` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gtja_084` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_085` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + open + volume` | `uf_gtja_087` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + volume` | `uf_gtja_091` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + volume` | `uf_gtja_092` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low + open + symbol` | `uf_gtja_093` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_gtja_094` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_097` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_100` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_102` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_103` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_106` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_110` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_112` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_113` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_rank_pd114` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_gtja_117` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + open` | `uf_gtja_118` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gtja_122` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + volume` | `uf_gtja_123` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_rank_maxc30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_127` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_gtja_128` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_129` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_134` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open + volume` | `uf_gtja_136` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_rank_d2_142` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_rank_tsrc10_142` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_rank_tsrvrel_142` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_145` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `open + volume` | `uf_gtja_148` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_gtja_150` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_151` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_161` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_165` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_167` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_gtja_168` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_rank_r1_170` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high` | `uf_rank_r2_170` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_gtja_175` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_178` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_180` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_gtja_183` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + open` | `uf_gtja_187` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_189` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume` | `uf_gtja_191` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + date + symbol` | `uf_idio20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_kst` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `volume` | `uf_rank_dlogvol2` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_rank_ocratio` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_quan_amp_20d_std` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_quan_amp_ratio_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_quan_amp_skew_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + score + symbol` | `uf_quan_high_tight_flag_score` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + open + score + symbol + volume` | `uf_quan_limit_up_shakeout_score` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + ma20 + ma5 + symbol` | `uf_quan_ma5_ma20_diff` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_quan_money_flow_20d` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + symbol + volume` | `uf_quan_quantgpt_vwap_decay` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + open + symbol` | `uf_quan_std_lower_shadow` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + open + symbol` | `uf_quan_std_upper_shadow` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + symbol` | `uf_quan_turtle_breakout_20d` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + symbol` | `uf_quan_upper_shadow_ratio` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + ma20 + score + symbol + volume` | `uf_quan_vol_price_trend` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `symbol + vol_ma5 + volume` | `uf_quan_vol_ratio_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + symbol` | `uf_quan_williams_lower` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + symbol` | `uf_quan_williams_upper` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `open + volume` | `uf_rank_corr_ov10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open` | `uf_rank_olhc` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low` | `uf_rank_pos12` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol + volume` | `uf_sequ_seq_v2_htf` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + open + symbol + volume` | `uf_sequ_seq_v2_limitup_shakeout` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + symbol` | `uf_sequ_seq_v2_turtle` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + ma20 + ma60 + symbol` | `uf_sequ_seq_v2_uptrend_limitdown` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_talib_ad` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_talib_adosc` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_adx` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_adxr` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_atr_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_atr_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_atr_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_atr_7` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + volume` | `uf_talib_avgprice` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_lower_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_lower_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_lower_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_upper_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_upper_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_bbands_upper_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_beta` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + volume` | `uf_talib_bop` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_cmo` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_cmo_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_cmo_20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_cmo_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_cmo_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_correl` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_covar` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_dema` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_dx` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_ema_144` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_ema_34` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_angle` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_intercept` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_slope` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_slope_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_slope_20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_slope_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_linearreg_slope_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_max` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + symbol` | `uf_talib_max_10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + symbol` | `uf_talib_max_30` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_talib_mfi_21` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_talib_mfi_40` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_talib_mfi_7` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_midpoint` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_min` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low + symbol` | `uf_talib_min_10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low + symbol` | `uf_talib_min_30` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_minus_di` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_minus_dm` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_mom` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_mom_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_natr_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_natr_20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_natr_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_plus_di` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_plus_dm` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_ppo` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_roc_120` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_rsi_21` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_rsi_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_stddev_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_stddev_120` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_stddev_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_stoch_d` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_stoch_k` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_t3` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_tema` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_trima` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_trix` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_trix_20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_trix_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_trix_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_tsf` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_ultosc` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_var` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_willr` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_willr_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_willr_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_talib_willr_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_wma_30` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_wma_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_talib_wma_60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + symbol` | `uf_zb_asi_asi` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + symbol` | `uf_zb_asi_asit` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_atr10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_atr20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_bias6_b1` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_bias6_b2` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_bias6_b3` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + open + symbol` | `uf_zb_brar_ar_ar` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_brar_ar_br` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_cci14` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_cci20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_cr20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_dfma_dif` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_dfma_difma` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_dmi_pdi_adx` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_dmi_pdi_adxr` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_dpo20_dpo` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_dpo20_madpo` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ema100` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ema200` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ema50` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + symbol` | `uf_zb_emv14_emv` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + high + low + symbol` | `uf_zb_emv14_maemv` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + symbol` | `uf_zb_hhv20` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + symbol` | `uf_zb_hhv60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_kdj_k_d` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_kdj_k_j` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_kdj_k_k` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + ma20 + symbol` | `uf_zb_ktn_up_down` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + ma20 + symbol` | `uf_zb_ktn_up_up` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low + symbol` | `uf_zb_llv20` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `low + symbol` | `uf_zb_llv60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ma120` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ma250` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_zb_mass_mamass` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_zb_mass_mass` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol + volume` | `uf_zb_mfi14` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_mtm12_mtm` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_mtm12_mtmma` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_zb_obv` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_psy12_psyma` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_psy24_psy` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_psy24_psyma` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ref_c_1` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ref_c_10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ref_c_20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_ref_c_5` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_roc12_maroc` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_roc12_roc` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_rsi12` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_rsi36` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_sma20_1` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_sma60_1` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_std20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_std60` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + symbol` | `uf_zb_taq_up_mid` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_trix_trix` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_trix_trma` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_zb_vr26` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol + volume` | `uf_zb_vr40` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_wma10` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_wma20` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + symbol` | `uf_zb_wr10_wr` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_xsii_x2` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + symbol` | `uf_zb_xsii_x3` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amihud_20d` | `amihud_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount_mean_20d` | `amount_mean_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount_ratio_5d` | `amount_ratio_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amplitude_trend_20_60` | `amplitude_trend_20_60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `atr_pct` | `atr_pct` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `boll_position` | `boll_position` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `boll_width` | `boll_width` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close_position` | `close_position` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `distance_from_low_60d` | `distance_from_low_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `distance_to_high_240d` | `distance_to_high_240d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `distance_to_high_60d` | `distance_to_high_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `downside_vol_20d` | `downside_vol_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema10_bias` | `ema10_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema20_bias` | `ema20_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema30_bias` | `ema30_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema5_bias` | `ema5_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ema60_bias` | `ema60_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `gap_return` | `gap_return` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `intraday_ret_20d` | `intraday_ret_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `intraday_return` | `intraday_return` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `kdj_kd_diff` | `kdj_kd_diff` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `limit_up_count_20d` | `limit_up_count_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `limit_up_count_60d` | `limit_up_count_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `log_amount` | `log_amount` | Float64 | log(元) | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `log_float_mv` | `log_float_mv` | Float64 | log(元) | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma10_bias` | `ma10_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma20_bias` | `ma20_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma30_bias` | `ma30_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma5_bias` | `ma5_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ma60_bias` | `ma60_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_dea_pct` | `macd_dea_pct` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_dif_pct` | `macd_dif_pct` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `macd_hist_pct` | `macd_hist_pct` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `max_ret_20d` | `max_ret_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `mom_accel_20_60` | `mom_accel_20_60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `momentum_120d` | `momentum_120d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `obv_trend_20d` | `obv_trend_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `overnight_ret_20d` | `overnight_ret_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `position_240d` | `position_240d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `ret_skew_20d` | `ret_skew_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `rsi_14_delta_5d` | `rsi_14_delta_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `turnover_mean_20d` | `turnover_mean_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `turnover_ratio_5d` | `turnover_ratio_5d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `turnover_std_20d` | `turnover_std_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `turnover_z_60d` | `turnover_z_60d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vwap_bias` | `vwap_bias` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `up_days_20d` | `up_days_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_price_corr_20d` | `vol_price_corr_20d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_ratio_10d` | `vol_ratio_10d` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_regime_5_60` | `vol_regime_5_60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_trend_5_10` | `vol_trend_5_10` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `vol_trend_5_60` | `vol_trend_5_60` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_alph_alpha052_v2` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `symbol + uf_csr_open + uf_csr_volume` | `uf_alpha101_003` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_low` | `uf_alpha101_004` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open + vwap_bias` | `uf_alpha101_005` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume + vwap_bias` | `uf_alpha101_011` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_close + uf_csr_volume` | `uf_alpha101_013` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_high + uf_csr_volume` | `uf_alpha101_016` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_alpha101_022` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + change_pct + close + high + vwap_bias` | `uf_alpha101_025` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + vwap_bias` | `uf_csr_vwap` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high` | `uf_alpha101_040` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + vwap_bias` | `uf_alpha101_041` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + uf_csr_volume` | `uf_alpha101_044` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + vwap_bias` | `uf_alpha101_061` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + high + low + open + vwap_bias` | `uf_alpha101_062` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + high + low + open + vwap_bias` | `uf_alpha101_064` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + open + vwap_bias` | `uf_alpha101_065` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + uf_csr_adv15 + uf_csr_high` | `uf_alpha101_068` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + high + low + volume + vwap_bias` | `uf_alpha101_072` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + open + vwap_bias` | `uf_alpha101_073` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + vwap_bias` | `uf_rank_hvw` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + uf_csr_low + volume + vwap_bias` | `uf_alpha101_075` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + high + low + vwap_bias` | `uf_alpha101_077` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + volume + vwap_bias` | `uf_alpha101_083` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + vwap_bias` | `uf_alpha101_086` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + high + low + open + uf_csr_adv30 + uf_csr_low` | `uf_alpha101_092` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA-1` | `uf_gtja_001` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA-5` | `uf_gtja_005` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_high + uf_csr_volume` | `uf_rank_corr_hv3` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + volume` | `uf_gtja_061` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high` | `uf_gtja_062` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA-64` | `uf_gtja_064` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_069 开盘动量差` | `uf_gtja_069` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + low + volume` | `uf_gtja_074` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume` | `uf_gtja_101` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + uf_csr_mv15 + uf_csr_open + volume + vwap_bias` | `uf_gtja_119` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + uf_rank_maxc30 + vwap_bias` | `uf_gtja_124` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + volume + vwap_bias` | `uf_gtja_125` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + low + volume + vwap_bias` | `uf_gtja_138` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + uf_csr_close + uf_csr_high + uf_csr_low + uf_csr_open + volume` | `uf_gtja_140` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_high + uf_csr_mv15` | `uf_gtja_141` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_rank_d2_142 + uf_rank_tsrc10_142 + uf_rank_tsrvrel_142` | `uf_gtja_142` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_144` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + vwap_bias` | `uf_gtja_156` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_159` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_166 收益动量偏度` | `uf_gtja_166` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `close + vwap_bias` | `uf_rank_r3_170` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_172 波动方向不对称` | `uf_gtja_172` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_stochk + uf_csr_volume` | `uf_gtja_176` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + uf_csr_low + uf_csr_mv50 + volume + vwap_bias` | `uf_gtja_179` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_186 波动方向平滑` | `uf_gtja_186` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_kst` | `uf_kst_signal` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_buy_pressure` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_gap_overnight` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_hf_pv_corr_21` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_lvlh2_alpha21` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_quantgpt_ret_vol_mom` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `date` | `uf_quan_salience_str` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + date` | `uf_sequ_seq_v2_rps_breakout` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `symbol` | `uf_acad_r_beta` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `A2-alpha005_v2 (修复)` | `uf_alph_alpha005_v2` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_volume + uf_csr_vwap` | `uf_alpha101_027` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `amount + close + uf_csr_volume + uf_rank_hvw` | `uf_alpha101_074` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_volume + uf_csr_vwap` | `uf_rank_corr_vv5` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_rank_corr_hv3` | `uf_gtja_032` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_volume + uf_csr_vwap` | `uf_rank_corr_vv6` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_gtja_075` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_098` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_csr_volume + uf_rank_pd114` | `uf_gtja_114` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `high + low + uf_csr_volume + uf_csr_vwap + volume` | `uf_gtja_130` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_137 波动加速TR` | `uf_gtja_137` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_154 价量比较信号` | `uf_gtja_154` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `close` | `uf_gtja_157` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_163 负收益量价排名` | `uf_gtja_163` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `high + uf_rank_r1_170 + uf_rank_r2_170 + uf_rank_r3_170 + volume` | `uf_gtja_170` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `close + open` | `uf_gtja_182` | Float64 | 无量纲 | 1d（按日分区） | 复权价（同列 close） | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_190 动量偏离对数比` | `uf_gtja_190` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_kst + uf_kst_signal` | `uf_kst_hist` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_kst + uf_kst_signal` | `uf_kst_state` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_rank_corr_vv5` | `uf_gtja016` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `uf_rank_corr_vv6` | `uf_gtja_036` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_055 波动加速TR20` | `uf_gtja_055` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_090 负量价相关排名` | `uf_gtja_090` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `GTJA_181 市场条件偏度` | `uf_gtja_181` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_factor_values` | L4 侧表 | `pb_latest` | `pb_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `roe_latest` | `roe_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `gross_margin_latest` | `gross_margin_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `net_margin_latest` | `net_margin_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `revenue_yoy_latest` | `revenue_yoy_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `net_income_yoy_latest` | `net_income_yoy_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `debt_ratio_latest` | `debt_ratio_latest` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `pb_latest` | `uf_acad_v_bm` | Float64 | 无量纲 | 1d（按日分区） | - | n/a | - | derived |
| `ext_data/hb_factor_values` | L4 侧表 | `data_date` | `data_date` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `symbol` | `symbol` | String | - | 1d（按日分区） | - | n/a | - | verified |
| `ext_data/hb_progress` | L4 侧表 | `section` | `section` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `seq` | `seq` | Int64 | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `title` | `title` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `value` | `value` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `status` | `status` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `detail` | `detail` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `ext_data/hb_progress` | L4 侧表 | `source` | `source` | String | - | 1d（按日分区） | - | n/a | - | blocked |
| `factor_values` | L4 | `symbol` | `symbol` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `factor_values` | L4 | `date` | `date` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `factor_values` | L4 | `open` | `open` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `factor_values` | L4 | `high` | `high` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `factor_values` | L4 | `low` | `low` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `factor_values` | L4 | `close` | `close` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `factor_values` | L4 | `volume` | `volume` | 未读到 | 股 | 1d | - | n/a | 0.000 | verified |
| `factor_values` | L4 | `amount` | `amount` | 未读到 | 元 | 1d | - | n/a | 0.000 | verified |
| `factor_values` | L4 | `std_raw_close` | `raw_close` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `factor_values` | L4 | `std_raw_high` | `raw_high` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `factor_values` | L4 | `std_raw_low` | `raw_low` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `factor_values` | L4 | `announce_date + float_shares + volume` | `turnover_rate` | 未读到 | % | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `std_consecutive_limit_ups` | `consecutive_limit_ups` | 未读到 | 天 | 1d | - | n/a | 0.000 | blocked |
| `factor_values` | L4 | `std_consecutive_limit_downs` | `consecutive_limit_downs` | 未读到 | 天 | 1d | - | n/a | 0.000 | blocked |
| `factor_values` | L4 | `std_quote_ts` | `quote_ts` | 未读到 | epoch | 1d | - | n/a | 1.000 | blocked |
| `factor_values` | L4 | `close + date` | `mkt_ret_1d` | 未读到 | 比例 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `std_prev_close` | `prev_close` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | blocked |
| `factor_values` | L4 | `ma5` | `ma5` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `ma10` | `ma10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `ma20` | `ma20` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `ma30` | `ma30` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `ma60` | `ma60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `ema5` | `ema5` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema10` | `ema10` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema20` | `ema20` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema30` | `ema30` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema60` | `ema60` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `vol_ma5` | `vol_ma5` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `vol_ma10` | `vol_ma10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `high_60d` | `high_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `low_60d` | `low_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `macd_dif` | `macd_dif` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `boll_upper` | `boll_upper` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `boll_lower` | `boll_lower` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `macd_dea` | `macd_dea` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `macd_hist` | `macd_hist` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `kdj_k` | `kdj_k` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `kdj_d` | `kdj_d` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `kdj_j` | `kdj_j` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `atr_14` | `atr_14` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `vol_ratio_5d` | `vol_ratio_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `momentum_5d` | `momentum_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `momentum_10d` | `momentum_10d` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `momentum_20d` | `momentum_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `momentum_30d` | `momentum_30d` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `momentum_60d` | `momentum_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `change_pct` | `change_pct` | 未读到 | 比例 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `change_amount` | `change_amount` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amplitude` | `amplitude` | 未读到 | 比例 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `annual_vol_20d` | `annual_vol_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `rsi_6` | `rsi_6` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `rsi_14` | `rsi_14` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `rsi_24` | `rsi_24` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `debt_ratio_latest` | `debt_ratio_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `gross_margin_latest` | `gross_margin_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.099 | derived |
| `factor_values` | L4 | `net_income_yoy_latest` | `net_income_yoy_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `net_margin_latest` | `net_margin_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `pb_latest` | `pb_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `revenue_yoy_latest` | `revenue_yoy_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `roe_latest` | `roe_latest` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + close + symbol` | `uf_acad_l_ami` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `amount + symbol` | `uf_acad_l_dtva` | 未读到 | 无量纲 | 1d | - | n/a | 0.096 | derived |
| `factor_values` | L4 | `amount + symbol` | `uf_acad_l_dtvm` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + turnover_rate` | `uf_acad_l_size` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + turnover_rate` | `uf_acad_l_size3` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + symbol + turnover_rate` | `uf_acad_l_turna` | 未读到 | 无量纲 | 1d | - | n/a | 0.096 | derived |
| `factor_values` | L4 | `amount + symbol + turnover_rate` | `uf_acad_l_turnm` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + symbol` | `uf_acad_l_vdtv` | 未读到 | 无量纲 | 1d | - | n/a | 0.044 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_52w` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_m1` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.016 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_m11` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.097 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_m24` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.199 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_m3` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.031 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_m6` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.055 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_mchg` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.105 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_p_mdr` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `date` | `uf_acad_p_season` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_acad_r_tv` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `pb_latest` | `uf_acad_v_bm` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `date + high + symbol + volume` | `uf_alph_alpha026_v2` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `open` | `uf_csr_open` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_volume` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `low` | `uf_csr_low` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + volume` | `uf_alpha101_007` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close` | `uf_alpha101_009` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_alpha101_010` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + volume` | `uf_alpha101_012` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close` | `uf_csr_close` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high` | `uf_csr_high` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + open` | `uf_alpha101_018` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `change_pct + close` | `uf_alpha101_019` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `close + high + low + open` | `uf_alpha101_020` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + volume` | `uf_alpha101_021` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_alpha101_028` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + volume` | `uf_alpha101_030` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + close + volume` | `uf_alpha101_032` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.091 | derived |
| `factor_values` | L4 | `change_pct + close` | `uf_alpha101_034` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + close + open + volume` | `uf_alpha101_036` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.077 | derived |
| `factor_values` | L4 | `close + open` | `uf_alpha101_037` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.077 | derived |
| `factor_values` | L4 | `close + open` | `uf_alpha101_038` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `change_pct + close + volume` | `uf_alpha101_039` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `close + volume` | `uf_alpha101_045` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_alpha101_049` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_alpha101_051` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `change_pct + low + volume` | `uf_alpha101_052` | 未读到 | 无量纲 | 1d | - | n/a | 0.093 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_alpha101_053` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.061 | derived |
| `factor_values` | L4 | `close + high + low + open` | `uf_alpha101_054` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_alpha101_060` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `amount` | `uf_csr_adv15` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | derived |
| `factor_values` | L4 | `amount + symbol + volume` | `uf_alpha101_084` | 未读到 | 无量纲 | 1d | - | n/a | 0.013 | derived |
| `factor_values` | L4 | `amount` | `uf_csr_adv30` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `amount + high + low + volume` | `uf_alpha101_099` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_alpha_custom_kurt_filter` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_alpha_custom_zscore_5d` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `amount` | `uf_csr_adv40` | 未读到 | 无量纲 | 1d | - | n/a | 0.015 | derived |
| `factor_values` | L4 | `amount` | `uf_csr_adv60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_mv15` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_mv40` | 未读到 | 无量纲 | 1d | - | n/a | 0.015 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_mv50` | 未读到 | 无量纲 | 1d | - | n/a | 0.018 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_mv60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `volume` | `uf_csr_mv80` | 未读到 | 无量纲 | 1d | - | n/a | 0.030 | derived |
| `factor_values` | L4 | `change_pct` | `uf_csr_returns` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_csr_stochk` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + mkt_ret_1d + symbol` | `uf_gith_coskew60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.265 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_efficiency_ratio` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_gith_fractal_dimension` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.014 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_gith_hl_52w_disposition` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_idiovola_clmx` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.023 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_kurt21_returns` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_maxret_bcw` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_mom12m_jt` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.097 | derived |
| `factor_values` | L4 | `close + open + symbol` | `uf_gith_overnight_intraday_spread` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gith_pvcorr_21` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close + date + symbol` | `uf_gith_resmom_6m` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 1.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_skew21_lottery` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gith_winner_ratio` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close` | `uf_gtja086` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount` | `uf_gtja095` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_002` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_gtja_003` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gtja_004` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high + open` | `uf_gtja_006` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `amount + high + low + volume` | `uf_gtja_008` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `high + low + volume` | `uf_gtja_009` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gtja_010` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_gtja_011` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `amount + close + open + volume` | `uf_gtja_012` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_014` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + symbol + volume` | `uf_gtja_019` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + volume` | `uf_gtja_020` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + symbol + volume` | `uf_gtja_021` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_022` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gtja_023` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_024` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_025` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `amount + close + volume` | `uf_gtja_026` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.091 | derived |
| `factor_values` | L4 | `amount + symbol + volume` | `uf_gtja_027` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_029` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_031` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + low + volume` | `uf_gtja_033` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.093 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_034` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + open + volume` | `uf_gtja_035` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + open` | `uf_gtja_037` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `high` | `uf_gtja_038` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + open + volume` | `uf_gtja_039` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.093 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gtja_040` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `amount + volume` | `uf_gtja_041` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gtja_043` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `amount + low + volume` | `uf_gtja_044` | 未读到 | 无量纲 | 1d | - | n/a | 0.010 | derived |
| `factor_values` | L4 | `amount + close + open + volume` | `uf_gtja_045` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.061 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_046` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_048` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `high + low` | `uf_gtja_049` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_052` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gtja_053` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + open` | `uf_gtja_054` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `high + low + volume` | `uf_gtja_056` | 未读到 | 无量纲 | 1d | - | n/a | 0.026 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_gtja_059` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_gtja_060` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.014 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_065` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_066` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_067` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `high + low + volume` | `uf_gtja_068` | 未读到 | 无量纲 | 1d | - | n/a | 0.006 | derived |
| `factor_values` | L4 | `amount` | `uf_gtja_070` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_071` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `amount + close + volume` | `uf_gtja_073` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.013 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_076` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + high + low + volume` | `uf_gtja_077` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_078` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_079` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_080` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gtja_084` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_085` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.014 | derived |
| `factor_values` | L4 | `amount + high + low + open + volume` | `uf_gtja_087` | 未读到 | 无量纲 | 1d | - | n/a | 0.170 | derived |
| `factor_values` | L4 | `close + low + volume` | `uf_gtja_091` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.016 | derived |
| `factor_values` | L4 | `amount + close + volume` | `uf_gtja_092` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `low + open + symbol` | `uf_gtja_093` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_gtja_094` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_097` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_100` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_102` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_103` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_106` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_110` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_112` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_113` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.016 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_rank_pd114` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_gtja_117` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.012 | derived |
| `factor_values` | L4 | `high + low + open` | `uf_gtja_118` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gtja_122` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high + low + volume` | `uf_gtja_123` | 未读到 | 无量纲 | 1d | - | n/a | 0.032 | derived |
| `factor_values` | L4 | `close` | `uf_rank_maxc30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_127` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.008 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_gtja_128` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_129` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_134` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + open + volume` | `uf_gtja_136` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close` | `uf_rank_d2_142` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close` | `uf_rank_tsrc10_142` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `volume` | `uf_rank_tsrvrel_142` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_145` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `open + volume` | `uf_gtja_148` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_gtja_150` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_151` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.015 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_161` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_165` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.052 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_167` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `volume` | `uf_gtja_168` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close` | `uf_rank_r1_170` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high` | `uf_rank_r2_170` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_gtja_175` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_178` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_180` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_gtja_183` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.026 | derived |
| `factor_values` | L4 | `high + open` | `uf_gtja_187` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_189` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + low + volume` | `uf_gtja_191` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + date + symbol` | `uf_idio20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 1.000 | derived |
| `factor_values` | L4 | `close` | `uf_kst` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.017 | derived |
| `factor_values` | L4 | `volume` | `uf_rank_dlogvol2` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + open` | `uf_rank_ocratio` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_quan_amp_20d_std` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_quan_amp_ratio_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_quan_amp_skew_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `high + low + score + symbol` | `uf_quan_high_tight_flag_score` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + low + open + score + symbol + volume` | `uf_quan_limit_up_shakeout_score` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + ma20 + ma5 + symbol` | `uf_quan_ma5_ma20_diff` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_quan_money_flow_20d` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + close + symbol + volume` | `uf_quan_quantgpt_vwap_decay` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + low + open + symbol` | `uf_quan_std_lower_shadow` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + open + symbol` | `uf_quan_std_upper_shadow` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + symbol` | `uf_quan_turtle_breakout_20d` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + open + symbol` | `uf_quan_upper_shadow_ratio` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + ma20 + score + symbol + volume` | `uf_quan_vol_price_trend` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `symbol + vol_ma5 + volume` | `uf_quan_vol_ratio_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + low + symbol` | `uf_quan_williams_lower` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + symbol` | `uf_quan_williams_upper` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `open + volume` | `uf_rank_corr_ov10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + high + low + open` | `uf_rank_olhc` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low` | `uf_rank_pos12` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `high + low + symbol + volume` | `uf_sequ_seq_v2_htf` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + low + open + symbol + volume` | `uf_sequ_seq_v2_limitup_shakeout` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + symbol` | `uf_sequ_seq_v2_turtle` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + ma20 + ma60 + symbol` | `uf_sequ_seq_v2_uptrend_limitdown` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_talib_ad` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_talib_adosc` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_adx` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_adxr` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_atr_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_atr_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_atr_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_atr_7` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + open + volume` | `uf_talib_avgprice` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_lower_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_lower_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_lower_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_upper_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_upper_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_bbands_upper_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_beta` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + open + volume` | `uf_talib_bop` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_cmo` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_cmo_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_cmo_20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_cmo_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_cmo_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_correl` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_covar` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_dema` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_dx` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_ema_144` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_ema_34` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_angle` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_intercept` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_slope` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_slope_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_slope_20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_slope_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_linearreg_slope_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_max` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `high + symbol` | `uf_talib_max_10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `high + symbol` | `uf_talib_max_30` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_talib_mfi_21` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_talib_mfi_40` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.015 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_talib_mfi_7` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_midpoint` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_min` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `low + symbol` | `uf_talib_min_10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `low + symbol` | `uf_talib_min_30` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_minus_di` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_minus_dm` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_mom` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_mom_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_natr_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_natr_20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_natr_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_plus_di` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_plus_dm` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_ppo` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_roc_120` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.045 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_rsi_21` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_rsi_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_stddev_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_stddev_120` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.044 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_stddev_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_stoch_d` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_stoch_k` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_t3` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_tema` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_trima` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_trix` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_trix_20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_trix_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_trix_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_tsf` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_ultosc` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.010 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_var` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_willr` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_willr_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_willr_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_talib_willr_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_wma_30` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.012 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_wma_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_talib_wma_60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.023 | derived |
| `factor_values` | L4 | `close + high + low + open + symbol` | `uf_zb_asi_asi` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close + high + low + open + symbol` | `uf_zb_asi_asit` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_atr10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_atr20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_bias6_b1` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_bias6_b2` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_bias6_b3` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `high + low + open + symbol` | `uf_zb_brar_ar_ar` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_brar_ar_br` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_cci14` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.010 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_cci20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.014 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_cr20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_dfma_dif` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.018 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_dfma_difma` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_dmi_pdi_adx` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_dmi_pdi_adxr` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_dpo20_dpo` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_dpo20_madpo` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.013 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ema100` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ema200` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ema50` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + high + low + symbol` | `uf_zb_emv14_emv` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + high + low + symbol` | `uf_zb_emv14_maemv` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | derived |
| `factor_values` | L4 | `high + symbol` | `uf_zb_hhv20` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `high + symbol` | `uf_zb_hhv60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_kdj_k_d` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_kdj_k_j` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_kdj_k_k` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + high + low + ma20 + symbol` | `uf_zb_ktn_up_down` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + ma20 + symbol` | `uf_zb_ktn_up_up` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `low + symbol` | `uf_zb_llv20` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `low + symbol` | `uf_zb_llv60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ma120` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.044 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ma250` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.096 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_zb_mass_mamass` | 未读到 | 无量纲 | 1d | - | n/a | 0.012 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_zb_mass_mass` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + high + low + symbol + volume` | `uf_zb_mfi14` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.005 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_mtm12_mtm` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_mtm12_mtmma` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_zb_obv` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_psy12_psyma` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_psy24_psy` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_psy24_psyma` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.010 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ref_c_1` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ref_c_10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ref_c_20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_ref_c_5` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_roc12_maroc` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_roc12_roc` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_rsi12` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_rsi36` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_sma20_1` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_sma60_1` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_std20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_std60` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `high + low + symbol` | `uf_zb_taq_up_mid` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_trix_trix` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_trix_trma` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_zb_vr26` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `close + symbol + volume` | `uf_zb_vr40` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.015 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_wma10` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_wma20` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + symbol` | `uf_zb_wr10_wr` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_xsii_x2` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + symbol` | `uf_zb_xsii_x3` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `amihud_20d` | `amihud_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount_mean_20d` | `amount_mean_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount_ratio_5d` | `amount_ratio_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `amplitude_trend_20_60` | `amplitude_trend_20_60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `atr_pct` | `atr_pct` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `boll_position` | `boll_position` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `boll_width` | `boll_width` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close_position` | `close_position` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `distance_from_low_60d` | `distance_from_low_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `distance_to_high_240d` | `distance_to_high_240d` | 未读到 | 无量纲 | 1d | - | n/a | 0.093 | derived |
| `factor_values` | L4 | `distance_to_high_60d` | `distance_to_high_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `downside_vol_20d` | `downside_vol_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `ema10_bias` | `ema10_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema20_bias` | `ema20_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema30_bias` | `ema30_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema5_bias` | `ema5_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ema60_bias` | `ema60_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `gap_return` | `gap_return` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `intraday_ret_20d` | `intraday_ret_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `intraday_return` | `intraday_return` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `kdj_kd_diff` | `kdj_kd_diff` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `limit_up_count_20d` | `limit_up_count_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `limit_up_count_60d` | `limit_up_count_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `log_amount` | `log_amount` | 未读到 | log(元) | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `log_float_mv` | `log_float_mv` | 未读到 | log(元) | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `ma10_bias` | `ma10_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `ma20_bias` | `ma20_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `ma30_bias` | `ma30_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | derived |
| `factor_values` | L4 | `ma5_bias` | `ma5_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `ma60_bias` | `ma60_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `macd_dea_pct` | `macd_dea_pct` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `macd_dif_pct` | `macd_dif_pct` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `macd_hist_pct` | `macd_hist_pct` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `max_ret_20d` | `max_ret_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `mom_accel_20_60` | `mom_accel_20_60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `momentum_120d` | `momentum_120d` | 未读到 | 无量纲 | 1d | - | n/a | 0.045 | derived |
| `factor_values` | L4 | `obv_trend_20d` | `obv_trend_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `overnight_ret_20d` | `overnight_ret_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `position_240d` | `position_240d` | 未读到 | 无量纲 | 1d | - | n/a | 0.093 | derived |
| `factor_values` | L4 | `ret_skew_20d` | `ret_skew_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `rsi_14_delta_5d` | `rsi_14_delta_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `turnover_mean_20d` | `turnover_mean_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `turnover_ratio_5d` | `turnover_ratio_5d` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `turnover_std_20d` | `turnover_std_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `turnover_z_60d` | `turnover_z_60d` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `vwap_bias` | `vwap_bias` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `up_days_20d` | `up_days_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `vol_price_corr_20d` | `vol_price_corr_20d` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `vol_ratio_10d` | `vol_ratio_10d` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `vol_regime_5_60` | `vol_regime_5_60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `vol_trend_5_10` | `vol_trend_5_10` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `vol_trend_5_60` | `vol_trend_5_60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `date` | `uf_alph_alpha052_v2` | 未读到 | 无量纲 | 1d | - | n/a | 0.077 | derived |
| `factor_values` | L4 | `symbol + uf_csr_open + uf_csr_volume` | `uf_alpha101_003` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | derived |
| `factor_values` | L4 | `uf_csr_low` | `uf_alpha101_004` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + open + vwap_bias` | `uf_alpha101_005` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + volume + vwap_bias` | `uf_alpha101_011` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `uf_csr_close + uf_csr_volume` | `uf_alpha101_013` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `uf_csr_high + uf_csr_volume` | `uf_alpha101_016` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `close` | `uf_alpha101_022` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `amount + change_pct + close + high + vwap_bias` | `uf_alpha101_025` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + vwap_bias` | `uf_csr_vwap` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high` | `uf_alpha101_040` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `close + high + low + vwap_bias` | `uf_alpha101_041` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `high + uf_csr_volume` | `uf_alpha101_044` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `amount + close + vwap_bias` | `uf_alpha101_061` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + high + low + open + vwap_bias` | `uf_alpha101_062` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + high + low + open + vwap_bias` | `uf_alpha101_064` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + open + vwap_bias` | `uf_alpha101_065` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + low + uf_csr_adv15 + uf_csr_high` | `uf_alpha101_068` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + high + low + volume + vwap_bias` | `uf_alpha101_072` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.021 | derived |
| `factor_values` | L4 | `close + low + open + vwap_bias` | `uf_alpha101_073` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + high + vwap_bias` | `uf_rank_hvw` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + uf_csr_low + volume + vwap_bias` | `uf_alpha101_075` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `amount + close + high + low + vwap_bias` | `uf_alpha101_077` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + high + low + volume + vwap_bias` | `uf_alpha101_083` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.003 | derived |
| `factor_values` | L4 | `amount + close + vwap_bias` | `uf_alpha101_086` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `close + high + low + open + uf_csr_adv30 + uf_csr_low` | `uf_alpha101_092` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.012 | derived |
| `factor_values` | L4 | `GTJA-1` | `uf_gtja_001` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values` | L4 | `GTJA-5` | `uf_gtja_005` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | blocked |
| `factor_values` | L4 | `uf_csr_high + uf_csr_volume` | `uf_rank_corr_hv3` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `amount + volume` | `uf_gtja_061` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `high` | `uf_gtja_062` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `GTJA-64` | `uf_gtja_064` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values` | L4 | `GTJA_069 开盘动量差` | `uf_gtja_069` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values` | L4 | `amount + low + volume` | `uf_gtja_074` | 未读到 | 无量纲 | 1d | - | n/a | 0.024 | derived |
| `factor_values` | L4 | `close + volume` | `uf_gtja_101` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.030 | derived |
| `factor_values` | L4 | `close + uf_csr_mv15 + uf_csr_open + volume + vwap_bias` | `uf_gtja_119` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.021 | derived |
| `factor_values` | L4 | `close + uf_rank_maxc30 + vwap_bias` | `uf_gtja_124` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.011 | derived |
| `factor_values` | L4 | `close + volume + vwap_bias` | `uf_gtja_125` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.044 | derived |
| `factor_values` | L4 | `close + low + volume + vwap_bias` | `uf_gtja_138` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.044 | derived |
| `factor_values` | L4 | `close + uf_csr_close + uf_csr_high + uf_csr_low + uf_csr_open + volume` | `uf_gtja_140` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `uf_csr_high + uf_csr_mv15` | `uf_gtja_141` | 未读到 | 无量纲 | 1d | - | n/a | 0.008 | derived |
| `factor_values` | L4 | `uf_rank_d2_142 + uf_rank_tsrc10_142 + uf_rank_tsrvrel_142` | `uf_gtja_142` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_144` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + vwap_bias` | `uf_gtja_156` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_159` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.009 | derived |
| `factor_values` | L4 | `GTJA_166 收益动量偏度` | `uf_gtja_166` | 未读到 | 无量纲 | 1d | - | n/a | 0.015 | blocked |
| `factor_values` | L4 | `close + vwap_bias` | `uf_rank_r3_170` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.002 | derived |
| `factor_values` | L4 | `GTJA_172 波动方向不对称` | `uf_gtja_172` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values` | L4 | `uf_csr_stochk + uf_csr_volume` | `uf_gtja_176` | 未读到 | 无量纲 | 1d | - | n/a | 0.006 | derived |
| `factor_values` | L4 | `close + uf_csr_low + uf_csr_mv50 + volume + vwap_bias` | `uf_gtja_179` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.022 | derived |
| `factor_values` | L4 | `GTJA_186 波动方向平滑` | `uf_gtja_186` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | blocked |
| `factor_values` | L4 | `uf_kst` | `uf_kst_signal` | 未读到 | 无量纲 | 1d | - | n/a | 0.020 | derived |
| `factor_values` | L4 | `date` | `uf_quan_buy_pressure` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | derived |
| `factor_values` | L4 | `date` | `uf_quan_gap_overnight` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `date` | `uf_quan_hf_pv_corr_21` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `date` | `uf_quan_lvlh2_alpha21` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `date` | `uf_quan_quantgpt_ret_vol_mom` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | derived |
| `factor_values` | L4 | `date` | `uf_quan_salience_str` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | derived |
| `factor_values` | L4 | `close + date` | `uf_sequ_seq_v2_rps_breakout` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `symbol` | `uf_acad_r_beta` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | derived |
| `factor_values` | L4 | `A2-alpha005_v2 (修复)` | `uf_alph_alpha005_v2` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values` | L4 | `uf_csr_volume + uf_csr_vwap` | `uf_alpha101_027` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `amount + close + uf_csr_volume + uf_rank_hvw` | `uf_alpha101_074` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.000 | derived |
| `factor_values` | L4 | `uf_csr_volume + uf_csr_vwap` | `uf_rank_corr_vv5` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `uf_rank_corr_hv3` | `uf_gtja_032` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | derived |
| `factor_values` | L4 | `uf_csr_volume + uf_csr_vwap` | `uf_rank_corr_vv6` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `close + open` | `uf_gtja_075` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.018 | derived |
| `factor_values` | L4 | `close` | `uf_gtja_098` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.001 | derived |
| `factor_values` | L4 | `uf_csr_volume + uf_rank_pd114` | `uf_gtja_114` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `high + low + uf_csr_volume + uf_csr_vwap + volume` | `uf_gtja_130` | 未读到 | 无量纲 | 1d | - | n/a | 0.021 | derived |
| `factor_values` | L4 | `GTJA_137 波动加速TR` | `uf_gtja_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values` | L4 | `GTJA_154 价量比较信号` | `uf_gtja_154` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values` | L4 | `close` | `uf_gtja_157` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.004 | derived |
| `factor_values` | L4 | `GTJA_163 负收益量价排名` | `uf_gtja_163` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values` | L4 | `high + uf_rank_r1_170 + uf_rank_r2_170 + uf_rank_r3_170 + volume` | `uf_gtja_170` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | derived |
| `factor_values` | L4 | `close + open` | `uf_gtja_182` | 未读到 | 无量纲 | 1d | 复权价（同列 close） | n/a | 0.007 | derived |
| `factor_values` | L4 | `GTJA_190 动量偏离对数比` | `uf_gtja_190` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | blocked |
| `factor_values` | L4 | `uf_kst + uf_kst_signal` | `uf_kst_hist` | 未读到 | 无量纲 | 1d | - | n/a | 0.020 | derived |
| `factor_values` | L4 | `uf_kst + uf_kst_signal` | `uf_kst_state` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | derived |
| `factor_values` | L4 | `uf_rank_corr_vv5` | `uf_gtja016` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | derived |
| `factor_values` | L4 | `uf_rank_corr_vv6` | `uf_gtja_036` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | derived |
| `factor_values` | L4 | `GTJA_055 波动加速TR20` | `uf_gtja_055` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values` | L4 | `GTJA_090 负量价相关排名` | `uf_gtja_090` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values` | L4 | `GTJA_181 市场条件偏度` | `uf_gtja_181` | 未读到 | 无量纲 | 1d | - | n/a | 0.015 | blocked |
| `factor_values` | L4 | `uf_val_ep` | `uf_val_ep` | 未读到 | 无量纲 | 1d | - | n/a | - | blocked |
| `factor_values` | L4 | `uf_val_bp` | `uf_val_bp` | 未读到 | 无量纲 | 1d | - | n/a | - | blocked |
| `factor_values` | L4 | `uf_val_sp` | `uf_val_sp` | 未读到 | 无量纲 | 1d | - | n/a | - | blocked |
| `factor_values` | L4 | `uf_val_dy` | `uf_val_dy` | 未读到 | 无量纲 | 1d | - | n/a | - | blocked |
| `factor_values` | L4 | `net_operating_cash_flow + revenue` | `uf_fin_ocf_ratio` | 未读到 | 无量纲 | 1d | - | n/a | - | derived |
| `factor_values` | L4 | `net_income + net_operating_cash_flow + total_assets` | `uf_fin_accrual_inv` | 未读到 | 无量纲 | 1d | - | n/a | - | derived |
| `factor_values_mid` | L4 | `symbol` | `symbol` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `factor_values_mid` | L4 | `date` | `date` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `factor_values_mid` | L4 | `uf_mid_rb_mk` | `mid_rb_mk` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_rb_ret` | `mid_rb_ret` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a5_va10` | `mid_a5_va10` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a5_r2` | `mid_a5_r2` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a052_dmin5` | `mid_a052_dmin5` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a052_longret` | `mid_a052_longret` | 未读到 | 无量纲 | 1d | - | n/a | 0.077 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a052_tsrv` | `mid_a052_tsrv` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_022_delta` | `mid_022_delta` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | blocked |
| `factor_values_mid` | L4 | `uf_mid_040_corr` | `mid_040_corr` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | blocked |
| `factor_values_mid` | L4 | `uf_mid_709caf11` | `mid_709caf11` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_b660f8e5` | `mid_b660f8e5` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_b850fd75` | `mid_b850fd75` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | blocked |
| `factor_values_mid` | L4 | `uf_mid_abshc` | `mid_abshc` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_abslc` | `mid_abslc` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_p3_55` | `mid_p3_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_p4_55` | `mid_p4_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_num137` | `mid_num137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_c6984c61` | `mid_c6984c61` | 未读到 | 无量纲 | 1d | - | n/a | 0.032 | blocked |
| `factor_values_mid` | L4 | `uf_mid_3f2a4f93` | `mid_3f2a4f93` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_21c1d760` | `mid_21c1d760` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_3615043f` | `mid_3615043f` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_6634eeb8` | `mid_6634eeb8` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_fa80feb2` | `mid_fa80feb2` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sdbm_69` | `mid_sdbm_69` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sdtm_69` | `mid_sdtm_69` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_98_s100` | `mid_98_s100` | 未读到 | 无量纲 | 1d | - | n/a | 0.037 | blocked |
| `factor_values_mid` | L4 | `uf_mid_58939b52` | `mid_58939b52` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_abshl` | `mid_abshl` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_absco` | `mid_absco` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_144_ar` | `mid_144_ar` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_156_bin` | `mid_156_bin` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_157_rrd` | `mid_157_rrd` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_159_p1` | `mid_159_p1` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_159_p2` | `mid_159_p2` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_166_centered` | `mid_166_centered` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_166_mp` | `mid_166_mp` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_pos_hd14` | `mid_pos_hd14` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | blocked |
| `factor_values_mid` | L4 | `uf_mid_pos_ld14` | `mid_pos_ld14` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sum_tr14` | `mid_sum_tr14` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | blocked |
| `factor_values_mid` | L4 | `uf_mid_181_ret` | `mid_181_ret` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_p1_190` | `mid_p1_190` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_p2_190` | `mid_p2_190` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_006_corr` | `mid_006_corr` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | blocked |
| `factor_values_mid` | L4 | `uf_mid_0ab7cb7d` | `mid_0ab7cb7d` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | blocked |
| `factor_values_mid` | L4 | `uf_mid_107128b3` | `mid_107128b3` | 未读到 | 无量纲 | 1d | - | n/a | 0.081 | blocked |
| `factor_values_mid` | L4 | `uf_mid_114_part` | `mid_114_part` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_114_pd` | `mid_114_pd` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_3722c3c1` | `mid_3722c3c1` | 未读到 | 无量纲 | 1d | - | n/a | 0.042 | blocked |
| `factor_values_mid` | L4 | `uf_mid_40df53e8` | `mid_40df53e8` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_489cd829` | `mid_489cd829` | 未读到 | 无量纲 | 1d | - | n/a | 0.011 | blocked |
| `factor_values_mid` | L4 | `uf_mid_922fb1da` | `mid_922fb1da` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a5391fed` | `mid_a5391fed` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a55_inner` | `mid_a55_inner` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a90d26ef` | `mid_a90d26ef` | 未读到 | 无量纲 | 1d | - | n/a | 0.023 | blocked |
| `factor_values_mid` | L4 | `uf_mid_b3a9f9f9` | `mid_b3a9f9f9` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_cd82e698` | `mid_cd82e698` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_db2e1336` | `mid_db2e1336` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | blocked |
| `factor_values_mid` | L4 | `uf_mid_dbm_69` | `mid_dbm_69` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_din_69` | `mid_din_69` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_dtm_69` | `mid_dtm_69` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_efee085a` | `mid_efee085a` | 未读到 | 无量纲 | 1d | - | n/a | 0.003 | blocked |
| `factor_values_mid` | L4 | `uf_mid_fec9eed5` | `mid_fec9eed5` | 未读到 | 无量纲 | 1d | - | n/a | 0.034 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_bp_corr` | `mid_quan_bp_corr` | 未读到 | 无量纲 | 1d | - | n/a | 0.009 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_go_gapma` | `mid_quan_go_gapma` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_hfpv_corr` | `mid_quan_hfpv_corr` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_lvlh2_sig` | `mid_quan_lvlh2_sig` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_qgpt_rvdl` | `mid_quan_qgpt_rvdl` | 未读到 | 无量纲 | 1d | - | n/a | 0.005 | blocked |
| `factor_values_mid` | L4 | `uf_mid_quan_str_ratio` | `mid_quan_str_ratio` | 未读到 | 无量纲 | 1d | - | n/a | 0.004 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sequ_hh60` | `mid_sequ_hh60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sequ_r120` | `mid_sequ_r120` | 未读到 | 无量纲 | 1d | - | n/a | 0.045 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sequ_r60` | `mid_sequ_r60` | 未读到 | 无量纲 | 1d | - | n/a | 0.022 | blocked |
| `factor_values_mid` | L4 | `uf_mid_tr14` | `mid_tr14` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_rb_mr` | `mid_rb_mr` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a5_r1` | `mid_a5_r1` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_conda_55` | `mid_conda_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_condb_55` | `mid_condb_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var1_55` | `mid_var1_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var2_55` | `mid_var2_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var3_55` | `mid_var3_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_98_cond` | `mid_98_cond` | 未读到 | 无量纲 | 1d | - | n/a | 0.077 | blocked |
| `factor_values_mid` | L4 | `uf_mid_114_den` | `mid_114_den` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_conda_137` | `mid_conda_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_condb_137` | `mid_condb_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var1_137` | `mid_var1_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var2_137` | `mid_var2_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_var3_137` | `mid_var3_137` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_154_a` | `mid_154_a` | 未读到 | 无量纲 | 1d | - | n/a | 0.006 | blocked |
| `factor_values_mid` | L4 | `uf_mid_154_c` | `mid_154_c` | 未读到 | 无量纲 | 1d | - | n/a | 0.075 | blocked |
| `factor_values_mid` | L4 | `uf_mid_157_lhs` | `mid_157_lhs` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_163_inner` | `mid_163_inner` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_sq_190` | `mid_sq_190` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_002_corr` | `mid_002_corr` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_042_den` | `mid_042_den` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_042_num` | `mid_042_num` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_a55_ri` | `mid_a55_ri` | 未读到 | 无量纲 | 1d | - | n/a | 0.002 | blocked |
| `factor_values_mid` | L4 | `uf_mid_denom_55` | `mid_denom_55` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `factor_values_mid` | L4 | `uf_mid_corr_wv5` | `mid_corr_wv5` | 未读到 | 无量纲 | 1d | - | n/a | 0.001 | blocked |
| `factor_values_mid` | L4 | `uf_mid_181_bcent` | `mid_181_bcent` | 未读到 | 无量纲 | 1d | - | n/a | 0.007 | blocked |
| `factor_values_mid` | L4 | `uf_mid_042_div` | `mid_042_div` | 未读到 | 无量纲 | 1d | - | n/a | 0.000 | blocked |
| `financials_balance_sheet` | L2 财务 | `symbol` | `symbol` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | verified |
| `financials_balance_sheet` | L2 财务 | `period_end` | `period_end` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_balance_sheet` | L2 财务 | `announce_date` | `report_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_balance_sheet` | L2 财务 | `total_assets` | `total_assets` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_balance_sheet` | L2 财务 | `total_current_assets` | `total_current_assets` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.024 | blocked |
| `financials_balance_sheet` | L2 财务 | `total_non_current_assets` | `total_non_current_assets` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.025 | blocked |
| `financials_balance_sheet` | L2 财务 | `cash_and_equivalents` | `cash_and_equivalents` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.015 | blocked |
| `financials_balance_sheet` | L2 财务 | `accounts_receivable` | `accounts_receivable` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.033 | blocked |
| `financials_balance_sheet` | L2 财务 | `total_liabilities` | `total_liabilities` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.001 | blocked |
| `financials_balance_sheet` | L2 财务 | `total_equity` | `total_equity` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.001 | blocked |
| `financials_balance_sheet` | L2 财务 | `report_date` | `announce_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_cash_flow` | L2 财务 | `symbol` | `symbol` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | verified |
| `financials_cash_flow` | L2 财务 | `period_end` | `period_end` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_cash_flow` | L2 财务 | `announce_date` | `report_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_cash_flow` | L2 财务 | `net_operating_cash_flow` | `net_operating_cash_flow` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_cash_flow` | L2 财务 | `net_investing_cash_flow` | `net_investing_cash_flow` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.005 | blocked |
| `financials_cash_flow` | L2 财务 | `net_financing_cash_flow` | `net_financing_cash_flow` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.031 | blocked |
| `financials_cash_flow` | L2 财务 | `capex` | `capex` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.011 | blocked |
| `financials_cash_flow` | L2 财务 | `net_cash_change` | `net_cash_change` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.001 | blocked |
| `financials_cash_flow` | L2 财务 | `report_date` | `announce_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_income` | L2 财务 | `symbol` | `symbol` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | verified |
| `financials_income` | L2 财务 | `period_end` | `period_end` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_income` | L2 财务 | `announce_date` | `report_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_income` | L2 财务 | `revenue` | `revenue` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.001 | blocked |
| `financials_income` | L2 财务 | `operating_cost` | `operating_cost` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.027 | blocked |
| `financials_income` | L2 财务 | `selling_expense` | `selling_expense` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.050 | blocked |
| `financials_income` | L2 财务 | `admin_expense` | `admin_expense` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.010 | blocked |
| `financials_income` | L2 财务 | `rd_expense` | `rd_expense` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.542 | blocked |
| `financials_income` | L2 财务 | `operating_profit` | `operating_profit` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.004 | blocked |
| `financials_income` | L2 财务 | `financial_expense` | `financial_expense` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.026 | blocked |
| `financials_income` | L2 财务 | `total_profit` | `total_profit` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.002 | blocked |
| `financials_income` | L2 财务 | `income_tax` | `income_tax` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.039 | blocked |
| `financials_income` | L2 财务 | `net_income` | `net_income` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.003 | blocked |
| `financials_income` | L2 财务 | `net_income_attributable` | `net_income_attributable` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.001 | blocked |
| `financials_income` | L2 财务 | `basic_eps` | `basic_eps` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.114 | blocked |
| `financials_income` | L2 财务 | `report_date` | `announce_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_metrics` | L2 财务 | `symbol` | `symbol` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | verified |
| `financials_metrics` | L2 财务 | `period_end` | `period_end` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | blocked |
| `financials_metrics` | L2 财务 | `announce_date` | `report_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_metrics` | L2 财务 | `roe` | `roe` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.016 | blocked |
| `financials_metrics` | L2 财务 | `roa` | `roa` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.026 | blocked |
| `financials_metrics` | L2 财务 | `gross_margin` | `gross_margin` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.029 | blocked |
| `financials_metrics` | L2 财务 | `net_margin` | `net_margin` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.007 | blocked |
| `financials_metrics` | L2 财务 | `debt_to_asset_ratio` | `debt_to_asset_ratio` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.031 | blocked |
| `financials_metrics` | L2 财务 | `revenue_yoy` | `revenue_yoy` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.055 | blocked |
| `financials_metrics` | L2 财务 | `net_income_yoy` | `net_income_yoy` | Float64 | % | 1q+event | - | announce_date(真实披露日) | 0.054 | blocked |
| `financials_metrics` | L2 财务 | `operating_cash_to_revenue` | `operating_cash_to_revenue` | Null | - | 1q+event | - | announce_date(真实披露日) | 1.000 | blocked |
| `financials_metrics` | L2 财务 | `current_ratio` | `current_ratio` | Float64 | - | 1q+event | - | announce_date(真实披露日) | 0.048 | blocked |
| `financials_metrics` | L2 财务 | `quick_ratio` | `quick_ratio` | Float64 | - | 1q+event | - | announce_date(真实披露日) | 0.049 | blocked |
| `financials_metrics` | L2 财务 | `basic_eps` | `basic_eps` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.048 | blocked |
| `financials_metrics` | L2 财务 | `bps` | `bps` | Float64 | 元 | 1q+event | - | announce_date(真实披露日) | 0.034 | blocked |
| `financials_metrics` | L2 财务 | `report_date` | `announce_date` | String | - | 1q+event | - | announce_date(真实披露日) | 0.000 | pending |
| `financials_shares` | L2 财务 | `symbol` | `symbol` | String | - | 1q+event | - | period_end(近似，非真实披露日 | 0.000 | verified |
| `financials_shares` | L2 财务 | `period_end` | `period_end` | String | - | 1q+event | - | period_end(近似，非真实披露日 | 0.000 | blocked |
| `financials_shares` | L2 财务 | `float_shares_wan` | `float_shares` | Float64 | 万股 | 1q+event | - | period_end(近似，非真实披露日 | 0.000 | pending |
| `financials_shares` | L2 财务 | `report_date` | `announce_date` | String | - | 1q+event | - | period_end(近似，非真实披露日 | 0.000 | pending |
| `instruments` | L0 维表 | `symbol` | `symbol` | String | - | 静态维表（日更） | - | n/a | 0.000 | verified |
| `instruments` | L0 维表 | `name` | `name` | String | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `code` | `code` | String | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `exchange` | `exchange` | String | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `region` | `region` | String | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `type` | `type` | String | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `listing_date` | `listing_date` | String | - | 静态维表（日更） | - | n/a | 0.001 | blocked |
| `instruments` | L0 维表 | `total_shares` | `total_shares` | Float64 | 股 | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `float_shares` | `float_shares` | Float64 | 股 | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `tick_size` | `tick_size` | Float64 | 元 | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `instruments` | L0 维表 | `limit_up` | `limit_up` | Null | 元 | 静态维表（日更） | - | n/a | 1.000 | blocked |
| `instruments` | L0 维表 | `limit_down` | `limit_down` | Null | 元 | 静态维表（日更） | - | n/a | 1.000 | blocked |
| `instruments` | L0 维表 | `as_of` | `as_of` | Date | - | 静态维表（日更） | - | n/a | 0.000 | blocked |
| `kline_daily` | L1 | `symbol` | `symbol` | String | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily` | L1 | `date` | `date` | Date | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily` | L1 | `open` | `open` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily` | L1 | `high` | `high` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily` | L1 | `low` | `low` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily` | L1 | `close` | `close` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily` | L1 | `volume` | `volume` | Float64 | 股 | 1d | - | n/a | 0.000 | verified |
| `kline_daily` | L1 | `amount` | `amount` | Float64 | 元 | 1d | - | n/a | 0.000 | verified |
| `kline_daily` | L1 | `std_quote_ts` | `quote_ts` | 未读到 | epoch | 1d | - | n/a | - | pending |
| `kline_daily_enriched` | L2 | `symbol` | `symbol` | String | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `date` | `date` | Date | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `open` | `open` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `high` | `high` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `low` | `low` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `close` | `close` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `volume` | `volume` | Float64 | 股 | 1d | - | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `amount` | `amount` | Float64 | 元 | 1d | - | n/a | 0.000 | verified |
| `kline_daily_enriched` | L2 | `std_raw_close` | `raw_close` | Float64 | 元 | 1d | 未复权 | n/a | 0.000 | pending |
| `kline_daily_enriched` | L2 | `std_raw_high` | `raw_high` | Float64 | 元 | 1d | 未复权 | n/a | 0.000 | pending |
| `kline_daily_enriched` | L2 | `std_raw_low` | `raw_low` | Float64 | 元 | 1d | 未复权 | n/a | 0.000 | pending |
| `kline_daily_enriched` | L2 | `announce_date + float_shares + volume` | `turnover_rate` | Float64 | % | 1d | - | n/a | 0.000 | derived |
| `kline_daily_enriched` | L2 | `std_consecutive_limit_ups` | `consecutive_limit_ups` | UInt32 | 天 | 1d | - | n/a | 0.000 | pending |
| `kline_daily_enriched` | L2 | `std_consecutive_limit_downs` | `consecutive_limit_downs` | UInt32 | 天 | 1d | - | n/a | 0.000 | pending |
| `kline_daily_enriched` | L2 | `std_quote_ts` | `quote_ts` | Int64 | epoch | 1d | - | n/a | 1.000 | pending |
| `kline_daily_raw` | L0 | `ts_code` | `ts_code` | String | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `trade_date` | `trade_date` | Date | - | 1d | - | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `open` | `open` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `high` | `high` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `low` | `low` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `close` | `close` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `pre_close` | `pre_close` | Float64 | 元 | 1d | 未复权 | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `change` | `change` | Float64 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `kline_daily_raw` | L0 | `pct_chg` | `pct_chg` | Float64 | % | 1d | 未复权 | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `vol` | `vol` | Float64 | 手 | 1d | 未复权 | n/a | 0.000 | verified |
| `kline_daily_raw` | L0 | `amount` | `amount` | Float64 | 元 | 1d | - | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `symbol` | `symbol` | String | - | 1d | - | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `date` | `date` | Date | - | 1d | - | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `open` | `open` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `high` | `high` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `low` | `low` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `close` | `close` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `volume` | `volume` | Float64 | 股 | 1d | - | n/a | 0.000 | verified |
| `kline_etf_daily` | L1(ETF) | `amount` | `amount` | Float64 | 元 | 1d | - | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `symbol` | `symbol` | String | - | 1d | - | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `date` | `date` | Date | - | 1d | - | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `open` | `open` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `high` | `high` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `low` | `low` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `close` | `close` | Float64 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `volume` | `volume` | Float64 | 股 | 1d | - | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `amount` | `amount` | Float64 | 元 | 1d | - | n/a | 0.000 | verified |
| `kline_index_daily` | L1(指数) | `std_quote_ts` | `quote_ts` | 未读到 | epoch | 1d | - | n/a | - | pending |
| `yearly` | L3 | `symbol` | `symbol` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `yearly` | L3 | `date` | `date` | 未读到 | - | 1d | - | n/a | 0.000 | verified |
| `yearly` | L3 | `open` | `open` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `yearly` | L3 | `high` | `high` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `yearly` | L3 | `low` | `low` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `yearly` | L3 | `close` | `close` | 未读到 | 元 | 1d | 复权价（raw × ex_facto | n/a | 0.000 | verified |
| `yearly` | L3 | `volume` | `volume` | 未读到 | 股 | 1d | - | n/a | 0.000 | verified |
| `yearly` | L3 | `amount` | `amount` | 未读到 | 元 | 1d | - | n/a | 0.000 | verified |
| `yearly` | L3 | `std_raw_close` | `raw_close` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `yearly` | L3 | `std_raw_high` | `raw_high` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `yearly` | L3 | `std_raw_low` | `raw_low` | 未读到 | 元 | 1d | 未复权 | n/a | 0.000 | blocked |
| `yearly` | L3 | `announce_date + float_shares + volume` | `turnover_rate` | 未读到 | % | 1d | - | n/a | 0.000 | derived |
| `yearly` | L3 | `std_consecutive_limit_ups` | `consecutive_limit_ups` | 未读到 | 天 | 1d | - | n/a | 0.000 | blocked |
| `yearly` | L3 | `std_consecutive_limit_downs` | `consecutive_limit_downs` | 未读到 | 天 | 1d | - | n/a | 0.000 | blocked |
| `yearly` | L3 | `std_quote_ts` | `quote_ts` | 未读到 | epoch | 1d | - | n/a | 1.000 | blocked |
| `yearly` | L3 | `close + date` | `mkt_ret_1d` | 未读到 | 比例 | 1d | - | n/a | 0.004 | derived |
