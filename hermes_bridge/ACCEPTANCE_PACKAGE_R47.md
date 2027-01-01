# ACCEPTANCE_PACKAGE_R47 —— 闭环模拟交易（TSP paper execution）

> 分支 `feature/r28-build-optimize`。本轮新增验收包第 **15 项**（闭环模拟交易记录）。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

- `tests/test_r47_paper_loop.py` **8 passed**：L1 时间锁语义 / L2 反向控制必须存在 /
  L3 闭环完整性（买卖笔数相等、卖出后空仓、FIFO 回合）/ L4 成交价 ≈ raw_open（<0.2%）/
  L5 台账归属必须是 `app.strategy.paper` / L6 差异必须由暴露解释（残差 <1pp）/
  L7 覆盖局限必须披露。
- 实跑：`pytest tests/test_r47_paper_loop.py -q` → **8 passed**。

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 模拟账户 | `acc_r47loop`（新建，初始 1,000,000.00） |
| 引擎 | **`app.strategy.paper`（TSP 自身 paper 引擎，非自建账本）** |
| 决策日 | 2025-12-24（收盘后 15:30 决策） |
| 数据截止 | `data_asof = 2025-12-24`（时间锁校验通过） |
| 买入成交日 | 2025-12-25（`next_open`，成交价 = 当日 raw_open + 5bps 滑点） |
| 监测区间 | 2025-12-25 → 2026-01-23（20 个交易日，逐日 `settle_day` 推进净值） |
| 卖出决策日 / 成交日 | 2026-01-22 / 2026-01-23 |
| 运行时间 | 约 3 s（含 20 次 `settle_day`） |
| 核心生产 LOC | 135,535（backend/app，本轮未改 TSP 核心） |
| 本轮新增代码 | `scripts/r47_paper_loop.py` 13.5 KB + `tests/test_r47_paper_loop.py` 5.5 KB |

## 3. 策略候选表

本轮不产生新策略候选（闭环是**执行验证**，不是策略研发）。
沿用 R44/R45 的 20 条候选结论；本轮用的是同一份 `_score_icw_w20_u0` 复合分。

## 4. 回撤硬约束对照表

本轮无新策略，不适用。闭环期净值最低点 995,789.37（−0.42%），区间最大回撤未单独统计
（**本轮未度量**：区间仅 20 个交易日且无调仓，回撤指标无统计意义）。

## 5. 非 ok 分布表

| 项 | 结果 |
|---|---|
| 下单失败 | **0 笔**（9/9 成功） |
| 成交失败 | **0 笔**（买入 9/9、卖出 9/9 全部成交） |
| 过期单 | **0** |
| 被跳过标的 | **1**（688256.SH，单价 1326.2 元，98,000 元买不起 1 手）→ 属整手约束，非错误 |
| 停牌/涨跌停 | 本轮未触发 |

## 6. 非有限 IC 因子清单

本轮不计算因子 IC，无新增。沿用既有清单。

## 7. 权威口径声明

- **台账权威 = TSP 自身 `data/paper/accounts/acc_r47loop/`**，本脚本只驱动、不复制。
- 成交价权威 = 引擎 `next_open` 语义（成交日 `raw_open`）+ 账户滑点 5bps。
- 净值权威 = `paper.load_nav()` 定版序列（TSP 每日结算写入）。

## 8. bug → 测试映射表（本轮新增 2 个已确认 bug）

| bug | 现象 | 根因 | 测试 |
|---|---|---|---|
| **B1 时间锁判定写反** | dry-run 报 `FATAL: 时间锁未拦住越界数据`，但机制其实正常 | `check()` 返回「是否放行」，我按「是否拒绝」用，`if not` 反了 | `test_L1_timelock_accepts_past_rejects_future` / `test_L2_negative_control_present_and_rejected` |
| **B2 `read_daily_bar` 参数类型错** | 传 `date` 对象，函数内部还会再 `fromisoformat` | 该函数第 4 参是 `str` | `test_L4_fill_price_near_raw_open`（跑通即覆盖） |

复现：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r47_paper_loop.py -q`

## 9. 数据正确性指标

| 指标 | 值 |
|---|---|
| 买入成交 | **9 笔**，成交价全部 ≈ 成交日 raw_open（滑点 5bps 内） |
| 卖出成交 | **9 笔**，同上 |
| 持仓归零 | ✅ `positions_after = {}` |
| 现金终值 | **1,108,853.28** |
| FIFO 回合 | **9 个**，持有天数 29 天 |
| 时间锁 | 接受 **1**（score_matrix）/ 拒绝 **1**（反向控制，越界 2025-12-25） |
| 越界拒绝日志 | `out/r47_timelock_rejects.jsonl` 1 条 |

## 10. 数字自更正留痕（累计 28 处，本轮新增 1 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 28 | dry-run 报「时间锁未拦住越界数据，机制失效」 | 机制**正常**，越界已被拒 | 把 `check()` 的「是否放行」当成「是否拒绝」，`if not` 写反 |

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **完整闭环必须靠引擎回放** | 已跑通一轮，但 `created_at` = 回放时刻（2026-12-26），非 2025-12-24 | TSP 只前向推进：`created_at = _now_iso()`，且 `custom/paper_execution/service.py:260` 明确「不回放历史信号」 | 产物 `caveats` 已披露 | 不冲突：这是框架设计，不是缺陷 | 若需真实前向闭环，等实盘每日运行累积（下一轮可开 2026-12-28 起的前向账户） |
| **T+1 约束未验证** | 回放时 `_available_of` 按真实今天算 → 恒为「全部可卖」 | 同上 | 产物 `caveats` 已披露 | — | 前向账户每日运行即可自然验证 |
| **与同口径回测差 −4.09pp** | paper +10.89% vs 回测 +14.98% | **已解释**：paper 实际暴露仅 **71.44%**（整手取整 + 1 只高价股被跳过），缩放后回测 = 10.70%，残差 **+0.19pp**（滑点/佣金/印花税） | `test_L6_gap_explained_by_exposure` 锁死 <1pp | — | 若要贴近满仓，需提高单票预算或允许现金再分配（下一轮） |

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：T+1 可卖数量约束（回放口径下恒通过）。
- **未验证**：涨跌停排队（本轮无触发）。
- **未验证**：停牌顺延（本轮无触发）。
- **未验证**：分红送转（区间内若有除权，`settle_day` 会处理，但本轮未逐项核对）。
- **未验证**：真实前向闭环（需等实盘日期推进）。
- **未覆盖**：只跑了 1 轮 20 个交易日；不是统计意义上的多轮验证。
- 本轮产物为**执行链路证据**，不是 alpha 证据；不得用它替代样本外回测。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r47_paper_loop.py --dry-run --account acc_r47loop
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r47_paper_loop.py --submit --account acc_r47loop
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r47_paper_loop.py -q
```
