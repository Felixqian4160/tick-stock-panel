# R34 预注册：外部数据路线（新数据 + 新判据）

> 本文件在**看到任何外部数据 OOS 结果之前**冻结；跑完后只追加「结果」一节，
> 不改判据、不改参数、不改区间、不新增假设。
> 依据：goal「纯价量路线已证伪时：目标不变，路径扩展——预注册外部数据路线，
> 重新做预注册与多重比较校正；禁止拿新数据回头调旧判据，禁止用新数据为旧判据背书」。

## 0. 为什么换路径（目标不变）

| 项 | 值 |
|---|---|
| 固定目标 | 样本外收益相对基线 **10×**：基线 OOS Calmar 1.330 → 需 **≥13.30**（不降级） |
| 硬约束 | OOS MDD 不劣于基线 **−6.02%** |
| 已证伪路径 | 纯价量：R29 13 条候选最高 1.57×（Calmar 2.095），DSR 最高 0.315 < 0.95；R30 扩 2010-2026 CAGR 0.61% / MDD −49.14% |
| 本轮扩的路径 | **外部数据**（基本面 PIT 5 表 + PIT 成分股 + 主线历史） |

**不降级、不删目标**；若本轮假设全部被否证，则按 §5 记录证伪证据并顺次转向下一条外部数据路径
（分钟级 / 另类数据 —— 本机当前无权限、无数据，见 §1）。

## 1. 数据盘点（2026-12-26 本机实测）

| 数据 | 规模 | 覆盖 | 可用 | PIT 对齐方式 |
|---|---:|---|---|:--:|---|
| `financials/metrics` | 267,679 行 × 16 列 | `report_date` 1992-06-30 → 2026-12-09 | ✅ | `report_date`（4419 个披露日） |
| `financials/income` | 357,256 行 × 16 列 | `report_date` 1995-01-05 → 2026-11-18 | ✅ | `report_date` |
| `financials/balance_sheet` | 288,445 行 × 11 列 | `report_date` 1992-02-23 → 2026-11-18 | ✅ | `report_date` |
| `financials/cash_flow` | 317,625 行 × 9 列 | `report_date` 2006-01-18 → 2026-11-18 | ✅ | `report_date` |
| `financials/shares` | 299,764 行 × 4 列 | `announce_date` 1990-12-25 → 2026-12-09 | ✅ | `announce_date`（无 report_date） |
| `universe_pit/constituents` | 162,400 行（symbol,index_code,weight） | 203 个快照 2010-01-29 → 2026-11-30 | ✅ | `snapshot_date` |
| `mainline_history` | 94,124 行 × 11 列 | `date` 1992-05-21 → 2026-12-24（concept/industry） | ✅ | `date` |
| `dragon_tiger` | 仅 2 个日期快照 | 2026-11-20 / 2026-12-11 | ❌ 样本太小 | — |
| `kline_minute` | 0 分区 | `capabilities.json` 探针：✗ kline.minute.* | ❌ 无权限 | — |
| `depth5` | 空 | 探针 ✗ depth5 | ❌ 无权限 | — |
| `ext_auction_scan` / `ext_gn_ths` / `ext_hy_ths` | 0 分区 | — | ❌ 无数据 | — |
| 另类数据 | 无 | — | ❌ 未采购 | — |

> 结论：本轮可用的「外部数据」= **基本面 PIT（5 表）+ PIT 成分股 + 主线历史**。
> 分钟级 / 另类数据 → 列入「未验证 / 阻塞」，不得当成已试。

## 2. 冻结的测量口径（不得事后修改）

