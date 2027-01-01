# AUDIT_R15 — TradingView 100 资产集成 + 前置四项 + 八条原则

> 日期：2026-12-20｜工作目录 `hermes_bridge/`｜TSP `ef7a9c9c` v0.4.4（源码零改动）
> R14 冻结口径：TSP 定稿 trunc **18.71% / −11.35% / Sharpe 1.20 / Calmar 1.65 / 664 笔 / 0.5013**；
> verify 150 PASS / 0 FAIL / 1 SKIP；pytest 313 passed / 3 skipped；八条 4 成立 / 1 部分 / 3 不成立。
> 本轮按「TradingView **100 个**资产」配额：**23 内置策略 + 50 核心 ta.* 指标 + 27 社区开源脚本 = 100**。

---

## 〇、摘要

| 项 | 结论 |
|---|---|
| 前置① IS↔OOS −0.345 | 根因 = **IS/OOS 分布差异（机制翻转）**，不是参数维度选错；**IS 选参纪律仍是唯一合规流程，但它在本网格的排序预测力被证伪**（IS 顶 10 的 OOS 均值 1.898 < 随机 2.133，IS 底 10 的 OOS 3.324） |
| 前置② 254 个 ≥3/5 相位配置 | **证伪「相位一致性不可改善」**：ge3 中位 OOS Calmar 2.443（全网格 2.047）、CAGR 18.58%（全网格 16.07%）、最差 MDD −8.77%；**208/254 的 OOS Calmar ≥ 定稿 2.281**，244/254 CAGR ≥ 15.51% |
| 前置③ 定稿 vs 82 beats_b | **定稿不在 beats_b 82 组里**（beats_a=True, beats_b=False）；网格里 OOS Calmar 排名 469/1350、IS 排名 54/1350。92 组变体里定稿居首是「同门变体」内的比较，不是全局最优 |
| 前置④ ④ 代码砍半 | **正式放弃**，写入 `ASSUMPTIONS.md` CONFLICT-R15-1（18,494→20,826 行，活代码亦 >> 6,242） |
| 一、TV 100 资产 | 编目 **恰好 100**（23 策略 + 50 指标 + 27 社区）；移植 100/100（统一接口 `extract_features` / `generate_signals` / `get_param_space`，Signal/Risk 桶）；**397 测试全绿**（防重绘/零值/A股/第二实现/注册表）；回测 77 因子 + 23 策略：最好因子 **ind_fisher OOS Calmar 0.951**（CAGR 16.9%）；最好策略 st_parabolic_sar 0.461；**无一达候选门槛（>1.65）→ 未纳入** |
| 二、扩大回测 | TV 未纳入 → R14 11 项数字继续有效；TV-aug 探索变体：rolling 14 段 10/14 正、最差 2022H1 −28.5% MDD |
| 三、八条原则 R15 | **4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）** |

---

## 一、前置四项（`out/r15_pre.json`）

### 1. IS↔OOS 相关 −0.345 的诊断

| 证据 | 数值 |
|---|---|
| Pearson / Spearman / 去掉 1% 极端后 | **−0.345 / −0.236 / −0.304**（不是离群点驱动） |
| 组内（固定某一维）中位相关 | K −0.38、L −0.34、M −0.15、hold −0.58、l1 −0.40、vt −0.35（**各层内都为负**） |
| 分布 | IS Calmar 均值 0.531（std .22）vs OOS 2.133（std .48）；不是同一量级 |
| 按 IS 排名 | IS 顶 10 的 OOS 均值 **1.898**；IS 底 10 的 OOS **3.324**；随机期望 2.133 |
| 极端配置 | IS 最优 = K35 L60 M30 hold20 l1 .15 vt .2（IS 1.053 → OOS 1.924）；OOS 最优 = K25 L250 M20 hold15 l1 .5 vt None（OOS 4.083，**IS 0.107**）；两者 M/hold/l1 全反 |
| 维度翻转 | M：IS 喜欢 50（0.602）、OOS 喜欢 20（2.518）；hold：IS 喜欢 30（0.763）、OOS 30 最差（1.883） |

**诊断：IS/OOS 分布差异（机制翻转）**。IS（2020-2024，含 2022 崩盘）奖励「分散 + 大 M」，OOS（2025-2026 牛市占优）奖励「集中 + 短持」。
**判定 IS 选参纪律**：
- **作为流程仍必须**（用 OOS 选参=泄漏）；本轮也没有用 OOS 重选任何参数。
- **「IS 排序能预测 OOS」这一假设在本网格上被证伪**（负相关）。
  → 因此不能再把定稿说成「IS 选出来的最优」；它的合法性来自**事前经济理由 + 稳健性**（±20% 扰动、跨段），不是 IS argmax。
  今后凡以 IS-argmax 选参的结论，必须附该相关性检验。

