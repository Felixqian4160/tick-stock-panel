# R36 预注册：业绩快报路线（Tushare `express`）

> 本文件在**看到任何 express OOS 结果之前**冻结；跑完后只追加「结果」一节，
> 不改判据、不改参数、不改区间、不新增假设。
> 前情：R34（基本面 PIT / universe_pit / mainline）10 条全否证；R35（估值 daily_basic）
> 10 条全否证；分钟级无数据；`forecast` ~~3 组参数均 0 行（疑无权限）~~ → **已更正**：
> 接口可用（ann_date=20240131 实测 1,104 行；先前 0 行是因 20250131 落春节休市期），见 R37。
> `express` 已探明可用 → 本轮走它。

## 0. 为什么换到这条路（目标不变）

| 项 | 值 |
|---|---|
| 固定目标 | 样本外收益相对基线 **10×**：基线 OOS Calmar 1.330 → 需 **≥13.30**（不降级） |
| 硬约束 | OOS MDD 不劣于基线 **−6.02%** |
| 新数据 | Tushare `express`（业绩快报）—— 免费档实测可用，按 `period` 季度拉取 |
| 为什么是它 | R35 §5 预设的下一步；「业绩快报」是 R34 已否证的 `metrics`（正式财报）之外的独立披露渠道 |

## 1. 数据盘点（2026-12-26 实测）

- 抓取：`pro.express(period=YYYYMMDD)` 按季度（2018Q1–2026Q3，共 36 期）；
  单次 2000 行上限 → **已用 `offset` 分页补全**（20181231 从 2000→2052；
  20191231 从 2000→2096）
- 落盘：`data/research/r36_express/part.parquet`，**14,222 行 / 18 列**，`ann_date` 2018-04-03→2026-11-06
- 字段：`ts_code, ann_date, end_date, revenue, operate_profit, total_profit, n_income,
  total_assets, total_hldr_eqy_exc_min_int, diluted_eps, diluted_roe, yoy_net_profit,
  bps, perf_summary, update_flag`（+ 派生 `symbol`, `ann_date_d`, `end_date_d`）
- **口径核实（一字之差会算反）**：Tushare `express.yoy_net_profit` 不是「同比百分比」，
  而是「**去年同期修正后净利润**」（实测 002051.SZ 2024：n_income 3.6065e8 / yoy_net_profit 3.6052e8）
  → `ni_yoy = n_income / yoy_net_profit − 1`（`yoy_net_profit > 0` 才有值；否则 NaN）
- **PIT**：按 `ann_date` 从当日（含）起可用（快报公告日盘后/次日生效；与 R34 同口径：
  `score[t]` 用 t 日收盘可得的数据 → 收益 t+1 起）。实际实现：`searchsorted(dates, ann_date, side="left")`
  起生效（ann_date 当天已可用）。
- 数据量：2020–2026 年的快报主要落在年报（1 月、2000+ 行）与半年报（100+ 行）→ 覆盖率低
  （见 §3 的 `expr_cover` 说明：逐日有快报数据的股票很少），这是数据本身的结构。

## 2. 冻结的测量口径（不得事后修改）

| 项 | 取值 |
|---|---|
| 数据快照 | 同 R29/R34/R35（`_cache_ret` 1927×1337，5 offset，hold 20，m_pos 50，成本 0.0014） |
| IS（只选参） | 2020-01-01 ~ 2024-12-31 |
| OOS（只判定） | 2025-01-01 ~ 2026-12-11 |
| 基线 | **C00**（同 R29）：OOS 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330 |
| 门禁 | 双超门禁 + MDD 不劣于 −6.02% |
| 多重比较 | **N = 10**；BH-FDR q=0.10；DSR（n_trials=10，DSR ≥ 0.95 才显著） |
| 成功阈值 | OOS Calmar ≥ **13.30** 且 MDD ≥ −6.02% 且 DSR ≥ 0.95 |

## 3. 预注册假设（N = 10，每条只改一个变量）

