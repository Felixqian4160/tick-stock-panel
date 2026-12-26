# R38 预注册：行为数据路线（龙虎榜 / 机构席位 / 两融 / 大宗交易）

> 本文件在**看到任何行为数据 OOS 结果之前**冻结；跑完后只追加「结果」一节，
> 不改判据、不改参数、不改区间、不新增假设。
> 前情：R34 基本面 PIT、R35 估值、R36 业绩快报、R37 业绩预告 —— 四轮 40 条全部否证。
> 用户 2026-12-26 指示：「C 数据可以；B 的数据可以用爬虫 / 免费数据源，不需要采购」。

## 0. 为什么走行为数据

前四轮的共同特征是「**慢变量 + 全体覆盖**」：财务口径（季频）、估值（日频但截面平缓）、
快报/预告（事件稀疏）。它们的失败一致指向：**A 股截面 alpha 不来自「公司好不好」，
而可能来自「谁在买」**。行为数据恰好是唯一还没试的维度，且免费档即可获得。

## 1. 数据可得性（2026-12-26 实测，全部免费档）

| 接口 | 每日行数（2025-01-10） | 历史深度 | 可用 |
|---|---:|---|---|
| `top_list` 龙虎榜每日上榜 | 86 | 2019-01-10 起有 | ✅ |
| `top_inst` 龙虎榜机构/营业部席位明细 | 860 | 2019 起有 | ✅ |
| `margin_detail` 两融明细 | 3,983 | 2019 起有 | ✅ |
| `block_trade` 大宗交易 | 92 | 2019 起有 | ✅ |
| `stk_surv` 机构调研 / `hm_detail` 游资 / `ccass_hold` / `stk_factor_pro` | — | — | ❌ 无权限 |

字段（实测）：
- `top_list`：`trade_date, ts_code, name, close, pct_change, turnover_rate, amount,
  l_sell, l_buy, l_amount, net_amount, net_rate, amount_rate, float_values, reason`
- `top_inst`：`trade_date, ts_code, exalter, buy, buy_rate, sell, sell_rate, net_buy, side, reason`
- `margin_detail`：`trade_date, ts_code, rzye, rqye, rzmre, rqyl, rzche, rqchl, rqmcl, rzrqye`
- `block_trade`：`ts_code, trade_date, price, vol, amount, buyer, seller`

**已排除（不再重试）**：`stk_holdernumber`（股东户数，记忆里对 HS300/CSI500 无 alpha）、
`moneyflow`（判伪黑名单）。

## 2. 冻结的测量口径（不得事后修改）

| 项 | 取值 |
|---|---|
| 数据快照 | 同 R29–R37（`_cache_ret` 1927×1337，5 offset，hold 20，m_pos 50，成本 0.0014） |
| IS（只选参） | 2020-01-01 ~ 2024-12-31 |
| OOS（只判定） | 2025-01-01 ~ 2026-12-11 |
| 基线 | **C00**：OOS 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330 |
| 门禁 | 双超门禁 + MDD 不劣于 −6.02% |
| 多重比较 | **N = 10**；BH-FDR q=0.10；DSR（n_trials=10，≥0.95 才显著） |
| 成功阈值 | OOS Calmar ≥ **13.30** 且 MDD ≥ −6.02% 且 DSR ≥ 0.95 |

## 3. 预注册假设（N = 10，每条只改一个变量）

派生量（全部按 `trade_date` 当日收盘后可得；收益 t+1 起；同 R29 口径）：
- `lhb_net_rate` = 龙虎榜 `net_rate`（净买入占成交额比例，当日上榜才有效）
- `lhb_flag` = 当日是否上榜（0/1）
- `inst_net` = 当日 `top_inst` 按 symbol 汇总的 `net_buy`（元）
- `inst_net_rate` = `inst_net / 当日成交额`
- `mg_chg20` = 两融余额 `rzye` 的 20 日变化率
- `mg_buy_share` = `rzmre / 当日成交额`（融资买入占成交比）
- `blk_disc` = 大宗交易成交价 / 当日收盘 − 1（加权平均）
- `blk_amt_share` = 大宗成交额 / 流通市值

