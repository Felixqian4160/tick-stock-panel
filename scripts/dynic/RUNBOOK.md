# 动态 IC 选因子工程 — Runbook

一条命令跑通：IC 矩阵 → score/rank → TSP 资产装配 → 回测 → 审计门禁 → 报告。

> **铁律**：业绩唯一来源是 TSP 引擎（`/api/backtest/strategy/run`）。
> 离线部分只生成输入数据（IC 矩阵、score、rank），绝不自己算收益。

---

## 1. 快速开始

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/scripts
PY=../backend/.venv/bin/python

# 完整跑一个配置（4 个两年区间 + 审计 + 报告）
$PY -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30

# 只跑单个区间
$PY -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30 --segments s2324

# 强制重算（含 IC 矩阵）
$PY -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30 --force

# 只审计已有结果
$PY -m dynic.pipeline audit --cfg w60_K15L250_o0

# 列出已有运行
$PY -m dynic.pipeline list

# 跨配置汇总（所有 cfg 合成一张对比表）
$PY -m dynic.summarize --segments s2324
$PY -m dynic.summarize                 # 全部区间（只有区间齐全的才排链式年化）
```

产物目录：`data/research/dynic_runs/{cfg}/`
- `s1920.json` / `s2122.json` / `s2324.json` / `s2526.json` — TSP 原始回测结果
- `metrics.json` — 结构化指标
- `REPORT.md` — 人读报告

跨配置汇总：`data/research/dynic_runs/SUMMARY.md`

---

## 2. 参数含义

| 参数 | 含义 | 取值 |
|---|---|---|
| `--w` | 因子计算回看窗口（交易日） | 20 / 60 / 120 / 250 |
| `--k` | 每期参与投票的因子数（按 \|mean IC\| 取 top-K） | 任意正整数 |
| `--l` | 估计因子有效性用的 IC 回看窗口 | 任意正整数 |
| `--offset` | 调仓相位（0~19，步长 20 天） | 0~19 |
| `--smooth` | score 因果平滑窗口；1=不平滑 | 1 / 5 / 10 / 20 |
| `--m` | 持仓股票数，同时是排名阈值 | 20 / 30 / 40 |
| `--cap` | 单票仓位上限（占净值比例） | 建议 0.08（≈2.4×1/M） |
| `--max-hold` | 硬性兜底持有天数（防停牌锁死） | 默认 60 |
| `--regime-ma` | 市场 regime 闸门：等权净值 > MA(N) 才持仓 | 0=关闭 / 60 / 120 |

### regime 闸门

```
mkt_ret_t  = 当日全市场等权日收益
mkt_nav    = cumprod(1 + mkt_ret)
regime_on  = mkt_nav > rolling_mean(mkt_nav, N).shift(1)      # 因果
```

关闭日：**输出 `gate=0` 列，`score`/`rank` 一律不动**。

入场信号 = `rank <= M` **AND** `gate >= 1`（引擎的 conditions 是 AND 组合）。
效果：关闭日只**禁止新建仓**，已有持仓照常按 `rank > M` 退出——不清仓。

> 早期版本在关闭日把 `rank` 推到池外（1e9 或 +1000）来阻断入场，但这会同时触发
> `rank > M` 的退出条件 → 强制清仓，且与引擎的单票上限叠加后使排名加权失效。
> 改成独立的 `gate` 列后，入场和退出解耦。

闸门列在 `forward_fill` **之后**应用，否则会被补回历史值。

命名后缀 `_r{N}`（迟滞时 `_r{N}m{M}`），与无闸门产物完全隔离。

> 带闸门的产物必须含 `gate` 列，否则缓存守卫判定为旧文件并重建。

**必须用迟滞。** 裸闸门每天按 MA 判定，1~3 天的短坑也会触发"清仓 → 次日买回"：

| 区间 | 翻转次数 | 关闭段数 | 中位关闭长度 |
|---|---|---|---|
| s1920 | 40 | 20 | 3 天 |
| s2122 | 29 | 15 | 4 天 |
| s2324 | 24 | 13 | **1 天** |
| s2526 | 28 | 15 | 9 天 |

后果（W60 K30 L250 M30，MA60 无迟滞）：中位持仓从 9 天塌到 2~4 天，
s1920 成交 249→394，胜率 63.1%→38.6%，链式年化 **+7.57% → +0.64%**。

`--regime-min-off 5` 表示必须连续 5 天关闭才真正停机，短坑被忽略。

> **单票上限（已修复）**：v0.4.4 (commit `ef7a9c9c`) 把单票上限写死为
> `equity / max_positions`，且削掉的超额不重新分配：
>
> ```python
> target_position_value = equity_before * max_exposure_pct / max_positions
> allocation = min(total_budget * weight, target_position_value, cash, capacity)
> ```
>
> 后果（同一配置、同样 664 笔成交）：收益 +65.92% → +55.82%、
> `avg_exposure` 0.978 → 0.866、max 单票 0.0639 → 0.0333。
>
> **修复**：policy 模式下改用 `position_policy_params.max_position_pct`
> （占权益比例，`0 < x <= 1`）；非法或缺失时退回 `1/max_positions` 旧语义，
> 因此未传该参数的调用方行为完全不变（有测试守护）。
>
> 修复后同一配置：max 单票 **0.0799**、>4% 笔数 **199**、s2324 收益 **+67.49%**。
>
> 排除过的假因（都做过实测对照）：rank 哨兵 1e9 vs +1000（相同）、
> score 置空与否（相同）、入场信号带不带 gate 条件（删掉后仍等权）、
> ext 数据是否写错（A1-A5 全 PASS，磁盘实测正确）。

区分力实测（等权全市场基准，`diag_regime --w 60 --ma 60`）：

| 区间 | 闸门开占比 | 区间净值 | 闸门内净值 |
|---|---|---|---|
| s1920 | 56.2% | +9.7% | +58.0% |
| s2122 | 59.8% | -5.0% | +39.7% |
| s2324 | 42.5% | +4.1% | +60.9% |
| s2526 | 52.2% | +15.9% | +49.9% |

（净值列是等权全市场基准，不是策略业绩；只说明闸门能区分好坏区间。）

**cfg 命名**：`w{W}_K{K}L{L}_o{offset}[_s{smooth}]`，例如 `w60_K15L250_o0_s20`。

### `L<K` 约束与 `--allow-l-ge-k`

`sweep` 默认只保留 `L<K` 的组合（遵守原始规格）。但实测：

- 规格 `K≤50` 联立 `L<K` 后，L 只能取 **10/20/30**，`L≥60` 的组合数为 **0**
- L≤30 时相邻调仓期因子集重叠仅 **7.5%~12%**（每期几乎整套重抽）
- 规格内 s2324 最好 **+7.93%**；L=250 为 **+52.09%**

因此 `sweep` 提供显式开关：

```bash
--allow-l-ge-k     # 放开 L<K；会打印 [warn] 并统计违规组合数
```

`run` 遇到 `L>=K` 也会打印警告但继续执行。
详见 `data/research/window_panels_20261215/SPEC_CONFLICT.md`。

---

## 3. 数据流

```
panel_w{W}/{year}.parquet  (105 基础列 + 433 因子)
        │
        ├─ stage1_ic ──────→ ic_matrix_w{W}_433.parquet   (date × factor)
        │                     IC_d = corr(rank(因子_d), rank(fwd20_d))
        │
        ├─ stage2_score ───→ score_w{W}_daily_K{K}L{L}_o{OFF}[_s{K}].parquet
        │                     每 REBAL=20 天按 |mean IC| 选 top-K，signed IC 加权
        │                     每日输出 score（仅可交易股票）+ rank（可交易池内）
        │
        ├─ stage3_setup ───→ data/ext_data/{cfg}/timeseries/date=*/part.parquet
        │                     + 自定义信号（entry: rank<=M / exit: rank>M）
        │                     + data/strategies/custom/custom_{cfg}_rank_m{M}.py
        │
        ├─ stage4_register → POST /api/custom-signals ×6
        │                     POST /api/strategies/reload
        │
        ├─ stage5_backtest → POST /api/backtest/strategy/run
        │                     策略: position_sizing=policy, up_rank_weight
        │                     成交: entry_fill=exit_fill=open_t+1
        │
        └─ audit ──────────→ A1-A4（数据语义）+ B1-B5（回测结果）