基础量：
- `roe` = `diluted_roe`（快报摊薄 ROE）
- `ni_yoy` = `n_income / yoy_net_profit − 1`（快报净利同比）
- `eps` = `diluted_eps`；`ep_q` = `diluted_eps / close`（用 daily_basic 的 close）
- 以上每项都按 `ann_date` 因果对齐（快报公告日起生效，直到下一份快报）
- **快报质量分** `expq` = 当日横截面 pct rank 的 `ni_yoy` 与 `roe` 的 nanmean
- `accel` = `ni_yoy` − 上一期快报的 `ni_yoy`（同一 symbol 按 `end_date_d` 排序的上一条）
- 所有 pct rank 在当日全部 1337 标的横截面上算；宇宙一致性同 R34/R35（baseline score 为 NaN 的格子合成后仍 NaN）

| ID | 假设（单变量） | 具体定义 |
|---|---|---|
| **H01** | 快报质量腿 50/50 | `0.5·pct(价量分) + 0.5·pct(expq)` |
| **H02** | 快报质量腿 25/75 | `0.75·pct(价量分) + 0.25·pct(expq)` |
| **H03** | 快报 ROE 腿 50/50 | `0.5·pct(价量分) + 0.5·pct(roe)` |
| **H04** | 快报净利同比腿 50/50 | `0.5·pct(价量分) + 0.5·pct(ni_yoy)` |
| **H05** | 快报 EP 腿 50/50 | `0.5·pct(价量分) + 0.5·pct(ep_q)` |
| **H06** | 快报事件漂移（净利同比） | `ann_date` 后 20 个交易日内，按 `ni_yoy` 分位做多 top-30（`m_pos=30`）；其余 NaN |
| **H07** | 快报事件漂移（ROE） | 同 H06，但信号为 `diluted_roe` |
| **H08** | 纯快报打分（无价量） | 仅 `expq` |
| **H09** | 三腿等权 | `1/3·pct(价量分) + 1/3·pct(roe) + 1/3·pct(ni_yoy)` |
| **H10** | 快报加速度 | `0.5·pct(价量分) + 0.5·pct(accel)` |

**禁止新增假设**：看完 OOS 后想到的新写法一律进下一份预注册。

## 4. 判定规则（先写死）

1. 每个假设跑 5 offset 均值；只看 OOS 判定。
2. BH-FDR(q=0.10) 校正 10 次试验 → 列校正后显著集合。
3. Deflated Sharpe（n_trials=10）：**只有 DSR ≥ 0.95 才称「显著」**。
4. 成功 = ① OOS Calmar ≥ 13.30 ② OOS MDD ≥ −6.02% ③ DSR ≥ 0.95 ④ 双超门禁。
5. 失败照实报告：现状 / 原因 / 证据 / 帕累托判断 / 下一步路径（不降目标）。

## 5. 若本轮全部被否证（预设的下一步）

1. 另类数据（未采购）→ 需采购决策。
2. 基本面 PIT 外扩其他方向（分析师一致预期/机构调研）→ 未采购/未验证。
3. `forecast`（业绩预告）→ ~~3 组参数均 0 行，未验证/阻塞（疑无权限）~~ →
   **已更正（R37）**：接口可用（ann_date=20240131 实测 1,104 行；先前的 0 行是日期选错）。
4. 分钟级 → **已确认不可用**（用户 2026-12-26「没有分钟数据」）。
5. 任何新数据必须配**新预注册**；不得用新数据为旧判据背书。

## 6. 复现

```bash
/usr/bin/python3.14 hermes_bridge/scripts/r36_fetch_express.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r36_express_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r32_acceptance_check.py
```

> 冻结时间：本文件提交时（git commit）。任何对 §2/§3/§4 的修改都必须在 commit message
> 里写明「预注册变更」并作废上一版；不得静默改写。

## 7. 实现口径澄清（冻结于见结果之前）

