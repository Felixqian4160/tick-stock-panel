# 阶段 B 报告：信号有效性回测（5-offset 无偏）

- 生成时间：2026-12-16
- 数据：`data/factor_values/YYYY.parquet`（只读），813 只池，2020-01-02 ~ 2026-12-11，102.3 万行
- 口径：IS 2020-01-01~2024-12-31 / OOS 2025-01-01~2026-12-16；hold=20，单 cohort 最多 20 只，
  fees 0.0002 + slippage 5bps 往返；5 相位（`bar_index % 5 == offset`）取均值，不取最优相位
- 引擎披露：**不是 TSP 的 `BacktestService`**（该路径会写盘，且只支持 12 个内置信号），
  详见 `ASSUMPTIONS.md` CONFLICT-1

## 结论（一句话）

**MDD<=15% 无解。** 17 个可评估信号中，**没有任何一个**同时满足「MDD≤15% 且样本外 Sharpe>1」；
最接近的 `macd_golden` 仍有 **MDD -32.0%（超出 17.0pp）**、**OOS Sharpe 0.20（差 0.80）**。
**阶段 C 未执行**（按任务规则，无候选子集即不进入进化）。

## 覆盖率（必须披露）

| 项 | 数量 |
|---|---|
| 库内启用信号 | 124 |
| **可评估** | **17** |
| 不可评估 | 107 |
| CSV 行数 | 124（含不可评估行，`evaluable=False` + `reason`） |

不可评估原因：这 107 个信号的条件引用 `ext_w60_K15L250_o0_*`、`ext_w250_K30L250_o0_*` 等
**ext 研究表产物**，这些表在系统中已不存在（`data/ext_data/` 现存 dyn_ic_score / dynic_dims4 /
dynic_dims4m / dynic_veto20 / ext_auction_scan 等，无窗口变体表）。
因此它们既无法回测，也永远不会在实盘触发——这一点已写进 `out/validated_signals.json.coverage`。

## 回测口径（卖出信号不按买入测）

| test_mode | 数量 | 含义 |
|---|---|---|
| `entry` | 8 | 买入信号：命中即建仓 |
| `exit_overlay` | 7 | 卖出信号：命中即**规避**（在未命中标的中建仓，衡量规避价值） |
| `reference` | 2 | 无方向信号（`cash_slot_t1`/`volume_surge`），仅参考、不参与筛选 |

> 首版曾把卖出信号当买入回测，导致 `macd_dead` 排到第一（语义错误）；已修正并记入本报告。

## 结果分布（17 个可评估信号）

| 指标 | 最好 | 中位 |
|---|---|---|
| MDD | **-32.0%**（macd_golden） | -38.7% |
| 样本外 Sharpe | **0.20**（macd_golden） | — |
| 全期 CAGR | 7.08%（macd_golden） | — |
| 建仓次数（IS） | 310 ~ 336 | — |

买入信号前三：

| signal_id | CAGR | MDD | Sharpe | OOS Sharpe | 建仓次数 |
|---|---|---|---|---|---|
| macd_golden | +7.08% | -32.0% | 0.51 | +0.20 | 332 |
| ma5_breakout | +4.00% | -38.7% | 0.33 | +0.18 | 336 |
| ma20_breakout | +4.60% | -36.1% | 0.38 | +0.15 | 334 |

## 最接近的 TOP10（gap = MDD 超出比例 + Sharpe 不足量）

| # | signal_id | side | MDD | OOS Sharpe | MDD 超出 | Sharpe 差 | gap |
|---|---|---|---|---|---|---|---|
| 1 | macd_golden | buy | -32.0% | 0.20 | 17.0pp | 0.80 | 1.931 |
| 2 | ma_golden_5_20 | buy | -32.8% | 0.02 | 17.8pp | 0.98 | 2.165 |
| 3 | ma20_breakout | buy | -36.1% | 0.15 | 21.1pp | 0.85 | 2.260 |
| 4 | ma5_breakdown | sell | -37.5% | 0.16 | 22.5pp | 0.84 | 2.340 |
| 5 | ma10_breakout | buy | -37.6% | 0.14 | 22.6pp | 0.86 | 2.361 |
| 6 | n_day_high | buy | -37.7% | 0.13 | 22.7pp | 0.87 | 2.382 |
| 7 | ma5_breakout | buy | -38.7% | 0.18 | 23.7pp | 0.81 | 2.393 |
| 8 | ma10_breakdown | sell | -38.4% | 0.14 | 23.4pp | 0.86 | 2.420 |
| 9 | ma20_breakdown | sell | -38.9% | 0.13 | 23.9pp | 0.87 | 2.466 |
| 10 | macd_dead | sell | -39.4% | 0.13 | 24.4pp | 0.87 | 2.494 |

**差距解读**：即使最接近的信号，MDD 仍超目标 17pp、样本外 Sharpe 差 0.80。
这不是"差一点"，而是**纯多头股票组合的结构性下限**——与既有结论一致
（纯多头下 MDD≤15% 与年化 20% 不可同时达成，见 REPORT.md）。

## B3：候选子集开关

- `out/validated_signals.json` 已生成，`solution_found=false`，`candidates=[]`，含 `top10_closest` 与差距
- planner/runner 新增 `signal_subset`：默认 `None` = 全量（**原有行为不变**）
- CLI：`--signal-subset out/validated_signals.json`
  - 子集为空时**显式报错**（exit 2）并提示"如需按全量运行请去掉 --signal-subset"，不静默产出 0 条
- 测试：`tests/test_signal_subset.py`（4 个：子集生效 / 默认全量 / 空子集报错 / 解析）

## 产物

| 文件 | 说明 |
|---|---|
| `out/signal_backtest.csv` | 124 行 × 41 列，含 signal_id/CAGR/MDD/Sharpe/trades/sample_out + `oos_sharpe_o0..o4`、`is_sharpe_o0..o4` |
| `out/validated_signals.json` | 筛选结论、候选、top10 差距、覆盖率 |
| `out/cache/` | 未使用（改用 parquet 直读，无需 HTTP 缓存） |

## 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/backtest_signals.py     # ~2 秒
bash bin/verify                                            # 12 PASS / 0 FAIL / 1 SKIP
```