```

---

## 4. 因果合同（不可修改）

### 4.0 训练集 / 测试集（钱先生 2026-12-16 确立）

**2026 是唯一真样本外测试集；训练与参数选择只能用 2025 及之前的数据。**

```python
TRAIN_SEGMENTS = ("s1920", "s2122", "s2324", "s25")   # 参数选择只看这些
TEST_SEGMENTS  = ("s26",)                             # 冻结后只评估一次
```

机制保证（不是靠自觉）：

- `--segments` 默认值就是 `TRAIN_SEGMENTS`，不带参数**碰不到** 2026；
- 显式传 `--segments s26` 会被拒绝，退出码 **3**，且在任何计算之前拦截；
- 确需评估测试集必须写 `--allow-test-set`；
- `s2526` 跨越 2025+2026，**不用于参数选择**（含 2026 会污染选择）；
- `test_train_segments_never_include_2026` 断言训练段区间上界 ≤ 2025-12-31。

违反这条会产生"看起来很好但无法复现"的结论：本工程已有前科——
用含 2026 的 s2526 判断方向估计方式，导致选择被测试集污染。

### 4.1 IC 的 lag

```
IC_d = corr( rank(因子_d) , rank(close_{d+20}/close_d - 1) )
```

第 d 行 IC 需要 `close_{d+20}`，**到 d+20 才可知**。
Stage 2 消费时用 `LAG = 21`（= FWD+1），即决策日 r 最多用到 `r-21` 行。

**违反此条会造成 20 个交易日的前视**，实测后果：
- rank IC 从 0.007 虚增到 0.110
- 十分位从平坦变成完美单调
- 回测从 -15.98% 变成 +145.32%

### 4.2 入场/退出必须同口径

- `score` 只给可交易股票 → 入场只在可交易池内选
- `rank` 也在**可交易池内**计算 → 退出阈值 M 与入场 top-M 一致
- 不可交易股票 `forward_fill` 继承最后已知 rank

**违反后果**：入场在 715 只池内选 top30、退出用 800 只池的 rank → 当天买次日卖，
成交从 406 暴涨到 1583，中位持仓从 14 天掉到 2 天。

### 4.3 退出信号不能靠 null

`rank > M` 对 null 恒为 False。若 ext 缺某股 rank，该股**永不卖出**。
实测 `001227.SZ` 被持有 470 天，孤儿持仓占 2021-2022 亏损的 49.2%。

### 4.4 必须有入场信号守卫

ext 无数据时，引擎会给所有股票相同 score，**按宇宙代码顺序回退选股**。
实测 2019 段买入了 `000001.SZ / 000002.SZ / 000007.SZ ...`（代码顺序前 30 只），
跑出 +72.59% 的假业绩。

`score_min` **拦不住**；唯一有效守卫是入场信号 `rank <= M`（null 比较恒 False）。

---

## 5. 审计门禁

| 编号 | 检查 | FAIL 含义 |
|---|---|---|
| A1 | ext 唯一键 (date,symbol) | 重复行污染排名 |
| A2 | score 空 ⟺ 不可交易 | 会买入不可交易的票 |
| A3 | rank 池内 1..n 连续且与 score 反序 | 排名与打分不一致 |
| A4 | 可交易后 rank 不空 | 退出信号会失效 |
| A5 | gate 列整日一致（全 0 或全 1） | 半开半闭 → 当天买次日卖 |
| B0 | 结果文件的引擎指纹 == 当前引擎 | 旧引擎产物被当成本次结论 |
| B1 | 账本对账 Σpnl == NAV 增量 | 费用或净值算错 |
| B2 | 无同日成交 | 存在同日成交前视 |
| B3 | 最长持仓 ≤ MAX_HOLD+10 | 退出规则失效 |
| B4 | 首笔成交 ≥ ext 起点 | 引擎回退选股 |
| B5 | 存在权重 > 4% 的持仓 | 排名加权被 1/M 钳制 |

任一 FAIL → 退出码 4，结果不可用。

---

## 6. 已知限制

1. **L=250 的暖机成本是 271 个交易日**。IC 矩阵从 2019 起，因此 ext 最早只能到
   **2020-04-14**。`s1920` 区间实际只覆盖 2020-04~12（8.5 个月）。
   要覆盖更早年份必须先扩 IC 矩阵的历史范围。

2. **ST 无法离线复现**。ext 的 rank 用 `close∈[3,300] + amount≥0.5e8 + 剔除次新30日`
   近似 TSP 的 `basic_filter`，不含 ST 过滤，边界上会有少量偏差。

3. **策略文件需要 reload**。TSP 策略注册表只在启动时扫描目录，写完策略文件必须
   `POST /api/strategies/reload`（stage4 已内置）。

4. **回测结果有缓存**。改数据或策略后必须 `force=true`（stage5 默认已开）。

5. **单次长区间可能 OOM**。TSP 后端跑多年区间会累积内存，建议按 2 年分段。

6. **陈旧产物会被识别并重建**。旧脚本 `w60_phase2_score.py` 的 score 文件没有 `rank` 列，
   而 `L<K` 时代的产物还可能带前视。stage2 现在校验两件事：列必须含
   `date/symbol/score/rank`，`.meta.json` 里记录的 `lag` 必须等于 21。不满足就重建。
   stage3 遇到缺列直接返回 2 并提示重跑 stage2，不再抛 `ColumnNotFoundError`。

7. **扫描逐组合隔离**。任何单个组合崩溃（异常/阶段返回码）只记为一行 `status`，
   不中断整批。CSV 的 `status` 列可区分 `ok` / `stageN rc=X` / `exception ...`。

---

## 7. 排错速查

| 现象 | 原因 | 修法 |
|---|---|---|
| `unknown strategy: custom_xxx` | 策略未 reload | `POST /api/strategies/reload` |
| `strategy reload failed: ... must declare only filter` | 策略文件缺 `filter_function` | 检查是否漏了 `filter_history` |
| `信号 id 非法` | id 含大写 | 全小写，`^[a-z0-9_]{1,40}$` |
| `right should be a valid string` | 信号条件 `right` 写成 float | 改成字符串 |
| 回测 0 笔成交 | ext 无数据 / 信号未注册 | 查 ext 分区范围 + 信号注册返回码 |
| 持仓上千天 | rank 为 null | 检查 forward_fill 是否全局 |
| 权重全是 1/M | 未传 `max_position_pct` | `position_policy_params` 加 `max_position_pct` |
| 收益虚高、十分位完美单调 | IC 窗口前视 | 确认 LAG=21 |

---

## 8. 复现性

```bash
# 同一请求重跑，净值曲线必须逐点一致
$PY -m dynic.pipeline run --w 60 --k 15 --l 250 --m 30 --segments s2324
# 再跑一次，比较 data/research/dynic_runs/w60_K15L250_o0/s2324.json
```

已验证：s2324 重跑 702 笔、终值 1,520,888.62 完全一致。

Stage2 的模块实现与原始脚本 `w_param_score_rank.py` 输出**逐字节一致**
（内容 SHA256 相同），可放心替换。

---

## 9. 测试

```bash
cd scripts
../backend/.venv/bin/python -m pytest dynic/tests -q
```

38 个测试，分两层：

**单元测试**（`test_dynic.py`，0.3 秒，纯合成数据）
- 因果合同：把 `[r-LAG, ∞)` 的 IC 改成 ±99 后，决策行 r 的因子选择必须**完全不变**；
  反向对照证明改窗口内 IC 会改变结果（测试不是空转）
- 权重归一化与符号一致性
- 指标数学：CAGR / MDD（含初始 NAV）/ PF / 对账 / 同日成交识别
- 每个门禁的**反例**：逐项篡改后必须 FAIL（防止门禁恒真）
- 失败路径：缺面板 / 缺 IC / 缺 score / TSP 不可用 / 未知区间 → 必须返回码，不抛 traceback

**集成测试**（`test_integration.py`，2.4 秒，真实产物）
- 真实账本收益/成交数/对账/最长持仓/权重上限
- 真实 ext 的 A1-A4 语义
- ext 起点必须晚于 IC 暖机完成日

### 诊断工具

```bash
# L 对因子选择稳定性的影响（解释业绩落差的第一站）
../backend/.venv/bin/python -m dynic.diag_l_stability --w 60 --k 15,30 --l 20,60,120,250
```

输出相邻调仓期 top-K 因子集的 Jaccard 重叠与权重 L1 距离。
重叠低 = 每期换一套因子 = 投票无共识 = 业绩是噪声。

实测（W=60）：

| K | L=20 | L=60 | L=120 | L=250 |
|---|---|---|---|---|
| 15 | 0.075 | 0.233 | 0.392 | 0.521 |
| 30 | 0.091 | 0.288 | 0.440 | 0.598 |

**结论：L 必须足够长才能估准 mean IC。L<60 的配置不要再跑。**

---

## 10. 目录

```
scripts/dynic/
├── __init__.py
├── stage1_ic.py          # 任意 W 的 IC 矩阵
├── stage2_score.py       # 滚动IC选因子 → score/rank
├── stage3_setup.py       # ext + 信号 + 策略
├── stage4_register.py    # 注册信号 + reload 策略
├── stage5_backtest.py    # TSP 回测 + 指标
├── audit.py              # 审计门禁
└── pipeline.py           # 编排器

