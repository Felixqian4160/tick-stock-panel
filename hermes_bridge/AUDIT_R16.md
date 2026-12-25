# AUDIT_R16 — 因子词典 + 老因子/老数据审计统一化 + TV 复合打分 IS 验证

> 日期：2026-12-21｜目录 `hermes_bridge/`｜TSP 源码零改动
> R15 冻结：TSP 定稿 trunc 18.71% / −11.35% / Sharpe 1.20 / Calmar 1.65 / 664 笔 / 暴露 0.5013；
> verify 158 PASS / 0 FAIL / 0 SKIP；pytest 710 passed / 3 skipped；TV 100 资产编目完成。

---

## 〇、摘要

| 项 | 结论 |
|---|---|
| 前置① TV 因子 IS 选参→OOS | IS top3 = **c_alma / ind_sma / c_mad**（IS Calmar 0.90/0.874/0.807）；best_by_is=ind_sma w=1.0 → OOS Calmar 0.642 < 基线 0.743 → **v2=False**；**与 exploratory top3 无重叠** → exploratory 是 OOS 窥探噪声 |
| 前置② IS 选参正面作用 | 相关性仍是 −0.345；「排除 IS 极差」**不成立**（排除最差 10% → OOS 2.057 < 2.133 整体）；**IS 回撤约束成立**（corr(IS MDD,OOS MDD)=**+0.585**；|IS MDD|≤15% → OOS MDD 均值 −7.5% / 最差 −10.7%，vs >15% 的 −8.8% / −11.8%）；IS 尖峰（n=5）OOS 1.77 < 2.135（弱） |
| 前置③ 0 SKIP | 同一段 `timeout 90 ./bin/hermes-tsp … mcp test hermes-bridge`：R14 超时→SKIP，R15 通过→PASS；**无代码改动**（实测本命令 4.7s；R16 的 verify 同命令再次 SKIP → 证实为耗时波动） |
| 前置④ 39 vs 50 防重绘 | 39 是 R15-v1 的 `IND` dict；50 指标与它 **重叠 33**，新增 17（adx/ao/dpo/efi/eom/fisher/hma/kst/mass/pgo/ppo/qstick/rvi/stc/stochrsi/uo/vortex），移出 6 个 helper（cog/correlation/dev/highest/lowest/percentrank）。R15-100 的 `test_no_repaint_asset` 已按 77 资产（50+27）参数化 → **50 指标全覆盖**；2 条 verified=False 策略 = stochastic_fast / volty_expan_open，偏差未量化（无原版可对照） |
| 一、因子词典 | **627 条 = 433 uf + 103 base + 91 tv**（77 R15 + 14 R16 扩展）；单一真相源 `registry/factor_definitions.json` → codegen 出 JSON/MD/测试；7 项 drift 测试 |
| 二、老因子审计 | 433 uf：命名 0 坏、缺 description 196、公式文本重复 0、**数值重复 455 对(|ρ|>0.999)**、**冗余 3880 对(|ρ|>0.8)**、公式引列缺失 25（10 个因子引 `uf_mid_*`）、前视静态疑犯 0、IC 异常 0 |
| 三、数据审计 | 6 源（factor_values 538 / mid 101 / kline_daily 4119 分区 / kline_index_daily 335 / kline_etf_daily 335 / instruments 5931 行）；6 项不一致逐条给出方案；`registry/data_schema.json` 为唯一真相源 |
| 四、TV 扩展 | 210 .pine − 27 used = 183 剩余 → 非可移植 27 / 重复 17 / 可移植新 139 → **本轮移植 14**，backlog 125；新移植最好 exp_vhf OOS Calmar 1.02 |
| 八条原则 R16 | **4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）** |

---

## 一、前置四项

### ① TV 因子→icw_small 的 IS 选参 → OOS 验证（`out/r16_tv_backtest_v2.json`）

- IS 选参规则：只用 `r15_tv_backtest.json` 的 **IS Calmar** 排名（不得按 OOS 排名筛）；w 也只用 IS Calmar 选。
- IS top3：**c_alma (0.900) / ind_sma (0.874) / c_mad (0.807)**。
- baseline icw_small: IS 0.722 / OOS 0.743（20.79% / −27.99%）。
- trials (OOS Calmar): c_alma .776/.797/.659；ind_sma .809/.823/.642；c_mad .808/.700/.515 (w=.2/.5/1)。
- **best_by_is = ind_sma w=1.0 → OOS 17.4% / −27.1% / 0.642**（d_calmar −0.10, d_mdd −0.009）→ **v2_candidate False**。
- **与 R15 exploratory top3（ind_fisher/ind_linreg/ind_hma）重叠 = 空** → exploratory（OOS 排名选因子得 +0.14 Calmar）是 **OOS 窥探噪声**，如实记录、不采纳。

