# AUDIT_R22 — 纯因子暴露与收益分解（自实现，不引 alphapurify）

> 轮次：R22 ｜ 日期：2026-12-23 ｜ 范围：`hermes_bridge/scripts/r22_pure_exposure.py`
> 目的：回答「这个因子是不是 beta / 波动率 / 小市值的复刻」——即因子收益里有多少是风格，多少是个股特异。

---

## 1. 来源与做法

通读 `alphapurify 1.0.6`（PyPI，MIT，作者 Elias Wu）的
`Exposures.py` / `APr_utils.py` / `AlphaPurifier.py` 源码，**不引入该包**，
只把方法按我们自己的因果约定重写。

包已核实存在：`pypi.org/pypi/alphapurify` → HTTP 200，v1.0.6，
依赖 polars/pandas/duckdb/plotly/numpy/scipy/pyarrow/joblib/scikit-learn/tqdm。

---

## 2. 与 alphapurify 的三处刻意差异

### 2.1 前瞻收益方向（最重要）

alphapurify `PureExposures.calc_stats`：

```python
price_fut = price.shift(1).over(symbol)     # polars 正 shift = 取历史
fut_ret   = price_fut / price - 1           # = -(price[t]/price[t-1] - 1)
```

它的 `__init__` 已 `sort([symbol, trade_date])` **升序**，所以 `shift(1)` 拿到的是
**前一日**价格。`fut_ret` 因此是「昨日→今日」收益的**相反数**，却与**当日**因子配对。

我们坚持 `fwd_ret[t] = close[t+h] / close[t] - 1`，
用 `test_fwd_return_uses_future_price` 锁死方向（含反证断言 `r[1] > 0`）。

> 除非调用者自己把 `price` 列预替换成次日价格，这个方向才对——文档里没有这一条。

### 2.2 分箱方向

alphapurify 用 `rank("average", descending=False)`，`quantile = floor(pos*bins/n)+1`
→ **第 1 组是最小值**（其教程写的是「第1组因子最大」，相反）。
我们不做分箱，直接 `w = z_f / Σ|z_f|`，方向由因子自身符号决定，不隐式翻转。

### 2.3 A 股可交易性

alphapurify 全文 `涨停` / `limit_up` / `停牌` / `tradable` 命中 **0 次**。
我们提供 `--tradable`：剔除 `volume=0`（停牌）与 `consecutive_limit_ups>=1`（entry 日涨停买不进）。
实测 2025 年：194,097 → 193,030 行（剔除 0.55%）。

---

## 3. 分解恒等式（第一版写错，被测试抓出来）

```
第二阶段（逐日截面回归）:  fwd_ret = a + Σ_k b_k·style_k + e
    a   = 纯 alpha（截距）
    b_k = 风格 k 的纯因子收益

组合侧:  w = z_f / Σ|z_f|      (gross 暴露 = 1)
        expo_k = Σ w·style_k
        net    = Σ w           (净暴露，通常 ≈ 0)

精确恒等式:
    port_ret = a·net  +  Σ_k expo_k·b_k  +  w·e
               净暴露alpha   风格贡献       个股残差
```

**第一版错误**：写成 `port_ret = a + Σ expo·b`，隐含假设 `Σw = 1`。
但 `w = z/Σ|z|` 的净暴露 `Σw ≈ 0`（因子截面均值近零），漏掉了 `a·Σw` 这一项。
`test_decomposition_closes` 断言 `max_recon_gap < 1e-9` 直接把它抓出来。

修正后实测 `max_recon_gap = 2.6e-18`（数值精确闭合）。

---

## 4. 实测结果（2025 年，horizon=1 日，styles=size+vol+mom，--tradable）

组合 = 因子截面 z 值归一（gross=1，美元中性），242 个交易日。
下表是**可加的算术和**（几何累计无法按分量拆开，见 §3）：

| 因子 | 组合 | 净暴露alpha | 风格 | 个股残差 | 风格占比 | 残差占比 |
|---|---|---|---|---|---|---|
| `turnover_rate` | **+9.81%** | −0.42% | **+6.63%** | +3.60% | **+67.6%** | +36.7% |
| `uf_gtja_067` | +1.63% | −0.00% | −1.75% | **+3.38%** | −107.7% | +207.9% |
| `uf_gtja_001` | +1.42% | +0.04% | +0.31% | +1.06% | +22.1% | +75.1% |
| `amihud_20d` | −1.93% | −0.05% | +1.59% | −3.47% | −82.2% | +179.7% |
| `momentum_20d`（styles 换 rsi） | −2.48% | +0.01% | +1.16% | −3.64% | −47.0% | +147.2% |
| `uf_gtja_009` | −3.88% | −0.11% | −2.55% | −1.22% | +65.7% | +31.4% |

闭合检查：`max|port_sum − (alpha+style+resid)| = 3.5e-17`（精确）。

### 4.1 怎么读这张表

**占比为负不是错误**，是风格与因子反号（风格在拖后腿），此时看绝对量更清楚：

