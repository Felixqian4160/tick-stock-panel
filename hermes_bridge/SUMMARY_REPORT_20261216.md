# Hermes→TSP 桥接器 · 第二轮迭代总结报告

- 项目：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
- 时间：2026-12-16
- 结论：**阶段 A、阶段 B 全部完成并通过门禁；阶段 C 按任务规则不执行**
- 最终验收：`bash bin/verify` → **12 PASS / 0 FAIL / 1 显式 SKIP，EXIT=0，无 traceback**

---

## 一、门禁与结论摘要

| 阶段 | 状态 | 门禁证据 |
|---|---|---|
| A 桥接器可靠性（A1–A5） | ✅ 完成 | 9→12 项验收全 PASS；测试 31→43 全绿 |
| B 信号有效性回测（B1–B3） | ✅ 完成 | `signal_backtest.csv` 124 行；结论「MDD≤15% 无解」+ top10 差距 |
| C 有限进化 | ⏹ 不执行 | 规则为「仅当 B 有候选子集时执行」，B 无候选 |

**一句话结论**：桥接器可靠性补强到位且可审计；但库内可回测的 17 个信号中，
**没有任何一个**能达到「MDD≤15% 且样本外 Sharpe>1」，最好者 MDD 仍 -32.0%、OOS Sharpe 0.20。

---

## 二、阶段 A：桥接器可靠性

| 要求 | 实现 | 可审计证据 |
|---|---|---|
| **A1** 守卫阈值配置化 + 双条件 | `GuardConfig(hit_threshold=0.90, min_discrimination=0.002, lookback_days=10, min_universe=30)`；剔除需**同时**满足高命中率**与**区分度不足；区分度=命中组−非命中组次日收益均值差（近 10 个已完成交易日） | `out/guard_report.json`（39KB）：逐信号 命中率/区分度/是否剔除/原因 + 命中率分位数分布（min/p25/median/p75/max + 剔除组 min/mean/max） |
| **A2** 方向词表版本化 | `WORDLIST_VERSION = 2026-12-16.1`；`classify()` 返回 (side, status)，status 6 类；unclassified 与 known_undirected **分桶不合并** | `out/unclassified_signals.json`：未分类 0、已知无方向 2（`cash_slot_t1`、`volume_surge`）；verify **显式打印 id 清单**而非只报计数 |
| **A3** 实盘持仓集成测试 | 2 个真实链路测试，含 25% 单票持仓 | 卖出=实际持仓、买入≤20%、冲突卖出优先、同标的只卖一次，四条在一次运行中同时断言 |
| **A4** need_tsp + 离线显式 skip | `pytest.ini` 注册标记；7 个集成测试打标；verify 先探 TSP `/health` | 离线时 `-m "not need_tsp"` 并输出 `SKIPPED … 原因`，不静默通过 |
| **A5** Hermes 版本断言 | `scripts/collect_env.py`，缓存 7 天（`hermes --version` 实测 1m19s） | `out/env.json`：Hermes `1.0.3+50.ge30b7dc.dirty` / TSP `0.4.4` / health=true |

测试规模：**31 → 43**（新增 5 守卫 + 1 小样本回归 + 2 实盘持仓 + 4 子集）。
指令契约未改动，`--print-schema` 的 required 字段与首轮完全一致。

---

## 三、阶段 B：信号有效性回测

### 3.1 方法（与约束的冲突已裁定，见 `ASSUMPTIONS.md` CONFLICT-1）

| 项 | 取值 |
|---|---|
| 数据源 | **只读** `data/factor_values/YYYY.parquet`（813 只池 / 102.3 万行 / 2020-01-02~2026-12-11） |
| 信号求值 | 本工程按信号定义**向量化求值**（TSP 的 `signal_*` 只存在于 HTTP 响应，未落盘） |
| 模拟器 | 自实现 cohort 平均法；fees 0.0002 + slip 5bps 往返、`close_t`、T+1、单 cohort ≤20 只 |
| 5-offset | `bar_index % 5 == offset` 才开仓，**5 相位取均值**，不取最优相位 |
| 窗口 | IS 2020-01-01~2024-12-31；OOS 2025-01-01~2026-12-16 |
| 运行耗时 | 2.1 秒（124 信号 × 5 相位） |

**为什么不用 TSP 的 `BacktestService`**：`services/backtest.py:242` 调 `_persist()` 写
`data/backtest_results/*.parquet`（违反只读）；进程内调用只支持 12 个内置信号且
3 只股票耗时 1m46s。三条引擎路径的实测对比见 `ASSUMPTIONS.md`。

### 3.2 结论：MDD≤15% 无解

| 指标 | 最好值 | 中位 |
|---|---|---|
| MDD | **-32.0%**（macd_golden） | -38.7% |
| 样本外 Sharpe | **0.20** | — |
| 全期 CAGR | 7.08% | — |

TOP10 最近（gap = MDD 超出比例 + Sharpe 不足量）：

| # | 信号 | side | MDD | OOS Sharpe | MDD 超出 | Sharpe 差 | gap |
|---|---|---|---|---|---|---|---|
| 1 | macd_golden | buy | -32.0% | 0.20 | 17.0pp | 0.80 | 1.931 |
| 2 | ma_golden_5_20 | buy | -32.8% | 0.02 | 17.8pp | 0.98 | 2.165 |
| 3 | ma20_breakout | buy | -36.1% | 0.15 | 21.1pp | 0.85 | 2.260 |
| 4 | ma5_breakdown | sell | -37.5% | 0.16 | 22.5pp | 0.84 | 2.340 |
| 5 | ma10_breakout | buy | -37.6% | 0.14 | 22.6pp | 0.86 | 2.361 |