### ② IS 选参的正面作用（`out/r16_is_discipline.json`，1350 组网格）

- 总相关 corr(IS Calmar, OOS Calmar) = **−0.345**。
- **A. 排除 IS 极差 — 否定**：IS 最差 10% 的 OOS 均值 2.821；排除后整体 OOS 2.057 **<** 整体 2.133（更差）。
- **B. IS 回撤约束 — 成立（唯一明确正作用）**：corr(IS MDD, OOS MDD) = **+0.585**；
  |IS MDD|≤15% (n=906) → OOS MDD 均值 −7.51% / 最差 −10.71%；
  |IS MDD|>15% (n=444) → OOS MDD 均值 −8.83% / 最差 −11.81%。
  （代价：OOS Calmar 1.974 vs 2.457）
- **C. 排除断崖 / 尖峰 — 弱正向**：邻域定义（同维单步相邻）后，IS 尖峰（excess>0.2, n=5）OOS 1.77 < 非尖峰 2.135；corr(excess, OOS) = −0.129。
- **D. 排序对照**：IS top-1 OOS 1.92 / top-10 1.90 / bottom-10 3.32 / 随机期望 2.13。
- **结论**：IS 选参的正面作用是「**风险闸**（IS 回撤→OOS 回撤，+0.585）+ 排除尖峰（弱）」，**不是收益排序**；作为合规流程仍必须，因为任何 OOS 选参无法事后验证（且本轮已被证伪为噪声）。

### ③ 0 SKIP 的变化

`bin/verify` [6]：`timeout 90 ./bin/hermes-tsp --config config/hermes.yaml mcp test hermes-bridge | grep 'Tools discovered: 3'` → 通过则 PASS，否则 SKIP。
- R14 快照：`SKIPPED hermes mcp test — Hermes CLI 自检超时/异常（环境问题）`
- R15 快照：`PASS hermes mcp test 发现 3 个工具`
- **无代码改动**；本机复测该命令 4.7s 完成。解释：CLI 自检耗时波动（偶发 1–10 分钟）→ 当次超时被 SKIP；R15 时在 90s 内完成 → PASS。
- 状态：**已解决（环境波动）**，非改判据。

### ④ 39 vs 50 防重绘差异 + 2 条 verified=False

- `tests/test_r15_tv.py` 的 `IND` dict 39 个 = R15-v1 的列表；50 指标集合与它 **交集 33**。
  - 新增 17：adx, ao, dpo, efi, eom, fisher, hma, kst, mass, pgo, ppo, qstick, rvi, stc, stochrsi, uo, vortex
  - 从 39 移出 6（只在别处内部使用）：cog, correlation, dev, highest, lowest, percentrank
  - 所以「50−39=11 个没做」是算术误读：**实际 50 个指标全被 `test_no_repaint_asset` / `test_asset_zero_input`（77 资产参数化，来自 `tv_assets`）覆盖**；R15-100 起不存在漏测。
- 23 策略里 2 条 `verified=False`：**st_stochastic_fast**（快随机 5,3 交叉）与 **st_volty_expan_open**（ATR 开盘通道）。
  它们不在 TradingView 官方页逐条核对（tradingview.com 被拦）→ 文档描述重建；**偏差未量化**（无原版可比），以 `verified=False` 标注，且两者 OOS 未过候选门槛。

---

## 二、一、因子词典（`out/r16_factor_dictionary.json` + `FACTOR_DICTIONARY.md`）

- 唯一真相源：`registry/factor_definitions.json`（schema `hermes_bridge.factor_definitions.v1`）。
  改它 → 重跑 `scripts/r16_dictionary.py` → 生成词典 JSON / MD / drift 测试（`tests/test_r16_dictionary.py`）。
