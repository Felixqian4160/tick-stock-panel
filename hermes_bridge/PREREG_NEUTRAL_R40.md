# 预注册 R40 — 行业中性化与结构风险变换（免费数据，本机可得）

> 冻结纪律：§1–§7 在**跑实验之前**写定并**单独 commit**；§8/§9 只追加，不改判据。
> （R39 教训 #14：预注册未单独提交 → git 无法证明冻结时点。本轮恢复 R38 的做法。）

## 1. 路线假设

**H0**：前六轮（R34–R39，60 条）把新信息作为**打分腿**混入，全部否证。
本轮换**正交方向**：不动 alpha 来源，改**风险的横截面结构**。

若基线分（25 因子 ICW 技术分）带有显著的行业/规模/波动倾斜，那么
**中性化是降低 MDD 的合法手段**——而 MDD 是硬约束、Calmar 的分母。
Calmar = CAGR / |MDD|，在 CAGR 不变时降低 MDD 就能提高 Calmar，这是**唯一不需要新 alpha 的合规路径**。

**可证伪的强预测**：若中性化有效，应看到 **MDD 改善且 CAGR 基本不变**（Calmar 上升）；
若中性化只是「分散化稀释」，则 MDD 改善同时 CAGR 下降、Calmar 不变或更差（与 R38/R39 的
「低暴露换低回撤」形态相同）→ 记为**非帕累托改进**。

## 2. 数据可得性（实测）

| 项 | 实测 |
|---|---|
| 行业来源 | `data/research/r39_analyst/part.parquet` 的 `industry` 列 |
| 行业覆盖 | **非空 92,252 / 92,282**；覆盖股票 **1,284 / 1,284**；**195 个行业值** |
| **多行业股票** | **520 / 1284 只出现过 >1 个行业值**（1 值 764 / 2 值 474 / 3 值 45 / 4 值 1） |
| `instruments` 是否有行业 | **无**（13 列：symbol/name/code/exchange/region/type/listing_date/total_shares/float_shares/tick_size/limit_up/limit_down/as_of） |
| 规模来源 | `data/research/r35_daily_basic/year=*.parquet` 的 `total_mv`（1,293,893 行/年） |
| 波动来源 | 收益缓存算出的 60 日波动（harness `vol_matrix(ret, 60)`） |

### 2.1 行业必须按 PIT 重建（关键）

**520/1284 只股票的行业标签随时间变化**，用「最新快照」回填历史是**前视**
（会用到当时还不知道的行业重分类）。

本轮的 PIT 行业序列：对每只股票，`industry(t)` = **最近一份已生效研报**的 `industry`；
生效时点沿用 R39 的 `searchsorted(dates, report_date, side="right")`（报告日 **T+1**）。
无任何研报的股票（53 只）行业为 NaN → 见 §3 的宇宙口径。

## 3. 宇宙口径（预先声明，不留事后选择空间）

中性化需要行业标签，因此本轮 10 条假设的**候选宇宙 = 基线宇宙 ∩ 有 PIT 行业标签**
（约 1,284 只，占 1337 的 96%）。

- **基线 C00 仍用原宇宙**（不裁剪），两者差异在报告里显式说明
- 为避免「裁宇宙」本身造成的差异被误读为中性化的功劳，本轮**额外报一条
  `C01_universe_only`**：基线分 × 同一裁剪宇宙，作为对照（不计入 10 条假设、不参与 BH/DSR）
- **若某假设的表现 ≈ C01 而非 C00**，说明效应来自宇宙裁剪而非中性化 → 如实归因

## 4. 派生量（严格因果）

