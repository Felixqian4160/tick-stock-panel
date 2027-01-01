# ROUND R98 — adj_factor 的 date 列为 null（GAP-D15 根因）+ freshness 8/9

## 1. 根因（真实缺陷）

- `data/adj_factor/all.parquet` 里 **2026-12-15 之后的 74 行 `date` 与 `adj_factor` 列为 null**
  （`trade_date` / `ex_factor` 正常）。
- 根因：`backend/app/services/kline_sync.py::_align_adj_factor_frame` 只 select
  `["symbol","trade_date","ex_factor", *ADJ_DETAIL_COLS]` → **丢掉了 `date` 与 `adj_factor`**；
  合并时 `pl.concat([existing, new_data], how="diagonal")` → 新行这两列为 null。
- 影响：`verify_panel_freshness.py` check 2 读 `date` → 判「除权面板停在 12-14」；
  `r14_expanded_backtest.py` 等按 `date` 过滤的消费者会漏掉这些行。
  **`_apply_adj_factor` 用的是 `trade_date`，复权未受影响**。

## 2. 修复（项目层一次性）

- `scripts/r98_fix_adj_date.py`：`date` ← `trade_date`（旧行 100% 满足 date==trade_date）；写前备份 `.backups/r98_adj_date/`；除 date 外所有列逐位不变校验。
- 结果：**date null 74 → 0**；`adj_factor` 列仍 74 个 null（**GAP-D16**，不臆造）。
- `verify_panel_freshness`：**7/9 → 8/9**（仅剩 check 5）。

## 3. 剩余失败：check 5（预存）

- `all_null: uf_gith_resmom_6m, uf_idio20` —— 两列**所有年份 non-null 率都是 0.0**（2023–2026 实测）；
  两列都有公式（`uf_idio20` 用 rolling_std(20)；`uf_gith_resmom_6m` 用 shift(21)/shift(126)）却产出全空 → **GAP-T7**，本轮不修。

## 4. 待上游修

- `_align_adj_factor_frame` 的丢列问题需在 TSP 上游修（本轮未改 backend 代码）；否则**每天新同步的除权事件行都会再次出现 date=null**。