- **627 条** = **433 uf**（factor_values 实有 uf_* 列）+ **103 base**（std_* 基础列：close/ma20/mkt_ret_1d/log_float_mv …）+ **91 tv**（77 R15 + 14 R16 扩展）。
- 每条 16 字段：`id / name / aliases / family / definition / formula / implementation / params / data_source / units / lookback / causal / tv_origin / redundancy / audit_status / version`。
- 命名规范：uf_* 原名不动；TV → `tv_*`；基础 → `std_*`；别名表处理同因子多叫法。
- 重复/线性等价 → alias（7 组）：tv_ulcer↔tv_c_ulcer（同公式，值完全相同）、tv_stoch↔tv_wpr（wpr=stoch−100）、tv_ao↔tv_c_ao、tv_cmo↔tv_c_cmo、tv_ppo↔tv_c_ppo、tv_pgo↔tv_c_pgo、tv_alma↔tv_c_alma。
- drift 测试 7 项：counts、tv_assets 全覆盖、uf 列全登记、base 列全登记、16 字段齐、id 唯一、未知因子被拒。

## 三、二、老因子审计（`out/r16_factor_audit.json`）

| 检查 | 结果 |
|---|---|
| 命名合规 | 0 bad（433 全 `uf_[a-z0-9_]+`） |
| 缺 description | **196**/433（词典给占位「<group> 因子（无描述）」） |
| 公式文本重复 | 0 |
| 数值重复 \|ρ\|>0.999 | **455 对**（如 uf_acad_p_m11≡uf_gith_mom12m_jt 1.0；uf_csr_open≈uf_csr_low/close/high/vwap…） |
| 冗余 \|ρ\|>0.8 | **3880 对**（写入词典 redundancy 字段） |
| 公式引列缺失 | 25（10 个因子引 `uf_mid_*` 中间列，不在 factor_values） |
| 未知算子 | 0 |
| 前视静态扫描 | 0 疑（无负 shift/lead/future） |
| IC 异常筛查（>0.2） | 0（431 因子有 IC，均值 0.047） |

统一化：重复因子 → 词典 alias / redundancy 标注；非因果 0 个无需废弃；命名不合规 0 个。

**自动更新机制（强制）**：
- 词典 = 唯一真相源 → `scripts/r16_dictionary.py` codegen；
- `bin/verify` [20] 断言词典计数 / 字段齐 / uf 列全登记 / tv_assets 全覆盖；
- `tests/test_r16_dictionary.py` 提供 drift 检测（改定义 JSON 不改实现/不改词典 → 测试红）；未登记因子被拒（`test_unknown_factor_rejected`）。

## 四、三、老数据审计（`out/r16_data_audit.json` + `registry/data_schema.json`）

| 源 | 列数 / 规模 | 覆盖 |
|---|---|---|
| factor_values | 538（433 uf + 105 base） | 2010–2026（2025 行 194,097） |
| factor_values_mid | 101（mid_*） | 2019–2026 |
| kline_daily | 8 列，4119 分区 | 2010-01-04 → 2026-12-18 |
| kline_index_daily | 8 列，335 分区 | 2025 起 |
| kline_etf_daily | 8 列，335 分区 | 2025 起 |
| instruments | 13 列，5931 行 | 快照 |

- 逐字段记录：dtype / unit / adj_basis / null_rate / mean / std / min / max / outlier_5sigma_frac（见 sources[*].columns）。
- 不一致 6 项（逐条方案）：INC-1 close（复权）vs raw_close（原始）双价格；INC-2 538 列 vs 433 uf；INC-3 limit_up/limit_down 全空（设计）；INC-4 无行业列；INC-5 分钟 0 分区；INC-6 formula 引 uf_mid_*。
- 缺口 3 项：行业列缺失、分钟 0 分区（Pro+ 权限）、指数/ETF 复权口径未建。
- 自动更新：`registry/data_schema.json`（schema 唯一真相源）→ verify 断言 schema 列集 == parquet 真实列集（factor_values / factor_values_mid）。

## 五、四、TV 资产扩展（`out/r16_tv_expand.json`）

- vendor 210 个 .pine（本轮补齐下载 183 个）→ 减去 R15 used 27 → **剩余 183**：
  **non_portable 27**（Pine 独有：movings 5 / research 9 / statistics 9 / utils 2 / volume 1 / trailing_stops 1）、
  **duplicate_of_r15 17**、**portable_new 139** → **本轮移植 14**（`scripts/tv_expand.py`），backlog 125。
