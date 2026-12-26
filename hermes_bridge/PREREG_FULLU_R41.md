# 预注册 R41 — 方向 A：全宇宙重建 + 规模中性作为固定前置变换

> 冻结纪律：§1–§7 在**跑实验之前**写定并**单独 commit**；§8/§9 只追加，不改判据。
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`

## 1. 本轮要解决的结构性问题

R34–R40 七轮 70 条假设全部「≈基线」或「缩池后崩」，共同的根因在 R40 被定位：

**基线分 `_score_icw_w20.npy` 的候选宇宙是被硬编码限制的。**
`build_score.py:187-196` 的 `--universe 150` 做的是「全市场取最小市值 150 只 → 与 813 池取交集」，
交集后实际只剩 37~127 只，**每日候选中位 43 只、1,190/1,927 天（61.8%）不足 m_pos=50**。
也就是说基线策略本质是「每天把候选全买」，任何改变候选池的算子都会把策略性质改掉。

**本轮假设（H0）**：候选池扩到全宇宙后（每日中位 **564** 只），
① 分数排序重新具备选择性；② 规模中性这类风险变换才有可测量的空间。

**可证伪的强预测**：
- 若扩池有效，应看到 **C10（全宇宙原分）与 C00 有实质差异**，且中性化在其上产生可测增量；
- 若扩池只是把一堆小微盘垃圾塞进来，C10 会显著劣于 C00（尤其 MDD），
  且**纯规模中性（H08）**会给出接近甚至优于所有带 alpha 的变体 → 那就说明本轮测的是小市值 beta，不是 alpha。

## 2. 数据与口径（实测）

| 项 | 值 |
|---|---|
| 新分数 | `out/_score_icw_w20_u0.npy`（`build_score.py --universe 0`） |
| 覆盖率 | **39.58%**（C00 为 3.94%） |
| 每日候选 | 中位 **564** / 均值 529.2 / max 798 / <50 天 **251/1927**（全部在 2020-01-13 之前，暖机期） |
| 构建成本 | 27.17 s / 2.9 GB（实测） |
| 因子数 | 248（与 C00 同一面板 `panel_w20`） |
| 分数口径 | K=25 / L=120 / lag=21，与 C00 完全一致（只去掉 `--universe`） |

**规模数据**：`data/research/r35_daily_basic/year=*.parquet` 的 `total_mv`（R35 已落盘）。
**行业数据**：`data/research/r39_analyst/part.parquet` 的 `industry`（PIT，T+1 生效，见 R40 §2.1）。
**波动**：`vol_matrix(ret, 60)`（harness 既有）。

## 3. 成本口径的重大警示（本轮必须如实披露）

`simulate()` 的成本是**每个调仓日一次性扣 `COST_RATE = 0.0014`**，**不随换手量变化**
（`r29_candidates.py:174`：`acc[t + 1] -= COST_RATE`）。

扩池后候选数 43 → 564，top-50 的重叠率会明显下降、换手上升，而成本仍按固定值扣 →
**本轮所有结果的成本是被低估的**。

因此本轮**强制**做三件事（§7 不变量）：
1. 报告每个候选的**换手率**（相邻调仓期 top-50 的重叠比例，及其年化）；
2. 报告 **成本敏感性**：`COST_RATE × {1, 2, 4}` 下的 Calmar；
3. 结论必须以**成本 ×4**（往返 0.56%）的版本为主判据 —— 若在该成本下 Calmar 崩掉，
   则该候选记为「不可交付（成本不支撑换手）」。

## 4. 基线 / 对照 / 十条假设（N=10，跑前冻结）

**基线（不可改）**：C00 = `_score_icw_w20.npy`（u150），OOS 7.93% / −6.0210% / Calmar 1.330 / 最差 offset 1.021。

**对照（不计入 10 条、不参与 BH/DSR）**：
- `C10_u0_raw`：全宇宙原分（无中性化）→ 本轮「新宇宙的参照」
- `C11_u0_u150`：全宇宙分再按 u150 口径裁剪（用于分离「分数变了」与「宇宙变了」）
- `C12_pure_size`：**纯规模**（`-rank(log total_mv)`，无任何 alpha）→ 小市值 beta 的对照组

| ID | 定义 | 检验什么 |
|---|---|---|
| H01 | U0 + **规模中性**（`rank(s) − rank(log total_mv)`） | 核心假设：规模中性是否是有效前置变换 |
| H02 | U0 + **半规模中性**（0.5·rank(s) + 0.5·(rank(s) − rank(log_mv))） | 是否需要全剥离 |
| H03 | U0 + 规模中性 + **波动中性**（再减 `rank(vol60)`） | 低波是否独立有增量 |
| H04 | U0 + 规模中性 + **行业中性**（R40 的 PIT 行业 demean） | 行业中性在宽池上是否终于可测 |
| H05 | U0 + **规模闸门**（剔除 log_mv 最大 50%，不做减法） | 闸门 vs 中性化的差别 |
| H06 | U0 + 规模中性 + **流动性中性**（再减 `rank(turnover_rate_f)`） | 是否只是「低换手/低流动性」效应 |
| H07 | U0 限制到 **u500** + 规模中性 | 扩到多大才有效（150 vs 500 vs 全宇宙） |
| H08 | **纯规模中性**（无 alpha） | **小市值 beta 对照组**：若它≈H01，则 H01 不是 alpha |
| H09 | U0 + 规模中性，**hold=40** | 宽池下延长持有以压换手成本 |
| H10 | U0 + 规模 + 波动 + 行业**三重中性** | 全剥离的极端情形 |

## 5. 判定规则（与 R34–R40 一致，不因本轮放宽）

- 达标 = `OOS Calmar ≥ 13.30`
- 硬约束 = `OOS MDD ≥ −6.0210%`（**对 C00 判定**，不是对新宇宙的参照 C10）
- 多重比较：**BH-FDR q=0.10** + **DSR(n_trials=10) ≥ 0.95**
- 5 offset 取**均值**，不取最优；IS 只选参、OOS 只判定
- **帕累托判定**：MDD 改善但 CAGR 下降 >0.5pp → 判「非帕累托改进（纯分散化）」
- **beta 归因闸（本轮新增）**：任何候选若与 `C12_pure_size` 的 Calmar 差 < 0.10
  → 判「主要由小市值 beta 解释」，不得记为 alpha 改进
- **成本闸（本轮新增）**：`COST_RATE × 4` 下 Calmar < 1.0 → 判「不可交付（成本不支撑换手）」

## 6. 宇宙与不变量

| 不变量 | 要求 |
|---|---|
| 宇宙一致性 | 中性化只在分数非 NaN 处做；`rank` 后 NaN 保持 NaN，**不得用 0 填充** |
| 规模 PIT | `total_mv` 用当日值（收盘后可得，次日交易）；不得用未来 |
| 行业 PIT | 沿用 R40：`searchsorted(dates, report_date, side="right")`（T+1），组内样本 <3 → NaN |
| 不得改基线 | `_score_icw_w20.npy` 与 C00 指标**不得被覆盖**；新分数用 `_u0` 后缀 |
| 换手必须计量 | 每个候选输出 `turnover_pct` 与 `annual_turnover`；缺失则该候选不判定 |
| 成本敏感性 | 必须输出 `COST_RATE×1/2/4` 三档 Calmar |
| 候选中位必须报告 | 沿用 R40 教训：`diag.cand_per_day_median` / `days_below_m_pos` |

## 7. 产物

| 文件 | 说明 |
|---|---|
| `out/_score_icw_w20_u0.npy` | 全宇宙分数（已生成，sha256 记入 manifest） |
| `hermes_bridge/scripts/r41_fullu_lab.py` | 实验 |
| `hermes_bridge/out/r41_fullu_results.json` | 结果（含 C10/C11/C12 对照 + 成本三档 + 换手） |
| `hermes_bridge/tests/test_r41_fullu.py` | 回归测试 |

复现：
```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/build_score.py --window 20 --k 25 --l 120 --universe 0 --out _score_icw_w20_u0.npy
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r41_fullu_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r41_fullu.py -q
```