### 2. 254 个 ≥3/5 相位配置

- 定义：grid 1350 组中 `n_phase_pass ≥ 3`（判据 cagr≥15% 且 |mdd|≤8% 的 offset 数）
- 分布：OOS Calmar 中位 **2.443**（p25 2.321 / p75 2.664 / max 3.705 / min 1.944），CAGR 中位 **18.58%**，最差 MDD −8.77%
- 对照全网格：中位 OOS Calmar 2.047、CAGR 16.07%
- **208/254 的 OOS Calmar ≥ 定稿 2.281**；244/254 的 CAGR ≥ 定稿 15.51%
- 最大 n_phase_pass=5 的配置：例 K15 L60 M20 hold10 l1 .3 vt None（OOS 18.3%/2.44）
- **结论：证伪「相位一致性不可改善」** —— 它不是约束，而是**可以用参数换来的**：ge3 组在 OOS 上同时更优（Calmar +0.40，CAGR +2.5pp）。
  代价：|MDD| 最差 −8.77%（未超 11.35% 的线）；且这些配置在 **IS 上分数很低**（与前置①的负相关一致）→ 无法用合规的 IS 选参把它们选出来。
  → **不改定稿**（冻结口径），记录为「相位一致性改善只能靠 OOS 信息，不构成合规选参」。

### 3. 定稿配置 vs beats_b 82 组

- 定稿（K25 L120 M50 hold20 l1 .30 vt None）在 grid 的 flags：**beats_a=True, beats_b=False, dual_superior=False** → **不在 82 组里**
- 排名：OOS Calmar **469/1350**、IS Calmar **54/1350**
- 统一「最优」口径：
  | 口径 | 定稿位置 |
  |---|---|
  | 92 组变体（同 K25L120 分数 × 闸门/权重/阈值） | OOS Calmar **第 1**（2.281） |
  | 1350 组 6 维网格 | OOS 第 469、IS 第 54；**非双超** |
  | 82 组 beats_b | 不在 |
  → **「定稿 = 同门变体内最优」成立；「定稿 = 网格全局最优」不成立**。全网格 82 个双超配置是另一套参数族（须看其 IS 与稳健性，不能直接替换）。

### 4. ④ 代码砍半 → 正式放弃

`ASSUMPTIONS.md` **CONFLICT-R15-1**：18,494 行（R14 末）→ 20,826 行（R15 末）；活代码（bridge+scripts）亦 >> 6,242。
砍半只能靠删已验证审计资产 → 与 ③⑥⑦⑧ 冲突。**正式放弃**；R15 起 ④ 的 verdict =「已放弃（不再判定）」。

---

## 二、TradingView 100 资产集成（新主任务）

### 1.1 编目 → `out/r15_tv_inventory.json`（**恰好 100 条**）

| 类 | 数量 | 来源 |
|---|---:|---|
| 内置策略 | **23** | 官方帮助页文档重建（21 条 verified=True，2 条补充项 verified=False） |
| 核心 ta.* 指标 | **50** | 题面 45 个去重 + 补充 5（aroon / kc / linreg / stdev / donchian） |
| 社区开源脚本 | **27** | 公开仓库 `pinecoders/tradingview-pinescript-indicators`（GPL-3.0，stars=62，210 个 .pine），类别均衡取样 |

- 每条字段：id / name / type / kind / pine_version / source_availability / core_logic（一句话）/ ashare_fit /
  ported / port_fn / **param_space（Signal+Risk，含 min/max/step）** / default_params /
  （community：source_path、source_url、license、rank_basis；strategy：verified_on_official_page）。
- 披露：`tradingview.com` 直连被拦；boosts 排名不可得 → stars=62 代理（ASSUMPTIONS CONFLICT-R15-2）。

### 1.2 源码与许可 → `vendor/tradingview/`

- GPL-3.0 `LICENSE` + README + 树路径（210 .pine）+ **35 个 .pine 快照**（含 27 条社区资产的全部源码）+ `SOURCES.md`
- 内置策略无原码 → 全部「文档重建」，未逆向/未猜受保护脚本。

### 1.3 移植