- 新增 14：exp_adema, exp_lsma, exp_vhf, exp_gapo, exp_mgm, exp_rms, exp_rwi, exp_dwma, exp_lma, exp_median, exp_tma, exp_disparity, exp_ac, exp_trd
- 三测：`tests/test_r16_tv_expand.py`（防重绘 14 × 零值 14×2 × A股 1）；已写入词典（tv_* 91 条）。
- 评估（813 池单因子 harness）：最好 **exp_vhf OOS Calmar 1.02**（CAGR 21.4%），exp_ac 0.67；其余多在 0.15-0.2。

## 六、五、扩大回测

- 无新纳入（v2=False，TV 扩展 14 个无人过门槛 1.65）→ R14 的 11 项与 R15 的结论不变（1350 网格 / 92 变体 / 14 半年度 / … 数字未变）。

## 七、六、八条核心原则 R16（`out/r16_principles.json`）

| # | 原则 | 判定 | 关键数字 |
|---|---|---|---|
| ① | 收益×10 | **不成立** | B2 45.59%；R14 网格最大 35.11%；TV 最高 Calmar 0.951；IS-选 TV 补丁 OOS 0.642 |
| ② | 速度×10 | **不成立** | audit e2e 1.12s（1.76×）；TV io 0.30 + compute 13.53s（77 因子）；新目标 ≤5s 未达 |
| ③ | 回撤不变差 | **成立** | TSP −11.35% 未变；无新配置 |
| ④ | 代码砍半 | **已放弃** | CONFLICT-R15-1；行数 22,406（继续增长，仅记录） |
| ⑤ | 数据正确×10 | **部分成立** | 6.01~7.25× 维持 + 因子词典 627 条 + 数据审计 6 源 |
| ⑥ | 收益可证 | **成立** | 自证 10/10 + v2 IS→OOS 验证 + 词典/数据审计独立复核 |
| ⑦ | bug 全变测试 | **成立** | 36 → **39**（R16-NB1 词典二次读取、NB2 pandas 只读、NB3 重复调用） |
| ⑧ | 不变量 | **成立** | 39 → **42**（I40 词典↔实现、I41 schema↔parquet、I42 alias 等价） |

**汇总：4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）**

## 八、产物

| 文件 | 说明 |
|---|---|
| `out/r16_factor_dictionary.json` | 627 条词典（含 16 字段） |
| `FACTOR_DICTIONARY.md` | 词典可读版（codegen） |
| `registry/factor_definitions.json` | **单一真相源** |
| `out/r16_factor_audit.json` | 433 uf 审计（命名/重复/冗余/前视/公式检查） |
| `out/r16_data_audit.json` + `registry/data_schema.json` | 6 源字段级审计 + schema 真相源 |
| `out/r16_tv_backtest_v2.json` | 前置① IS 选参→OOS 验证 |
| `out/r16_is_discipline.json` | 前置② IS 选参正面作用论证 |
| `out/r16_tv_expand.json` | TV 剩余 183 分类 + 新增 14 评估 |
| `out/r16_principles.json` | 八条原则 R16 |
| `scripts/r16_*.py` · `scripts/tv_expand.py` | 本轮脚本 |
| `tests/test_r16_dictionary.py` · `test_r16_tv_expand.py` · `test_r16_invariants.py` | drift / 扩展三测 / 不变量 |
| `bin/verify` [20] | 门禁扩展 |


## R16B 审计补充（2026-12-20）

- 数据契约：`data/_meta/schema_golden.json`（538/16/101）与 `scripts/data_structure_contract.py --check` 双重断言，17 年全等 + 日期覆盖 = kline_daily。
- 重建可复现性：2010-2018 与 2026 均经 TSP `factor_values_build` 产生（非手写）；v0.5.3 registry 回归以进程内 compat 恢复（升级前本地 py_expr/dsl 扩展）。
- 字段字典单一真相源：`registry/field_definitions.json`；`--check` 断言列集==parquet schema；ext_data 73 表纳入。
- 数据变更披露：2026-12-14 601939.SH 除权导致 2026 面板复权价变动（1/848 标的）；3 个快照 pin 已更新并记录 delta（CONFLICT-R16B-5）。
- 残留缺口（未处理，记录在案）：provider 源码键名、breadth 缓存重算、kline_daily/enriched quote_ts schema 漂移、ETF/指数短历史、分钟 0 分区、instruments 无行业。