| 项 | 取值 |
|---|---|
| 数据快照 | `data/factor_values`（17 年，546 + 101 列）；`universe_813` ∩ 因子覆盖池 813 |
| 引擎/口径 | 与 R29 相同：5 offset **均值**、hold 20、`m_pos` 50、成本**往返 0.0014**、纯多头无杠杆 |
| IS（只选参） | 2020-01-02 ~ 2024-12-31 |
| OOS（只判定） | 2025-01-02 ~ 2026-12-11 |
| 基线 | **C00**（w20 ICW top-25 |IC| + 逆波动 + 双闸门）OOS：CAGR 7.93% / Sharpe 0.949 / MDD −6.02% / Calmar 1.330 |
| 对照 | 同区间同成本同宇宙**等权全池**；及「去掉该方法核心组件」的**消融** |
| 门禁 | 必须**同时**超过 (a) 等权全池、(b) 消融；且 MDD 不劣于 −6.02% |
| 多重比较 | 预登记 **N = 10 次试验**；BH-FDR q=0.10、Deflated Sharpe（n_trials=10，DSR ≥ 0.95 才称显著） |
| 成功阈值 | OOS Calmar ≥ **13.30** 且 MDD ≥ −6.02% |

## 3. 预注册假设（N = 10，每条只改一个变量）

所有财务字段一律 **`report_date` 因果对齐**（`searchsorted(side='left')` + 交易日滞后；
`shares` 用 `announce_date`）；同 `(symbol, report_date)` 多 `period_end` 时取最新 `period_end`
（去重口径与 R6-1 一致，不损耗）。财务值先做**当日横截面分位**再参与合成。

| ID | 假设（单变量） | 具体定义 |
|---|---|---|
| **H01** | 财务质量腿 50/50 合成 | `score = 0.5·rank(价量分) + 0.5·rank(质量分)`；质量分 = 等权分位(`roe`,`gross_margin`,`net_margin`,`operating_cash_to_revenue`,`current_ratio`, 1−`debt_to_asset_ratio`) |
| **H02** | 财务质量腿 25/75 合成 | 同上，但 0.75·价量 + 0.25·质量（避免稀释价量信号） |
| **H03** | 价值腿 | `EP = basic_eps/close`、`BM = bps/close`、`CFO/MV = net_operating_cash_flow/市值`（市值 `= float_shares × close`）三者等权分位 |
| **H04** | 成长腿 | `revenue_yoy`、`net_income_yoy` 等权分位 |
| **H05** | 财务安全腿 | `1−debt_to_asset_ratio`、`current_ratio`、`quick_ratio` 等权分位 |
| **H06** | 主线强度作择时闸门 | `mainline_history` 当日 `limit_up_count` / `max_boards` 的滚动分位 → 暴露阶梯（只缩放仓位，不改选股，结构同 R5 双闸门） |
| **H07** | PIT 成分股宇宙 | 用 `universe_pit`（`snapshot_date` 最近且 ≤ 当日）的成分股替代 813 池做宇宙限定 |
| **H08** | PEAD 事件信号 | `report_date` 后 20 交易日窗口内，按 `net_income_yoy` 分位做多 top-30（与价量分无关的纯事件腿） |
| **H09** | 纯财务打分（无价量） | 仅 `质量分 + 价值分 + 成长分` 等权（检验基本面本身有无 alpha，不混价量） |
| **H10** | 三腿等权 | `1/3 价量 + 1/3 质量 + 1/3 价值` |

**消融对照**（不计入 N=10，用于 (b) 门禁）：对每个假设去掉其新增腿，回到 C00。
**禁止新增假设**：看完 OOS 后发现的新想法一律进下一份预注册，不得在本轮加进表里。

## 4. 判定规则（先写死）

1. 每个假设都跑 5 offset 均值；只看 OOS。
2. BH-FDR(q=0.10) 校正 10 次试验 → 列校正后显著集合。
3. Deflated Sharpe（n_trials=10）：**只有 DSR ≥ 0.95 才称「显著」**。
4. 成功 = 同时满足：① OOS Calmar ≥ 13.30 ② OOS MDD ≥ −6.02% ③ DSR ≥ 0.95 ④ 双超门禁（等权全池 + 消融）。
5. 失败也照实报告：现状 / 原因 / 证据 / 帕累托判断 / 下一步路径（不降目标）。

## 5. 若本轮全部被否证（预设的下一步）

按顺序，**不回头**：

