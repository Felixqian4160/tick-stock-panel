# PREREG R88 —— 主线龙头信号（mainline_history.leader_symbol，现有数据源）

- 编号：R88 ｜ 日期：2026-12-30 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/mainline_history/part.parquet`（TSP 已生成，2021–2026；`date/kind/member/leader_symbol/limit_up_count/boards_sum/score/rank`）
  + `data/factor_values` 的 `close`（复权）算未来收益
- 脚本 `scripts/r88_mainline_leader.py` ｜ 产物 `out/r88_mainline_leader.json`

## 0. 为什么

在「只能用现有数据源」的约束下，盘点发现 `mainline_history` 从未进过研究：
它是 TSP 自己算的**当日涨停聚集概念/行业（主线）**，带 `leader_symbol`（当日主线龙头股）与 `score`/`rank`。
这是**股票级**信号（之前只把 regime 当市场状态做过择时，已证伪），全新角度。

## 1. 假设

- **H1**：当日 `rank==1` 的 **concept** 主线（`kind=='concept'`）的 `leader_symbol`，在 t+1 开盘买入持有 20 日，
  是否有正超额？（对比：全池同日等权 20 日收益）
- **H2**：按主线强度 `score`（或 `limit_up_count`）分桶，龙头超额是否更强？

## 2. 口径

- 时间：2021-01-04~2026-12-30（数据覆盖）；**IS 2021–2024 / OOS 2025–2026**
- 收益：`leader_symbol` 的 fwd20 = close[t+20]/close[t]−1（复权 close）
  对照 = 当日 factor_values 全池 fwd20 横截面均值
- 超额 = leader fwd20 − 同日全池均值；报告均值/中位/t/胜率
- 每个交易日至多 1 个龙头（rank==1 concept），去重

## 3. 判定

- **有信号**：IS 与 OOS 超额**同号**且 |t| ≥ 2（IS 训练、OOS 验证）
- 否则路径级失败