| ID | 假设（单变量） | 具体定义 |
|---|---|---|
| **H01** | 龙虎榜净买入率 50/50 | `0.5·pct(价量分) + 0.5·pct(lhb_net_rate)` |
| **H02** | 龙虎榜事件（20 日窗口） | 当日上榜者中按 `net_rate` 取 top-30（`m_pos=30`），仅事件后 20 交易日有效 |
| **H03** | 机构席位净买入 50/50 | `0.5·pct(价量分) + 0.5·pct(inst_net)` |
| **H04** | 机构席位净买入率 50/50 | `0.5·pct(价量分) + 0.5·pct(inst_net_rate)` |
| **H05** | 两融余额 20 日变化 50/50 | `0.5·pct(价量分) + 0.5·pct(mg_chg20)` |
| **H06** | 融资买入占比 50/50 | `0.5·pct(价量分) + 0.5·pct(mg_buy_share)` |
| **H07** | 纯两融变化（无价量） | 仅 `pct(mg_chg20)` |
| **H08** | 大宗折价率 50/50 | `0.5·pct(价量分) + 0.5·pct(−blk_disc)`（折价越大分越低） |
| **H09** | 大宗金额占市值 50/50 | `0.5·pct(价量分) + 0.5·pct(blk_amt_share)` |
| **H10** | 三腿：价量 + 机构净买入率 + 两融变化 | `1/3·pct(价量分) + 1/3·pct(inst_net_rate) + 1/3·pct(mg_chg20)` |

**禁止新增假设**：看完 OOS 后想到的新写法一律进下一份预注册。

## 4. 判定规则（先写死）

1. 每个假设跑 5 offset 均值；只看 OOS 判定。
2. BH-FDR(q=0.10) 校正 10 次试验 → 列校正后显著集合。
3. Deflated Sharpe（n_trials=10）：只有 DSR ≥ 0.95 才称「显著」。
4. 成功 = ① OOS Calmar ≥ 13.30 ② OOS MDD ≥ −6.02% ③ DSR ≥ 0.95 ④ 双超门禁。
5. 失败照实报告：现状 / 原因 / 证据 / 帕累托判断 / 下一步路径（不降目标）。

## 5. 若本轮全部被否证（预设的下一步）

1. 爬取型文本情绪（东财个股新闻 / 财联社电报 / 股吧）→ 需先解决 PIT 与打分可验证性。
2. 免费源剩余：`stk_holdernumber` 已否证；`index_weight` 变化、`etf` 申赎（若有）。
3. 结构性重构（C）：TSP 自带情绪雷达（6 维度量价派生）作为市场级 regime 变量
   —— 注意它**不是新信息源**，与 breadth/mom60 同源，预期无增量。

## 6. 复现

```bash
/usr/bin/python3.14 hermes_bridge/scripts/r38_fetch_behavioral.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r38_behavioral_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py
```

## 7. 实现口径澄清（冻结于见结果之前）

| 项 | 澄清 |
|---|---|
| 龙虎榜 `net_rate` 单位 | Tushare 文档为「净买入占总成交额比例」，实测取值域需自证（写入 §8） |
| 龙虎榜非上榜日 | NaN（不填 0）—— 0 会被误当成「中性上榜」 |
| `top_inst` 汇总 | 同一 symbol 当日多席位 → 求和 `net_buy`；`side` 不区分买卖（`net_buy` 已带符号） |
| 两融缺失 | 非两融标的 NaN；`rzye ≤ 0` 记 NaN |
| 两融变化率 | `rzye[t] / rzye[t−20] − 1`，两者都需 finite 且 >0 |
| 大宗折价 | 同 symbol 当日多笔 → 按 `amount` 加权平均价 |
| 停牌/无数据 | 保持 NaN，不插值 |
| 宇宙一致性 | 同 R34–R37：`blend` 在基线 NaN 处保持 NaN；三腿 `restrict` 到基线宇宙 |
| n_trials | 10 |