1. ~~**分钟级**~~ **不可用（无数据）**：用户 2026-12-26 明确「没有分钟数据」；本机
   `data/kline_minute` / `data/kline_etf_minute` 均 0 分区，`capabilities.json` 探针
   `✗ kline.minute.*`（需 Pro+ 权限）。→ 此路径**无数据可用**，不得再列作待办。
2. **另类数据**：未采购 → 需采购决策；未采购前不得编造。
3. **基本面 PIT 扩展**：本轮已用 5 表全字段；再扩只能向外（业绩预告 / 分析师一致预期等）→ 同为「未采购」。
4. **新判据不是旧判据的补丁**：任何新数据都必须配**新预注册**（另起一份文件），
   **不得**用新数据去为 R29/R30 的旧判据背书，**不得**拿新数据调旧阈值。

## 6. 复现

```bash
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0
# 数据盘点（只读）
backend/.venv/bin/python hermes_bridge/scripts/r34_data_inventory.py

# 预注册冻结指纹
python3 - <<'PY'
import hashlib; print(hashlib.sha256(open('hermes_bridge/PREREG_EXTERNAL_DATA_R34.md','rb').read()).hexdigest())
PY
```

> 冻结时间：本文件提交时（git commit）。任何对本文 §2/§3/§4 的修改都必须在 commit message 里
> 写明「预注册变更」并作废上一版；不得静默改写。

## 7. 实现口径澄清（冻结于见结果之前）

> 以下是跑实验前补的**实现细节**，不是判据变更（§2/§3/§4 未动）。
> 记在此处是为了避免「看完结果再解释定义」。

| 项 | 澄清 |
|---|---|
| H03/H04/H05 的「腿」 | 与 H01 同结构：`0.5·pct(价量分) + 0.5·pct(该腿)`（「腿」= 与价量分等权合成） |
| H06 阶梯阈值 | 同 R5 双闸门：`hi=0.65, mid=0.20`；`limit_up_count` 与 `max_boards` 各一条阶梯，与 exp_dual 取 min；滚动分位窗 252 日 |
| H07 宇宙 | PIT 成分股 mask 叠在 baseline score 上（其余参数不变） |
| H08 窗口 | 从 `report_date` 之后**第一个交易日**起算 20 个交易日；`m_pos=30` |
| 财务分位 | 在当日**全部 1337 标的**横截面上算 pct rank（不限于 baseline 宇宙） |
| 宇宙一致性 | baseline score 为 NaN 的格子，合成后仍为 NaN（保留可比性） |
| DSR 试验数 | `n_trials = 10`（= 预注册假设数，消融与基线不计入） |

## 8. 结果（运行后只追加；不改判据）

