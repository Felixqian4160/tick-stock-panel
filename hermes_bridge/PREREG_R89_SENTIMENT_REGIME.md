# PREREG R89 —— 涨停板情绪指标（regime_history）对市场未来收益的预测力

- 编号：R89 ｜ 日期：2026-12-30 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/regime_history/part.parquet`（2021–2026，1453 日，31 列）
  + `data/factor_values` 的 `mkt_ret_1d`（全市场等权日收益）
- 脚本 `scripts/r89_sentiment_regime.py` ｜ 产物 `out/r89_sentiment_regime.json`

## 0. 为什么

「只能用现有数据源」下，`regime_history` 的涨停板情绪字段（`seal_rate` 封板率、`broken_limit` 炸板、
`promo_rate` 晋级率、`max_consecutive` 最高连板、`score`、`phase`、`speculation_score` 等）此前没被单独测过。

## 1. 假设（单变量，每个字段一条）

对 `regime_history` 的 31 列逐列测：该列与**未来 5 日 / 20 日全市场收益**（`mkt_ret_1d` 复合）的关系
（Pearson 相关 + 符号，IS 2021–2024 / OOS 2025–2026）。

## 2. 口径

- 未来收益：`fwd5 = prod(1+mkt_ret_1d[t+1..t+5])−1`，`fwd20` 同理（用 shift，因果）
- 逐列：全样本 corr(col, fwd) ；分 IS/OOS
- 31 列同时检验 → **BH-FDR q=0.10**

## 3. 判定

- **有信号**：IS 与 OOS 的 corr 同号，且 IS |corr| ≥ 0.05 且 OOS |corr| ≥ 0.05 且 BH 拒绝
- 否则记录路径级失败
