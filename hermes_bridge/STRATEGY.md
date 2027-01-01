# STRATEGY.md — TSP 定稿策略说明

> 版本：R22 收尾（2026-12-23）｜口径：PIT（R20 定稿）｜引擎：TSP 3018
> 本文所有数字都有落盘产物，路径写在每节末尾。

---

## 1. 一句话定义

**纯多头、无杠杆、允许现金 0–100%；从 248 个技术因子里用「滚动 |IC|」动态选 top-25 加权打分，
在 PIT 指数成分宇宙内选 50 只逆波动加权持有 20 个交易日，用「市场宽度 + 动量」双闸门控制总暴露。**

---

## 2. 当前真实业绩（PIT 口径，R20 定稿）

| 口径 | CAGR | MDD | Sharpe | Calmar | 判定 |
|---|---|---|---|---|---|
| 模拟器 IS 2020-01~2024-12 | **1.28%** | **−26.05%** | 0.164 | 0.049 | 差 |
| 模拟器 OOS 2025-01~2026-12 | **12.27%** | −6.67% | 1.134 | 1.839 | A 档未达 |
| TSP OOS 2025-01-01~2026-12-11 | **17.43%** | −10.17% | 1.10 | 1.71 | MDD 超线 |

**A 档目标 = 年化 15% / MDD ≤ 8% / Calmar ≥ 1.875 → 不达标**
（模拟器 CAGR 差 2.7pp、Calmar 差 0.036；TSP MDD 超 2.2pp）。

全期（2019-01~2026-12）CAGR 仅 **4.24%**、MDD −26.05% —— 长期年化被 IS 段拖到很低。

TSP 明细：682 笔成交、平均暴露 0.5165、胜率 51.47%、Profit Factor **1.53**、`lookahead.status=passed`。

**PIT 逐相位（5 offset）OOS CAGR：11.63% / 19.02% / 10.27% / 10.04% / 10.40%**
—— 均值 12.27%，**5 个相位没有一个达到 15%**，最低 10.04%，最差 MDD −7.97%。
所以连「均值达标」都不成立，不是「差一点点」。

> 产物：`out/r20_pit_final.json`

### 2.1 一个必须正视的反常

**IS 只有 1.28%，OOS 有 12.27%** —— IS 比 OOS 差 11pp，且 IS 的 MDD（−26.05%）是 OOS（−6.67%）的四倍。

原因不是策略在 OOS 变强了，而是**两段的市场结构不同**：
- IS 2020-2024 含 2021 抱团瓦解、2022 熊市、2024 小盘流动性崩盘
- OOS 2025-2026 是牛市

所以 **12.27% 不能外推到熊市**。同一套构造在纯熊市 2026 的独立测试里 5/5 offset 全亏
（−26.6% ~ −39.4%），这不是推测，是实测。

---

## 3. 策略构造（五个部件）

### 3.1 打分腿

```
输入：panel_w20 的 248 个技术因子（TA-Lib 风格，无基本面）
      ↓ 宇宙限制到 PIT asof 快照（~800 只/日）
      ↓ trailing 平均 |IC|（L=120, lag=21，因果）
      ↓ 选 top-25 因子，按 |IC| 加权合成
      ↓ 横截面分位 rank → score
```

**lag=21 是硬约束**：IC 窗口必须切到 `t-21` 之前，否则就是前视。
实测过一次没加 lag 的版本：rank IC 0.110、十分位完美单调、回测 +145.32%；
加 lag 后 IC 0.0069、十分位平坦、回测 −15.98%。**十分位完美单调就是前视指纹。**

### 3.2 宇宙

**PIT（Point-In-Time）指数成分**，不是静态名单。
`universe_pit` = 203 个月度快照 × 800 只（Tushare `index_weight`，asof backward）。

旧版用的静态 813（2026 年 HS300∪CSI500 冻结快照）**非 PIT** —— 那会让 2019 年的回测
用到 2026 年才知道的成分，是幸存者偏差。R20 的 PIT 重做就是因为这个，代价是
CAGR 从 15.54% 掉到 12.27%（−3.27pp）。