运行：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r34_external_lab.py`
产物：`out/r34_external_results.json`、`out/r34_coverage.json`

基线 C00（同 R29）：OOS CAGR 7.93% / MDD −6.02% / Sharpe 0.949 / Calmar 1.330
（IS CAGR 2.57% / MDD −13.13% / Calmar 0.196）

| ID | IS Calmar | OOS CAGR | OOS MDD | OOS Calmar | vs 基线 p | BH-FDR | DSR |
|---|---:|---:|---:|---:|---:|:--:|---:|
| H01_quality_50 | 0.183 | 5.19% | −5.68% | 0.924 | 0.061 | ✗ | 0.119 |
| H02_quality_25 | 0.184 | 7.41% | −5.88% | 1.265 | 0.381 | ✗ | 0.180 |
| H03_value_leg | 0.181 | 6.23% | −3.99% | 1.562 | 0.422 | ✗ | 0.190 |
| H04_growth_leg | 0.173 | 6.90% | −5.68% | 1.217 | 0.290 | ✗ | 0.175 |
| H05_safety_leg | 0.175 | 6.54% | −6.00% | 1.091 | 0.150 | ✗ | 0.152 |
| H06_mainline_gate | −0.044 | 3.45% | −4.82% | 0.721 | 0.329 | ✗ | 0.122 |
| H07_pit_universe | 0.196 | 7.93% | −6.02% | 1.330 | 1.000 | ✗ | 0.194 |
| H08_pead | −0.146 | 2.40% | −5.91% | 0.500 | 0.241 | ✗ | 0.053 |
| H09_pure_financial | −0.092 | 2.10% | −5.07% | 0.427 | 0.106 | ✗ | 0.049 |
| H10_three_legs | 0.199 | 3.80% | −4.96% | 0.761 | 0.040 | ✗ | 0.085 |

**判定（按 §4）**

1. **无一条达标**：达标需 OOS Calmar ≥ 13.30；最高 = **1.562**（H03 价值腿），差一个量级。
2. BH-FDR(q=0.10) → **0 条显著**（原始 p≤0.05 仅 H10 一条 p=0.040，校正后不显著）。
3. Deflated Sharpe(n_trials=10) → 最高 **0.194**（H07），全部 < 0.95 → 扣除选择偏差后无一条显著。
4. 双超门禁无需引用（无候选同时超过等权全池与消融门禁并达 10×）。
5. **H07 = 基线**：PIT 成分股 mask 对 baseline 宇宙 **100% 命中**（mask 每日 ~800 只；
   baseline score 有限格仅占 3.94%，全部落在 PIT 宇宙内）→ 恒等变换，无增量（事实，不是 bug）。
6. 数据正确性：财务 asof 对齐手工对拍一致（`000001.SZ` 2025-04-01~10 逐日 roe 完全相等）；
   quality/value/growth 覆盖 **59.76%**（≈每日 799 只，与 PIT 宇宙 ≈800 只一致）。
7. 覆盖局限：本轮只跑预注册的 10 条，未新增未预注册假设；10 条全部为一阶单变量改动。

**结论**：本预注册判据 + 本机可用外部数据（基本面 PIT 5 表、universe_pit、mainline_history）下，
**10 条假设全部被否证**（最高 Calmar 1.562，仅为达标线 13.30 的 11.7%）。

**下一步（按 §5，不降目标）**：另类数据（需采购）、基本面 PIT 向外扩展
（业绩预告/分析师预期，未采购）。
**分钟级路径已确认不可用**（用户 2026-12-26「没有分钟数据」；本机 0 分区 + 探针 ✗）。

## 9. 数字自更正（本轮公布后被发现的两个实现 bug）

首版结果表（2026-12-26 首次公布）与上表**数字不同**，原因是两处实现 bug，均已修并重跑：

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 1 | H01 −1.56% / H02 −1.47% / H03 −0.71% / H04 4.24% / H05 1.44% / H10 −1.19%；BH 显著 3 条（H01/H02/H05，方向为劣于基线） | H01 5.19% / H02 7.41% / H03 6.23% / H04 6.90% / H05 6.54% / H10 3.80%；BH 显著 **0 条** | `blend()` 在 a（baseline score）为 NaN 时回退取 b，把宇宙从每日 ~41 只**扩到 ~1249 只**，违反 §7「宇宙一致性」。合成后 baseline 宇宙外的格子应为 NaN |
| 2 | H08 2.63%（第一次）→ 2.45%（第二次） | **2.40%**（连跑两次一致） | `pead_signal()` 依赖「后赋值覆盖先赋值 = 最新一期胜出」，但 `polars.unique()` **不保证输出顺序** → 同一格被多期覆盖时胜者随 hash 顺序变化，结果不可复现 |

**修法**：
- `blend()` 改为「a 为 NaN → 结果 NaN；只在 a 有值的格子里加权」；三腿 nanmean 同样 `restrict` 到 baseline 宇宙。
- `pead_signal()` 去重加 `maintain_order=True` 并显式 `.sort(["symbol","rd"])`。

**验证**：修复后 H08 连跑两次均 2.40%（逐位一致）；两个 bug 均转为回归测试
（`tests/test_r34_external.py::test_blend_must_not_expand_universe`、
`test_pead_signal_is_deterministic`）。

> 注：R35 的估值脚本复用同一 `blend()`，其首版结果同样受影响，已在 R35 预注册 §8 一并更正。