| 文件 | 内容 |
|---|---|
| `scripts/tv_indicators.py` | 公共算子 + 50 核心指标（含本轮新增 15：hma/ao/efi/eom/fisher/kst/mass/pgo/ppo/qstick/rvi/stc/stochrsi/uo/vortex） |
| `scripts/tv_community.py` | 27 个社区脚本（COMMUNITY dict）；`_kendall` / `_mnma` 辅助 |
| `scripts/tv_strategies.py` | 23 策略 state 矩阵 + `apply_ashare_mask`（涨跌停不可新开仓 / 停牌 / T+1） |
| `scripts/tv_assets.py` | **100 资产注册表** + 统一接口 `TVAsset.extract_features(df, params)` / `.generate_signals(df, params)` / `.get_param_space()`；`ASSETS` 断言 len==100 |

- **统一接口**：因子资产 = `feature`（连续值）+ `generate_signals`（横截面中位数以上的 long state）；
  策略资产 = `signal`（`apply_ashare_mask(state)`）；`param_space` 只含 Signal/Risk 桶（Display 丢弃）。
- **验收**（`tests/test_r15_tv.py`，**397 passed**）：
  - 防重绘：39 指标 + 23 策略 + **77 资产**（`tv_assets.get(id).extract_features`）→ 扰动 t>T 后 `[:T]` 逐位不变；
  - 零值：全零 / 全 NaN 输入不崩溃、形状不变（含 77 资产 ×2）；
  - A股：涨跌停日新开仓被 block；
  - **第二实现**：sma 差<1e-12、ema<1e-10、rsi 暖机后<1e-8；
  - **注册表**：恰好 100 = 23 strategy + 50 indicator + 27 community，id 无重复。
- 移植过程修的 bug：**R15-NB1** supertrend `atr[0]=NaN` → fub/flb NaN 粘连 → direction 恒 1；
  **R15-NB2** stochastic_fast 用 `stoch(14,1)` → dd==kk → crossover 恒 False。
- 近似披露：c_rvi（SMA 近似）、c_stc（近似）、c_kendall（原跨品种 → 同标的 close vs volume）、
  `c_ulcer` 与 `ind_ulcer` 同公式（值完全相同）、`ind_wpr` 与 `ind_stoch` 线性等价、`c_ao/c_cmo/c_ppo/c_pgo` 等与指标层同源（属同标的的新增「社区实现」资产）。

### 1.4 相关性审计（vs 433 个 uf_*）

- 20 个 IS 采样日 × 813 池；**max |ρ| = 0.748**（ind_fisher ↔ uf_zb_kdj_k_k），无 |ρ|>0.8 → **冗余 0**。
  次高：ind_cmo 0.736（uf_talib_cmo）、c_alma 0.684、ind_ema 0.681。
- `corr_final`（与定稿 score 的横截面 rank 相关）：全部 |corr| ≤ 0.05（≈ 独立）。
- 说明：`data/factor_values` 共 538 列，其中 `uf_*` 实际 **433 个**（题面「538 个 uf_*」按全列数表述；此处用 433 uf_* 真列）。

### 1.5 TV 100 回测（`out/r15_tv_backtest.json`；5-offset 等权 top-50 hold20 cost 0.0014）

| | 结果 |
|---|---|
| 因子资产（77: 50 指标 + 27 社区） | 最好 OOS Calmar **0.951**（ind_fisher, CAGR 16.9%, IC 0.0007）；最高 CAGR 26.41%（ind_linreg, Calmar 0.649） |
| 策略资产（23） | 最好 OOS Calmar **0.461**（st_parabolic_sar, CAGR 10.4%）；最高 CAGR 15.3%（st_bar_up_dn, Calmar 0.426） |
| (a) 813 等权基准 | 6.09% / Calmar 0.2535 |
| (b) 随机分数消融 | 4.83% / Calmar 0.1876 |

- beats_a：因子 15/77、策略 6/23；beats_b：因子 20/77、策略 14/23；一致性（OOS ≥ 0.5×IS）：因子 24/77、策略 21/23。
- top10（OOS Calmar）: ind_fisher, ind_linreg, ind_hma, ind_ulcer, c_ulcer, ind_macd, st_parabolic_sar, ind_stoch, ind_wpr, st_bar_up_dn。
- **无任何资产 OOS Calmar > 1.65（候选门槛）**。

### 1.6 纳入决策 → **未纳入**

- 候选池门槛（OOS Calmar > 定稿 1.65 且 IS↔OOS 一致且非冗余）→ **0 个候选**。
- **「已评估未纳入」** → 结论：**TradingView 100 资产在 A股 813 池 / 2020-2026 上作为独立打分或策略无增量**
  （最好因子 Calmar 0.951 < 1.65；最好策略 0.461）。