### 3.3 持仓与权重

- **M = 50 只**，逆波动加权（`1/vol60`）
- **调仓 20 个交易日**（持有期是平台不是杠杆：10/15/25 日断崖式变差，20~40 日是平台）
- 权重受引擎单票上限约束，需传 `position_policy_params.max_position_pct=0.08`

### 3.4 双闸门（总暴露控制）

```
w[t] = min( 宽度闸(breadth20), 动量闸(mom60) )   , l1 = 0.30
```

- 宽度闸：close > ma20 的股票占比 60 日均值 → 阶梯 {0.65, 0.20} → {1.0, 0.30}
- 动量闸：市场 60 日动量 → 阶梯 {0.00, −0.10} → {1.0, 0.30}

**为什么必须两个**：单一闸门都有死角——宽度漏慢阴跌，动量单独 IS Calmar 仅 0.5~0.67。
取 min 后 IS 0.95~1.11 / OOS 1.83~2.29。这是 R5 唯一 IS/OOS 同向的结构。

闸门只能**开关新仓**，不能每日按 `w[t]` 缩放全组合 —— 这是 TSP 引擎的结构限制，
导致 TSP 实际暴露 0.5165 vs 模拟器目标 0.342，也是 TSP 与模拟器数字不一致的主因。

### 3.5 成本

`fees 0.0002 + slippage 5bps`，往返 0.0014。撮合 `open_t+1`（信号日收盘 → 次日开盘成交）。

---

## 4. 每天怎么用

### 4.1 拿到当日排名

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# 等主管道空闲 + 409 退避，自动重试
../backend/.venv/bin/python scripts/r21_daily_picks.py --top 60 \
    --csv out/picks_$(date +%F).csv
```

输出 CSV：排名 / 代码 / 分数 / 权重 / 行业 / 当日涨跌 / 是否可买。

### 4.2 生成下单指令（只输出，不接券商）

```bash
../backend/.venv/bin/python scripts/final_orders.py
```

输出 `symbol / action / qty_ratio / signal_source / strategy_version / timestamp`，
`qty_ratio` = 目标权重，空仓部分留现金。脚本内含 STALE 检查：打分落后超过 20 个交易日直接报错退出。

### 4.3 操作纪律

- 按排名顺序买，排名靠前的优先
- 每期 50 只，单票权重上限 8%
- 闸门给出 `w=0` 的日子**全现金**，不要硬买

---

## 5. 自动更新链路

| 时刻 | 任务 | 覆盖内容 | 状态 |
|---|---|---|---|
| 05:35 工作日 | `tsp-update.timer` | 上游 `git pull --ff-only` | 已装 |
| 09:10 工作日 | apscheduler `pre_market_instruments` | 维表同步 | 已装 |
| 15:35 工作日 | apscheduler `daily_pipeline` | 行情→adj→enriched→regime | 已装 |
| 15:45 工作日 | `tsp-daily-picks.timer` | 选股排名 CSV | 已装 |
| **16:00 工作日** | **`tsp-factor-refresh.timer`** | **yearly + factor_values 重建** | **待安装** |

**因子层不在主管道里**：`run_now()` 阶段序列没有 `yearly`/`factor_values`，
`rebuild_latest_year` 无 API 端点、无 hook 机制 —— 这是 TSP 的设计缺口，不是配置问题。

安装外部定时器（一次性）：

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/systemd && bash install.sh
```

### 5.1 两个已知的时序/内存坑

1. **409 冲突**：15:45 选股与 15:35 主管道（约 12 分钟）重叠，`run_preset` 被锁拒绝。
   已由 `r21_daily_picks.py` 的「等空闲 + 指数退避」解决。
2. **OOM**：`rebuild_enriched` 是**全量 4114 天**重算，实测两次把 `tsp.service` 顶到
   18.8 GiB 后被 kernel OOM killer 杀掉（22:38:40 / 22:55:18，NRestarts=2）。
   日更脚本已能「被杀后按数据新鲜度恢复」，且 enriched 已最新时跳过该步，但**峰值未降**。

---

## 6. 容量与资金

