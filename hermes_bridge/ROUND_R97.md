# ROUND R97 — 修两处数据层问题（行序回归 + raw 停更）

## 1. 修 R93 引入的行序回归

- **现象**：`scripts/verify_panel_freshness.py` 的 check 4「yearly↔factor_values 全对齐」FAIL（2010–2015 键不一致）。
- **根因**：R93 追加列时用了 `sort(...).unique(subset=["symbol","date"], keep="last")` —— polars `unique()` **默认不保序** → factor_values 行序被打乱（集合相同、顺序不同；`a.equals(b)` 顺序敏感）。
- **修法**：`scripts/r97_restore_row_order.py` 按 yearly 的 (symbol,date) 顺序重排 factor_values（17 年）；写前备份 `.backups/r97_row_order/`；写后 hash 校验值逐位未变。
- **验证**：17/17 年 `keys==yearly True`。

## 2. 修 GAP-D14（kline_daily_raw 停更 2026-12-14）

- **根因**：raw sink（`set_raw_sink`）在本仓库**无调用点** → raw 层是 2026-12 一次性回填的快照，之后未被日常管道维护。
- **修法**：`scripts/r97b_backfill_raw.py` 用现有 Tushare 凭据 `pro.daily(trade_date=)` 补齐 12 个缺失交易日（2026-12-15..12-30），源站原样写入（ts_code/trade_date/open/high/low/close/pre_close/change/pct_chg/vol/amount）。
- **验证**：回补后 raw 12-30 close 与 kline_daily close 逐位一致（max diff 0.0）；行数 5577 = kline_daily 5577。

## 3. verify_panel_freshness 结果

| 时点 | 通过数 |
|---|---:|
| 修前（12-31） | 6/9 |
| 修行序后 | 6/9（check 4 只剩 2026 日期问题） |
| 回补 raw 后 | **7/9** |

剩余 2 项失败：
| check | 证据 | 说明 |
|---|---|---|
| 2 除权面板最新日期 | `adj_factor_max = 2026-12-14`，expect 2026-12-30 | **新发现 GAP-D15**：`data/adj_factor/all.parquet` 只到 12-14（4116 个日期 vs kline_daily 4127） |
| 5 因子面板结构 | `all_null: uf_gith_resmom_6m, uf_idio20` | 预存（12-28 / 12-14 的结果里就已 FAIL），与 R93 无关 |

## 4. 待办

- GAP-D15：`adj_factor` 停在 2026-12-14 —— 管道 `sync_adj` 日志有跑（"no new factors"），原因待查；回补 adj_factor 涉及复权推导（ex_factor），本轮**未动**（风险高于收益，需单独预注册）。
- check 5 的两列全空列（`uf_gith_resmom_6m` / `uf_idio20`）预存缺口，本轮未处理。