- 探索性补充（非预注册，用 OOS 排名筛的 top3 因子）：把 ind_fisher / ind_linreg / ind_hma 强行加进 `icw_small`
  （`out/r15_tv_augment.json`）：
  - icw_small 基线 OOS：20.79% / −27.99% / 0.743
  - ind_fisher w=1.0 → 22.67% / 0.849（+0.106）；ind_linreg w=1.0 → 22.44% / 0.879（+0.136）；ind_hma w=1.0 → 21.38% / 0.813（+0.070）
  - best_by_is（IS 选参）= ind_linreg w=0.5：IS 0.750 / OOS 0.827
  - → 「对 icw_small 有微弱增量」，但 (i) 候选池门槛未过、(ii) 仍远低于定稿、(iii) top3 用 OOS 筛出 → **仅记录，不作 v2 定稿候选**

### 1.7 TSP 侧落地

未纳入 → 不做（N/A）。

---

## 三、扩大回测（TV 未纳入 → R14 的 11 项不变）

- R14 的 1350 网格 / 92 变体 / 14 半年度 / 4 regime / 10 敏感 / 容量 / 相位 / 极端 / 换手 / 对照 —— 数字未变。
- TV-aug 探索变体的关键项重跑（`out/r15_tv_augment.json.key_rerun`，best_by_is = ind_linreg w=0.5）：
  rolling 14 段 **10/14 正**，最差 2022H1 −28.5% MDD；phase 5 offset（cagr 0.243/0.193/0.201/0.235/0.232）；
  sensitivity cost ±50%（0.879/0.827/0.778 calmar）。

---

## 四、八条核心原则 R15（`out/r15_principles.json`）

| # | 原则 | 判定 | 关键数字 |
|---|---|---|---|
| ① | 收益×10 | **不成立** | B2 45.59% 封顶；R14 网格最大 OOS 35.11%；TV 最高 calmar 0.951（ind_fisher）/ 最高 CAGR 26.41%（ind_linreg） |
| ② | 速度×10 | **不成立** | audit e2e 1.11s（1.76×）；TV 管线 io 0.31 + compute 14.58（77 因子） |
| ③ | 回撤不变差 | **成立** | TSP −11.35% 未变；R14 最差 −9.69%；TV-aug 最差 −28.5%（探索变体） |
| ④ | 代码砍半 | **已放弃** | ASSUMPTIONS CONFLICT-R15-1（20,826 行） |
| ⑤ | 数据正确×10 | **部分成立** | 6.01~7.25× 维持；TV 因子过防重绘/零值（397 测试） |
| ⑥ | 收益可证 | **成立** | 自证 10/10 + TV 第二实现 + 77 因子 + 23 策略逐项回测 |
| ⑦ | bug 全变测试 | **成立** | 34 → **36**（R15-NB1 supertrend NaN 初始化、R15-NB2 stochastic_fast d=1 退化） |
| ⑧ | 不变量 | **成立** | 36 → **39**（I37 防重绘、I38 涨跌停禁新开、I39 零值不崩） |

**汇总：4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）**

---

## 五、产物清单

| 文件 | 说明 |
|---|---|
| `out/r15_tv_inventory.json` | **恰好 100** 资产编目（23 策略 + 50 指标 + 27 社区），含 param_space |
| `out/r15_tv_backtest.json` | 77 因子 + 23 策略 = 100 资产逐项 IS/OOS/一致性/双超 + 相关审计 + 纳入决策 |
| `out/r15_tv_augment.json` | 探索性组合试验 + TV-aug 关键项重跑 |
| `out/r15_pre.json` + `out/r15_grid_rows.json` | 前置四项数据 + R14 网格 slim rows |
| `out/r15_principles.json` | 八条原则 R15 |
| `vendor/tradingview/` | 源码快照（35 .pine）+ LICENSE + SOURCES.md |
| `scripts/tv_indicators.py` · `tv_community.py` · `tv_strategies.py` · `tv_assets.py` | 移植实现 + 100 资产注册表 |
| `scripts/r15_{pre,tv_inventory,tv_backtest,tv_augment,principles}.py` | 本轮脚本 |
| `tests/test_r15_tv.py` | 397 项（防重绘/零值/A股/二实现/注册表） |
| `AUDIT_R15.md` · `RESULT.md` · `ITERATIONS.md` · `STOP_REASON.md` · `bin/verify` [19] | 文档与门禁 |