data/research/window_panels_20261215/
├── panel_w{20,60,120,250}/{year}.parquet
├── ic_matrix_w{W}_433.parquet
└── score_w{W}_daily_K{K}L{L}_o{OFF}[_s{K}].parquet

data/ext_data/{cfg}/timeseries/date=*/part.parquet
data/user_data/custom_signals/{cfg}_rank_{entry,exit}_m{M}.json
data/strategies/custom/custom_{cfg}_rank_m{M}.py
data/research/dynic_runs/{cfg}/{REPORT.md, metrics.json, s*.json}
```

## 一键验收

工程是否"能正常运行"由一条命令自证，不靠人肉逐项检查：

```bash
bash scripts/dynic/verify.sh          # 快速验收 (~20s, 11 项)
bash scripts/dynic/verify.sh --full   # 含完整引擎测试套件 (~3min, 12 项)
```

覆盖: 服务健康 / 策略重载 / 生产数据完好 / 编译 / 902 个策略文件语法 /
仓位策略注册 / dynic 与引擎单元测试 / list-audit-summarize 三个子命令。
退出码 0 = 全部通过。

### 仓位策略（动态仓位）

`data/user_data/position_policies/*.py`，id 必须匹配 `^up_[a-z0-9_]{1,40}$`
（无 `up_` 前缀会被**静默跳过**，只在 list_policies 的 errors 里体现）。

契约: `def compute(ctx) -> PositionSizingResult(weights, budget_scale)`。
`ctx.selected` 是 `tuple[Candidate]`，**Candidate 是 frozen dataclass 不可下标**
（用 `cand.symbol`，不是 `cand[0]`）。

内置 `up_vol_target_rank_weight`: 排名加权 + 按实现波动率缩放总预算，
`budget_scale = clamp(target_vol / 年化波动, min_scale, 1.0)`，1.0 封顶不加杠杆。

```bash
python -m dynic.pipeline run --w 250 --k 30 --l 250 --m 30 \
  --position-policy up_vol_target_rank_weight --policy-target-vol 0.20 \
  --segments s25
```

非默认仓位策略会自动给运行目录加后缀（`_vol_target_rank_weight_tv20`），
不覆盖已冻结的基线产物。
