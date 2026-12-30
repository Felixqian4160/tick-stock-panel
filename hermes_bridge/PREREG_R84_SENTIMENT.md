# PREREG R84 —— 情绪类因子（因子全景图 09 类，当前 0 条）

- 编号：R84 ｜ 日期：2026-12-30 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/factor_values/{2019..2026}.parquet` 已有列（无需新数据）
- 脚本 `scripts/r84_sentiment.py` ｜ 产物 `out/r84_sentiment.json`

## 0. 为什么

《量化因子 12 类全景图》对照（`FACTOR_PANORAMA_COVERAGE.md`）：12 类里「09 情绪」是**唯一有数据但 0 条因子**的类
（另类 0 条但无数据源）。全景图说「情绪 > 80 或 < 20 往往走向反转」。

## 1. 6 个候选（全部取面板已有列，**不改定义**）

| id | 列 | 含义 | 预期方向 |
|---|---|---|---|
| S1 | `turnover_z_60d` | 换手率 60 日 z 分 | 过热 → 反转（负） |
| S2 | `turnover_ratio_5d` | 5 日换手变化 | 未知 |
| S3 | `limit_up_count_20d` | 20 日涨停次数 | 过热 → 反转（负） |
| S4 | `consecutive_limit_ups` | 连板数 | 过热 → 反转（负） |
| S5 | `vol_ratio_10d` | 10 日量比 | 未知 |
| S6 | `amplitude` | 振幅 | 未知 |

## 2. 评估口径（与 r31_eval_dataset 的 tsp.factor_eval.v1 一致）

- fwd = close[t+20]/close[t]−1（复权 close，同 `close` 列）
- 逐日横截面 spearman IC，≥30 只
- 窗口：train_2020_2024 / oos_2025_2026 / holdout_2026
- ICIR = mean(IC)/std(IC)（日度 IC）

## 3. 判定（跑前写死）

- **正向候选**：|IC| ≥ 0.02 **且** 三窗口 IC 同号 → 可入面板（方向按符号）
- 否则记路径级失败（这条类目仍为「有数据但无有效因子」）

## 4. 诚实披露

- 这些都是**面板里已有的列**（不是新数据）；若有效，说明只是「没被当因子测过」，不是新 alpha 源。
- 历史黑名单：一字板/主力资金属伪 alpha（H4e/H8），连板类要特别小心。