| 项 | 澄清 |
|---|---|
| 快报 asof | 按 `ann_date`，`searchsorted(dates, ann_date, side="left")`（ann_date 当天起生效） |
| 多条快报同日 | 同 (symbol, ann_date) 取 `end_date_d` 最大的一条 |
| `ni_yoy` 分母 | 仅 `yoy_net_profit > 0` 时定义（否则 NaN，不参与该腿 nanmean） |
| 宇宙一致性 | 同 R35：`blend` 在 baseline score 为 NaN 处保留 NaN；三腿 nanmean 也 `restrict_score` |
| H06/H07 m_pos | 30（"top-30"），仅事件窗口内有效 |
| n_trials | 10 |

## 8. 结果（运行后只追加；不改判据）

运行：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r36_express_lab.py`
产物：`out/r36_express_results.json`
数据：`data/research/r36_express/part.parquet`（14,222 行 / 36 期 / 18 列；`ni_yoy` 非空 12,754 行）
覆盖（1927×1337 网格）：roe 59.91% / ni_yoy 58.57% / eps 60.12% / accel 39.38%

基线 C00（同 R29）：OOS CAGR 7.93% / MDD −6.02% / Sharpe 0.949 / Calmar 1.330
（IS 2.57% / −13.13% / 0.196）

| ID | IS Calmar | OOS CAGR | OOS MDD | OOS Calmar | vs 基线 p | BH-FDR | DSR |
|---|---:|---:|---:|---:|---:|:--:|---:|
| H01_expq_50 | 0.175 | 7.01% | −5.52% | 1.269 | 0.352 | ✗ | 0.181 |
| H02_expq_25 | 0.172 | 7.42% | −5.78% | 1.282 | 0.252 | ✗ | 0.179 |
| H03_roe_50 | 0.174 | 7.21% | −5.41% | 1.333 | 0.466 | ✗ | 0.189 |
| H04_niyoy_50 | 0.168 | 6.84% | −5.69% | 1.202 | 0.233 | ✗ | 0.173 |
| H05_epq_50 | 0.176 | 7.17% | −4.55% | **1.587** | 0.575 | ✗ | 0.204 |
| H06_drift_niyoy | −0.017 | −1.49% | −5.69% | −0.264 | 0.040 | ✗ | 0.004 |
| H07_drift_roe | −0.029 | −1.17% | −5.57% | −0.193 | 0.050 | ✗ | 0.005 |
| H08_pure_expq | −0.119 | 2.08% | −3.84% | 0.544 | 0.138 | ✗ | 0.060 |
| H09_three_roe_yoy | 0.168 | 6.35% | −5.25% | 1.205 | 0.215 | ✗ | 0.162 |
| H10_accel_50 | 0.186 | 6.90% | −5.56% | 1.243 | 0.172 | ✗ | 0.168 |

**判定（按 §4）**

1. **无一条达标**：达标需 OOS Calmar ≥ 13.30；最高 **1.587**（H05 快报 EP 腿），为达标线的 11.9%。
2. BH-FDR(q=0.10) → **0 条显著**（原始 p≤0.05 1 条 H06 p=0.040 → 校正后不显著）。
3. Deflated Sharpe(n_trials=10) → 最高 **0.204**（H05），全部 < 0.95 → 无一条显著。
4. **H06/H07 事件漂移为负**（−1.49% / −1.17%）：快报发布后 20 日追高是负 alpha（与 R34 H08 PEAD 一致）。
5. **H08 纯快报也为弱正 2.08%**：快报质量单独不构成 alpha（同 R35 H07 纯估值 −1.96%）。
6. MDD 侧：H05 −4.55% / H08 −3.84% 优于基线 −6.02%，但对应 Calmar 1.587 / 0.544，
   其中仅 H05 的 Calmar 略高于基线 1.330（CAGR 7.17% < 7.93%，仍是拿收益换回撤）；不显著。

**结论**：业绩快报路线（express）**10 条假设全部被否证**。

**下一步（按 §5，不降目标）**：另类数据（未采购）/ 分析师一致预期（未采购）/
`forecast`（**已更正**：接口可用，见 R37 预注册）/ 分钟数据不可用。

## 9. 未发现数字更正

本轮首版结果即上表（无 bug、未改判据；H06/H07 在实现前已按 §3 的「ann_date 后 20 交易日」
改为事件窗口矩阵 `event_window_mat`，非 asof 持续矩阵）。
