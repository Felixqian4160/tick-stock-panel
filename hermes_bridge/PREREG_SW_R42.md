# 预注册 R42 — 方向 D：行业粗粒度（195 → 申万一级 31）

> 冻结纪律：§1–§7 在**跑实验之前**写定并**单独 commit**；§8/§9 只追加，不改判据。
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`

## 1. 本轮要解决的问题

R40（行业中性化）失败的原因在 R40 §8 已被定位：**195 个东财细分行业 + 每日仅 43 个候选**
→ 组内样本中位 1~2 只，`min_group=3` 把覆盖率从 3.94% 打到 **1.29%**，候选中位 **43 → 9**。
H01/H02/H03 因此被判「未验证（候选池塌缩）」而不是「已否证」——**行业中性化从未被真正检验过**。

R41 把候选池扩到 **564/日**，本轮再把行业从 195 粗化到 **31**（申万一级），
组内样本中位从 ~2 只升到 **28~37 只** → 行业中性化第一次具备可检验条件。

**H0**：粗粒度行业中性化能把 R41·H01 的 MDD 从 **−6.35%** 压回 **≤ −6.0210%**（只差 0.33pp），
同时不牺牲 Calmar（R41·H01 = 2.074）。这是本轮唯一的硬目标。

**可证伪的强预测**：
- 若行业中性化有效 → **MDD 改善且 Calmar 不降**（帕累托改进）；
- 若它只是分散化 → MDD 改善但 CAGR 同比例下降、Calmar 不升（R38/R39/R40 的旧形态）→ 判「非帕累托」；
- 若行业维度本就无关 → Calmar 与 R41·H01 几乎相同（差 < 0.10）→ 判「行业维度无增量」。

## 2. 数据（实测）

| 项 | 值 |
|---|---|
| 来源 | Tushare `index_classify(level='L1', src='SW2021')` + `index_member_all(l1_code=…)` |
| 落盘 | `data/research/r42_sw_l1/part.parquet` |
| 行数 / 行业数 | **5,896 行 / 31 个行业** |
| 缓存覆盖 | **1,328 / 1,337**（9 只无 SW L1 标签） |
| 字段 | `l1_code, l1_name, l2_code, l2_name, l3_code, l3_name, ts_code, name, in_date, out_date, is_new` |
| `in_date` 范围 | 1990-12-19 → 2026-11-25；**838/1328 只在 2019-01-02 之前已在册** |
| **`out_date` 全为空** | 见 §6 的 PIT 局限 |
| 组大小（实测） | 2021-01-21 中位 **28**（min 1 / max 104）；2023-02-17 中位 **37**；2025-03-13 中位 **37** |

**与 R40 的 195 行业对比**：R40 组内中位 ~2 只（195 组 × 43 候选）；本轮 **31 组 × 564 候选** → 中位 28~37。

**规模口径**：沿用 R41 的权威序列 `factor_values.log_float_mv`（**不得**用 `r35_daily_basic.total_mv`）。
**波动**：`vol_matrix(ret, 60)`。

## 3. 基准与对照

**基线（不可改）**：C00 = `_score_icw_w20.npy`（u150），7.93% / −6.0210% / Calmar 1.330。

**本轮参照（关键）**：`C20_u0_size_neutral` = **R41·H01**（u0 分 + 规模中性），
13.14% / −6.35% / Calmar **2.074** / 最差 offset 1.915。**这是本轮必须超越的对象。**

其余对照（不计入 10 条、不参与 BH/DSR）：
- `C21_pure_sw_l1`：纯行业（`-rank(行业20日动量)`，无 alpha）→ 行业 beta 对照
- `C22_u0_size_noind`：与 C20 同（用于确认脚本一致性）

## 4. 十条假设（N=10，跑前冻结）

| ID | 定义 | 检验什么 |
|---|---|---|
| H01 | u0 + 规模中性 + **SW L1 行业 demean** | 核心：粗粒度行业中性能否压 MDD |
| H02 | u0 + 规模中性 + **SW L1 行业内 rank** | 序数口径（对极值更稳健） |
| H03 | u0 + **SW L1 行业 demean**（不加规模） | 行业中性是否可替代规模中性 |
| H04 | u0 + 规模 + SW L1 + **波动中性** | 三重中性 |
| H05 | u0 + 规模 + SW L1，**hold=40** | 粗粒度下延持有能否再压 MDD |
| H06 | u0 + 规模 + **SW L1 行业闸门**（剔行业内最低 50%） | 闸门 vs 减法 |
| H07 | u0 + 规模 + SW L1，**min_group=5** | 组内样本门槛敏感性 |
| H08 | **C00（u150）+ SW L1 行业 demean** | 行业中性在旧宇宙上是否也有效 |
| H09 | u0 + 规模 + SW L1 + **行业内分位加权**（行业 rank 与个股分各 50%） | 是否要保留绝对分 |
| H10 | u0 + 规模 + SW L1 + **行业动量中性**（再减行业 20 日动量 rank） | 行业 beta 是否独立有害 |

## 5. 判定规则（与 R34–R41 一致，不因本轮放宽）

- 达标 = `OOS Calmar ≥ 13.30`
- 硬约束 = `OOS MDD ≥ −6.0210%`（**对 C00 判定**）
- 多重比较：**BH-FDR q=0.10** + **DSR(n_trials=10) ≥ 0.95**
- 5 offset 取**均值**；IS 只选参、OOS 只判定
- **帕累托判定**：MDD 改善但 CAGR 下降 >0.5pp → 判「非帕累托改进（纯分散化）」
- **相对 R41·H01 的增量闸（本轮新增）**：`|ΔCalmar vs C20| < 0.10` → 判「**行业维度无增量**」
- **beta 归因闸**：`|ΔCalmar vs C21| < 0.10` → 判「行业 beta 解释」
- **成本闸**：`COST_RATE × 4` 下 Calmar < 1.0 → 判「不可交付（成本不支撑换手）」

## 6. PIT 与不变量

| 不变量 | 要求 |
|---|---|
| **`out_date` 全空的 PIT 局限（必须披露）** | 该接口只给「当前成员 + 进入日」，**没有退出历史**。含义：某股若曾从 A 行业转到 B，快照只显示 B 且 `in_date` 为进入 B 的日期 → **B 之前无标签（NaN）**。这是**保守**方向（不产生前视），但会**损失早期覆盖**。**不得声称「完整 PIT 行业历史」** |
| `in_date` 因果 | 行业标签仅在 `in_date` 之后生效（`in_date > t` → NaN）；`in_date` 为报告日口径，**按 T+1 生效**保守处理 |
| 组内样本 | `< min_group`（默认 3）→ NaN；H07 用 5 |
| 宇宙一致性 | 中性化只在分数非 NaN 处做；rank 后 NaN 保持 NaN，**不得用 0 填充** |
| 不得改基线 | `_score_icw_w20.npy` / `_score_icw_w20_u0.npy` 与 C00/C20 指标不得被覆盖 |
| 换手必须计量 | 每个候选输出 `turnover_pct` 与 `annual_turnover` |
| 成本敏感性 | 必须输出 `COST_RATE×1/2/4` 三档 |
| 候选中位必须报告 | `diag.cand_per_day_median` / `days_below_m_pos` |

## 7. 产物

| 文件 | 说明 |
|---|---|
| `data/research/r42_sw_l1/part.parquet` | SW L1 成员（已落盘） |
| `hermes_bridge/scripts/r42_swlab.py` | 实验 |
| `hermes_bridge/out/r42_sw_results.json` | 结果（含 C20/C21 对照 + 成本三档 + 换手 + diag） |
| `hermes_bridge/tests/test_r42_sw.py` | 回归测试 |

复现：
```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r42_swlab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r42_sw.py -q
```