| 项 | 数值 | 依据 |
|---|---|---|
| 资金下界 | **300 万** | 50 万时 26.3% 标的买不起一手，达成率仅 68.3% |
| 容量上限 | **约 2.4 亿** | 单笔占 25 分位 ADTV 5%；ADTV≥3000 万时 Calmar 保留 65% |
| 候选 ADTV | 中位 1.64 亿 / 25 分位 0.95 亿 | 2025 年实测 |

---

## 7. 因子归因工具（R22 新增）

回答「这个因子是不是 beta/波动率/小市值的复刻」：

```bash
../backend/.venv/bin/python scripts/r22_pure_exposure.py \
    --factor uf_gtja_001 --years 2025 --horizon 1 \
    --styles size,vol,mom --tradable
```

2025 年实测（242 个交易日）：

| 因子 | 组合 | 风格 | 个股残差 | 风格占比 |
|---|---|---|---|---|
| `turnover_rate` | +9.81% | +6.63% | +3.60% | **67.6% → 风格复刻** |
| `uf_gtja_067` | +1.63% | −1.75% | **+3.38%** | −107.7% → 真特异 alpha |
| `uf_gtja_001` | +1.42% | +0.31% | +1.06% | 22.1% → 主要靠个股 |

**用法**：批量扫 433 个 `uf_` 因子，把风格占比 >60% 的剔出投票池。
注意 `mean_r2` 不是因子属性（只由收益和风格决定，2025 年恒为 8.4%），别拿它排序。

> 产物：`AUDIT_R22.md`、`out/r22_batch/*.json`

---

## 8. 已知限制与风险

### 8.1 P0 — 生产脚本仍跑旧口径（未修）

`scripts/final_orders.py` 的 `FINAL_SCORE = "_score_icw_w20.npy"` 是**静态 813 非 PIT** 的分数，
对应 OOS 15.54% / −6.80% / 2.285。而 R20 已判定旧达标不成立，PIT 口径是 12.27% / −6.67% / 1.839。

**即：每天生成的指令来自已被推翻的口径。**

实证两套分数不是同一份数据：

| | 形状 | 非空股票日 | 覆盖 |
|---|---|---|---|
| `_score_icw_w20.npy`（生产在用） | 1927×1337 | **101,561** | 旧静态 813 |
| `_score_r20_pit_k25l120.npy`（PIT） | 1927×1337 | **289,050** | PIT ~800/日 |

共同非空 101,561 个，`max|diff| = 0.680`、`mean|diff| = 0.034` → **数值实质不同，不是同一份缓存**。
PIT 覆盖是旧版的 **2.85 倍**（旧版在大量股票上根本没有分数，等于选股范围被暗中砍掉）。

R11 修的「生产==审计」只保证与 R7 审计一致，**没有跟进 R20 的 PIT 重做**。
修法是用 `_score_r20_pit_k25l120.npy` 替换，但需先确认闸门缓存与新分数同代际。

### 8.2 P1 — OOS 段是牛市，不可外推

见 §2.1。同一构造在纯熊市 2026 实测 5/5 offset 全亏（−26.6% ~ −39.4%）。
**跨 regime 通用性不存在**，这不是「还没调好参数」。

### 8.3 P1 — 行业中性不可做

面板 `factor_values` 与 `instruments.parquet` 均无行业列。
这是**数据缺失**，不得写成「行业中性无效」。

### 8.4 P2 — 只有 h=1 的归因

R22 的纯暴露分解只测了单日持有；20 日持有的前瞻收益重叠会让 t 值虚高，需 Newey-West，未做。

### 8.5 P2 — 容量随 ADTV 门槛衰减

ADTV≥1000 万 → Calmar 保留 83%；≥3000 万 → 65%。不宣称可无限扩容。

---

## 9. 快速体检

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

bash bin/verify              # 209 PASS / 0 FAIL / 1 SKIPED
../backend/.venv/bin/python -m pytest tests -q   # 1205 passed / 3 skipped
../backend/.venv/bin/python scripts/r21_daily_refresh.py --check   # 数据新鲜度
```