> 差距不是"差一点"：即使最优信号 MDD 仍超 17pp、样本外 Sharpe 差 0.80。
> 这与既有结论一致——**纯多头股票组合存在 MDD 结构性下限**，靠单个技术信号无法突破。

### 3.3 覆盖率披露（最重要的限制）

| 项 | 数量 |
|---|---|
| 库内启用信号 | 124 |
| **可评估** | **17** |
| 不可评估 | 107 |
| CSV 行数 | 124（不可评估行 `evaluable=False` + `reason`） |

107 个不可评估信号的条件引用 `ext_w60_K15L250_o0_*`、`ext_w250_K30L250_o0_*` 等
**ext 研究表产物，这些表在系统中已不存在**（`data/ext_data/` 现存 dyn_ic_score、
dynic_dims4、dynic_dims4m、dynic_veto20、ext_auction_scan 等，无窗口变体表）。
它们既无法回测，也**永远不会在实盘触发**。此事实已写入 `validated_signals.json.coverage`。

### 3.4 卖出信号的正确口径

首版把卖出信号当买入回测（`macd_dead` 因此排到 OOS 第一）——语义错误。
修正为：买入信号 → `entry`（命中建仓）；卖出信号 → `exit_overlay`（命中即规避，
在未命中标的中建仓，衡量规避价值）；无方向信号 → `reference`（仅参考，不参与筛选）。
当前分布：8 entry / 7 exit_overlay / 2 reference。

---

## 四、本轮修出的 5 个真实缺陷（每个都补了回归测试）

1. **A1 守卫误杀小样本宇宙**：单标的时命中率恒 100%，合法「跌破MA10」被当恒真剔除 →
   增加 `min_universe=30`，低于该规模守卫不生效并在报告中写明原因。
2. **stat 键重命名未同步测试**：`excluded_ambiguous_signals` → `excluded_undirected_signals`。
3. **B1 卖出信号语义错误**：见 3.4，改为 `exit_overlay`。
4. **Hermes CLI 自检退化**（>590s，环境问题）→ 主检查改为 **MCP stdio 直连（2 秒、确定性）**，
   `hermes mcp test` 降级为可选慢检查、超时显式 SKIP 并说明原因。
5. **B1 `global` 声明位置错误**（`name used prior to global declaration`）→ 改为参数传递。

---

## 五、约束遵守

| 约束 | 状态 |
|---|---|
| 不引入无关依赖 | ✅ 回测跑 backend venv（polars/numpy 已在其中），`requirements.txt` 未改 |
| 复用 ruff + `backend/pyproject.toml` | ✅ `All checks passed!` |
| 每修一个 bug 补回归测试 | ✅ 5/5 |
| 回测样本外/无偏 | ✅ IS/OOS 分离、5 相位均值、不取最优 |
| 不改 TSP 源码/数据，仅只读 | ✅ 仅读 parquet 与 `GET /api/custom-signals`；未调 `run_preset` 与任何写盘回测接口 |
| 只改 `hermes_bridge/` 内文件 | ✅ |
| 不自动下单、不接券商 | ✅ 指令仍只输出 |

---

## 六、产物清单

| 文件 | 大小 | 内容 |
|---|---|---|
| `out/guard_report.json` | 39 KB | A1 守卫报告 + 命中率分布 |
| `out/unclassified_signals.json` | 575 B | A2 未分类 / 已知无方向清单 |
| `out/env.json` | 733 B | A5 环境与 Hermes 版本 |
| `out/signal_backtest.csv` | 26 KB | B1 124 行 × 41 列（含 `oos_sharpe_o0..o4`、`is_sharpe_o0..o4`） |
| `out/validated_signals.json` | 8 KB | B2/B3 结论、top10 差距、覆盖率 |
| `ASSUMPTIONS.md` | — | 6 个冲突裁定（含引擎路径实测对比） |
| `SIGNAL_BACKTEST_REPORT.md` | — | 阶段 B 完整报告 |
| `SUMMARY_REPORT_20261216.md` | — | 本报告 |

新增脚本：`scripts/backtest_signals.py`（B1/B2/B3）、`scripts/collect_env.py`（A5）、
`scripts/probe_mcp.py`（快速 MCP 握手）、`scripts/fetch_panel.py`（HTTP 取数，已弃用保留）。

## 七、复现

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
bash bin/verify                                          # 12 PASS / 0 FAIL / 1 SKIP，exit 0
.venv/bin/python -m pytest tests -q                      # 43 passed
../backend/.venv/bin/python scripts/backtest_signals.py   # ~2s
```

## 八、已知限制（必须随结论一起引用）

1. **覆盖率 17/124**：107 个信号依赖已删除的 ext 研究表，不可回测也不可实盘触发。
2. **引擎口径偏差**：B1 不是 TSP `BacktestService`，是自实现模拟器 + TSP 面板数据与同口径成本；
   两者数字不可直接互相比较。
3. **未做容量与流动性约束**：cohort 等权 20 只，未施加 ADTV 限制。
4. **`hermes mcp test` 当前不稳定**：环境侧 Hermes 自检退化，已用 stdio 直连替代验证。
5. **阶段 C 未执行**：无候选子集，任何"进化"都缺少适应度基线。
