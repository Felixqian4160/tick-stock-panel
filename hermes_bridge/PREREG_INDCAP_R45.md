# 预注册 R45 — 方向 D-2：行业权重上限（industry weight cap）

> 冻结纪律：§1–§7 在**跑实验之前**写定并**单独 commit**；§8/§9 只追加，不改判据。
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`
> 前序：R42（行业等权 demean）已测，MDD 改善但 Calmar 下降 → 判「纯分散化」；
> R43 追加诊断（`PREREG_EVENT_R43.md` §11.1）显示 **2025-09-01→09-04 的 3 天回撤里
> 电子（SW L1 `ind_18`）一个行业占 38.7%**（−12.55pp / −32.40pp）。
> **「行业权重上限」是这个诊断指向、而 R42 从未测过的机制**（R42 只测了等权 demean / 行业内 rank）。

## 1. 本轮要解决的问题

**H0**：在 C20（R41·H01 基础分）的持仓层加**行业权重上限**，能把 MDD 从 **−6.3483%**
压到 **≤ −6.0210%**（通过 MDD 硬约束），**且不牺牲 Calmar**（≥ 2.0744）。

**与 R42 的区别**（必须写清，避免被当成重复）：
- R42 的 `ind_dm` 是**改分数**（行业内 demean 打分）；本轮是**改权重**（分数不变，只限行业总权重）。
- R42 的 `in_ind_rank` 是**排名归一**；本轮是**水填式权重上限**（触顶行业缩到 cap，缺口按比例还给未触顶行业）。
- 两者对「电子 38.7% 集中」这个具体回撤的作用路径完全不同。

## 2. 数据（实测，前序结论直接引用）

| 项 | 值 |
|---|---|
| 行业标签 | `data/research/r42_sw_l1/part.parquet`（SW L1，31 类），`build_sw_industry(dates, syms)`，`in_date` 之后生效 |
| 标签覆盖率 | 全网格 85.67%（R42 实测） |
| **top-50 未标注率** | p50 **4.0%** / 均值 7.5% / 最大 28.0% |
| top-50 覆盖行业数 | p50 **15** / 均值 15.0 |
| **单行业权重分布（C20, 84 期）** | p50 **24.5%** / p75 27.3% / p90 **30.6%** / p99 34.8% / max **38.8%** |
| **cap 约束力** | >0.30 只有 **11.9%** 的调仓期；>0.20 有 **72.6%**；>0.15 有 **96.4%** |

⇒ cap 必须选在 **0.10~0.30** 才有效力；0.30 太松（只 binds 12%）。

## 3. 基准与对照

| 对照 | 取值 | 说明 |
|---|---|---|
| **C00** | 7.9343% / −6.0210% / 1.3297 | u150 基线，**不可改** |
| **C20** | 13.1431% / −6.3483% / 2.0744 | 本轮基础分（R41·H01）|
| **C42** | 8.1244% / −4.6485% / 1.7440 | R42·H01（参考，只用于 H07） |
| **C23 空 cap 对照** | 必须逐位等于 C20 | **I6**：cap=∞ 时权重不变 |

一律：`hold=20, m_pos=50, mode=invvol, exposure=min(breadth 0.65/0.20, mom 0.00/−0.10)`,
`sticky=1.0`, `cost_roundtrip=0.0014`, 5 offset 取均值, OOS 2025-01-01→2026-12-11 锁定。

## 4. 十条假设（N=10，跑前冻结）

机制 A = **权重层水填式上限**（`apply_ind_cap`）：太大行业缩到 cap，省出的质量按比例
还给「未触顶」的行业，迭代至收敛。**NaN 行业归入「未知」一组，同样受 cap 约束**。

| ID | 机制（只改一个旋钮） | 预期 |
|---|---|---|
| H01_cap30 | cap 0.30（权重层，重分配） | 轻约束（binds 12%） |
| H02_cap25 | cap 0.25 | 中约束（binds ~50%） |
| H03_cap20 | cap 0.20 | 主假设（binds 73%） |
| H04_cap15 | cap 0.15 | 重约束（binds 96%） |
| H05_cap10 | cap 0.10 | 极端约束 |
| H06_cap20_cash | cap 0.20，**不重分配**（缺口留现金 → 暴露按 Σw 缩小） | 与 H03 区分「重分配是否必要」 |
| H07_cap20_c42 | cap 0.20 套在 **C42** 基础分上 | 看是否在低 MDD 基础上再改善 |
| H08_cap20_refill | **选股层** cap（行业超 20% 就不再选入，空位用次高分其他行业补） | 权重层 vs 选股层 的对照 |
| H09_cap25_refill | 选股层 cap 0.25 | H08 的松档 |
| H10_ind_eq | 行业等权（每行业总权重 1/K）+ 行业内 invvol | 最强干预 |

**单变量纪律**：H01–H06、H10 只改「权重」；H08–H09 只改「选股」；H07 只换基础分。
**不改**：打分公式、候选池、hold、m_pos、exposure、成本。

## 5. 判定规则

| 判据 | 门槛 |
|---|---|
| **主判据** | **vs-C20 配对检验**（逐 offset 日收益差）+ **BH FDR q=0.10**。**只有这个能判「有效」**。 |
| 辅助参考 | vs-C00 显著性标 `reference_only`（R43 §8.3 已证共享基准假象） |
| **MDD 硬约束** | **OOS MDD ≥ −6.0210%**（基线 C00 的 MDD，**按硬约束优先级高于收益**） |
| 帕累托判定 | MDD 改善 **且** CAGR 不掉 >0.5pp **且** Calmar ≥ C20 → 「帕累托改进」；否则「纯分散化（拒绝交付）」 |
| 多重比较 | n_trials=10；DSR ≥0.95 才叫显著；BH q=0.10 |
| 成本稳健 | 成本 ×4 后 Calmar ≥ 1.0 |
| 候选池雷 | 候选/日 中位 ≥ 50（本机制不删候选，仅为阀门） |
| 空 cap 对照（I6） | `|C23 − C20| ≤ 0.02` |
| 逐 offset | MDD 改善 5/5 才算稳健（记入结果，不单独当 cannon） |

**预注册的 10× 目标**：OOS Calmar ≥ 13.30（**目标不变，本轮不降级**）。

## 6. 不变量（I1–I7）

- **I1 因果**：`ind[t]` 只能用 `in_date <= t` 的标签（`build_sw_industry` 已按 `searchsorted(side='right')` 做 T+1）
- **I2 空 cap**：`cap=∞` 时必须**逐位**等于 C20 的权重与日收益（I6 断言）
- **I3 权重和**：每次调仓 `Σw = 1`（`cap` 重分配后**不得** `Σw > 1` → 无杠杆）；H06 故意 `Σw<1`（记 `sum_w` 均值）
- **I4 不改变选股**（H01–H07, H10）：持仓集合必须与 C20 完全相同
- **I5 不引入 NaN**：cap 后 `w` 必须全部 finite 且 ≥ 0
- **I6 空事件/空cap 对照**：`C23 == C20`
- **I7 5-offset 均值**：不取单 offset 最优；报 5/5 逐 offset

## 7. 产物

| 路径 | 内容 |
|---|---|
| `scripts/r45_indcap_lab.py` | 实验（10 候选 + 4 对照） |
| `tests/test_r45_indcap.py` | 8+ 条（I1–I7 + 结构） |
| `out/r45_indcap_results.json` | 结果（**只落盘，不入 git**，`hermes_bridge/out` 被忽略） |
| `ACCEPTANCE_PACKAGE_R45.md` | 12 节验收 |
| `R45_ARTIFACT_MANIFEST.json` | 文件 sha256 |
| 判据 `㉓` in `scripts/r32_acceptance_check.py` | 机器判据 |

**复现**：
```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r45_indcap_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r45_indcap.py -q
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```