- `turnover_rate`：+9.81% 里 **+6.63% 来自风格**（小市值/低波/反转），个股特异只有 +3.60%
  → **三分之二是风格复刻**。
- `uf_gtja_067`：风格 −1.75%（拖累），个股残差 +3.38% 才是来源
  → **个股特异因子，不是风格**。
- `uf_gtja_001`：残差 +1.06% / 风格 +0.31%，75% 个股特异。
- `uf_gtja_009`：负收益 −3.88% 里 −2.55% 是风格拖累，−1.22% 是个股
  → 亏在风格上，不是因子选股错。

**核心结论：三个 GTJA 因子在 2025 年不是风格复刻；`turnover_rate` 是。**

### 4.2 净暴露 alpha 恒接近 0，别拿它当「纯 alpha」

六行里 `alpha` 的绝对值都 ≤ 0.42%。原因不是巧合：`w = z/Σ|z|` 的净暴露
`Σw ≈ 0`，而 `alpha_contrib = a·Σw`，所以**截距项对组合收益的贡献在美元中性下结构性地接近 0**。

判断因子本质要看 **风格 vs 个股残差** 的对比，不是看截距。

### 4.3 `mean_r2` 不是因子属性

实测 `mean_r2` 对所有因子几乎相同（0.0838 / 0.0839 / 0.0810）。
R² 只由 `y`（未来收益）和 `X`（风格）决定，**与因子无关**。
正确读法是「**这三个风格能解释多少截面日收益方差**」——2025 年是 **8.4%**，
其余 91.6% 与 size/vol/mom 无关。

同一栏位对不同因子重复出现同一数值就是这个原因，不是缓存 bug。

## 5. 这个工具**不是**策略回测

`portfolio_cum` 是 gross=1、**日频换手、不含任何成本**的诊断量。

`turnover_rate` 那个 +9.82%/年（242 天）看着可观，但日频往返成本约 0.14%
（fee 0.0002 + slip 5bps，按我们既有口径）→ **扣成本后必亏**。

它的用途只有归因：**告诉你收益来自风格还是个股特异**。任何收益数字都不能当预期。

---

## 6. 测试（12 条，全过）

`tests/test_r22_pure_exposure.py`：

| 测试 | 锁住什么 |
|---|---|
| `test_fwd_return_uses_future_price` | 方向必须是 `close[t+1]/close[t]-1`，且 `>0` |
| `test_fwd_return_horizon_2` | h=2 取 `close[t+2]` |
| `test_fwd_return_respects_symbol_boundary` | 跨 symbol 不串（A 的末日不接 B 的首日） |
| `test_mad_winsorize_clips_outlier` | MAD 夹住极端值，中位数附近不动 |
| `test_xs_zscore_constant_section_is_null` | 零方差截面给 null，不填 0 |
| `test_xs_zscore_normalizes_per_date` | 逐日归一（ddof=1，与 polars 一致） |
| `test_decomposition_closes` | `max_recon_gap < 1e-9` |
| `test_factor_equal_to_style_yields_near_zero_alpha` | 因子=风格时 `style_share>0.9`、`|resid_share|<0.1` |
| `test_tamper_last_date_does_not_change_earlier` | 改动末日因子不影响历史截面（因果） |
| `test_tradable_mask_filters_suspension_and_limit_up` | 停牌/涨停被剔除 |
| `test_resolve_styles_expands_presets` | 预设展开 + 去重 |
| `test_arithmetic_shares_add_up` | 算术和分解闭合（几何累计不可加） |

---

## 7. 用法

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge

# 看有哪些风格预设
../backend/.venv/bin/python scripts/r22_pure_exposure.py --list-styles

# 单个因子归因
../backend/.venv/bin/python scripts/r22_pure_exposure.py \
    --factor uf_gtja_001 --years 2025 --horizon 1 \
    --styles size,vol,mom --tradable --out out/r22_uf_gtja_001.json
```

因子不能同时出现在 `--styles` 里（会完全共线），脚本直接 `ap.error` 拒绝，
不静默剔除——避免把建模选择藏起来。

---

## 8. 已知限制

1. **没有行业中性**：面板 `instruments.parquet` 无行业列，`factor_values` 也无。
   行业中性在该数据下不可做（记为数据缺失，不得写成「行业中性无效」）。
2. **只测了 horizon=1**：20 日持有的分解未跑。持有期越长，`fwd_ret` 重叠越严重，
   截面回归的 t 值会虚高，需要 Newey-West 修正——未做。
3. **风格集合有限**：只用 size / vol / mom（+rsi）。beta 未构造（需要指数收益序列，
   面板有 `mkt_ret_1d` 但个股 beta 未预计算）。
4. **`mean_r2` 不是因子属性**（见 §4.2），别拿它给因子排序。
5. **未接入 TSP**：这是纯诊断脚本，不产生 score、不驱动回测。
   按「最终必须基于 TSP 实现」的铁律，它只用于研究判断，不作为策略交付。