- `ind_code(t, i)`：PIT 行业整数编码（NaN = 无标签）
- **行业 demean**：`s − mean_{j∈行业(i), j∈宇宙}(s_j)`（逐日、逐行业内）
- **行业 zscore**：`(s − mean) / std`（std=0 → NaN）
- **行业内 rank**：`rank(s | 行业内) / n_industry`，落在 (0,1]
- **半中性**：`0.5 * pct_rank(s) + 0.5 * pct_rank(industry_demean)`
- **行业动量**：`ind_mom20(t, industry)` = 该行业成分股过去 20 日均收益（仅用 t−1 及之前）
- **规模中性**：`pct_rank(s) − pct_rank(log(total_mv))`
- **波动中性**：`pct_rank(s) − pct_rank(vol60)`
- **行业等权**：每行业内只保留该行业分位前 `ceil(50/195)≈1` 只 → 用「行业内 rank ≥ 阈值」实现

## 5. 十条假设（N=10，跑前冻结）

| ID | 定义 | 检验什么 |
|---|---|---|
| H01 | 基线分 → **行业 demean** | 纯行业中性是否改善 Calmar |
| H02 | 基线分 → **行业 zscore** | 尺度归一是否有额外效果 |
| H03 | 基线分 → **行业内 rank** | 序数口径（对极值更稳健） |
| H04 | 基线分 → **半中性**（0.5 原分 + 0.5 行业 demean） | 部分中性是否更好 |
| H05 | 基线分 → **行业内 rank ≥ 0.9 闸门**（每行业只留最强 10%） | 行业分散是否能压 MDD |
| H06 | 基线分 + **行业 20 日动量**（50/50） | 行业轮动是否补回 CAGR |
| H07 | **纯行业动量**（无个股 alpha） | 行业 beta 本身有无 alpha |
| H08 | 基线分 → **规模中性**（−rank log total_mv） | 小市值倾斜是否是 MDD 来源 |
| H09 | 基线分 → **行业 + 规模双重中性** | 叠加是否更优 |
| H10 | 基线分 → **行业 + 规模 + 波动三重中性** | 极端情形：全风险因子剥离 |

## 6. 判定规则（与 R34–R39 完全一致，不因本轮调整）

- 达标 = `OOS Calmar ≥ 13.30`（基线 1.330 × 10）
- 硬约束 = `OOS MDD ≥ −6.0210%`
- 多重比较：**BH-FDR q=0.10** + **DSR(n_trials=10) ≥ 0.95**
- 5 offset 取**均值**，不取最优；IS 只选参、OOS 只判定
- **帕累托判定（本轮核心）**：同时比较 `CAGR` 与 `MDD`。
  若 MDD 改善但 CAGR 同比例下降 → 判「非帕累托改进（纯分散化）」，
  **不得写成「中性化有效」**
- **归因闸**：任何假设若与 `C01_universe_only` 差异 < 0.5%（Calmar）→ 判「效应来自宇宙裁剪」，
  不归因于中性化

## 7. 一致性不变量

| 不变量 | 要求 |
|---|---|
| 无前视 | 行业按 PIT（报告日 T+1）；行业动量只用 t−1 及之前；`shift(-N)` 静态扫描须为 0 |
| 宇宙一致性 | 中性化只在「基线宇宙 ∩ 有行业标签」内做；不得把 NaN 当 0 |
| std=0 保护 | 行业内只有 1 只或全部同分 → zscore 必须 NaN，不得除零得 inf |
| 组内样本量 | 行业内样本 < 3 的，demean/zscore 结果记 NaN 并**计数报告** |
| 对照必须存在 | `C01_universe_only` 必须跑；缺失则归因闸失效，本轮不得下结论 |

## 8. 产物

| 文件 | 说明 |
|---|---|
| `hermes_bridge/scripts/r40_neutral_lab.py` | 实验 |
| `hermes_bridge/out/r40_neutral_results.json` | 结果（含 C00、C01 对照） |
| `hermes_bridge/tests/test_r40_neutral.py` | 回归测试 |

复现：
```bash
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r40_neutral_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python -m pytest hermes_bridge/tests/test_r40_neutral.py -q
```
