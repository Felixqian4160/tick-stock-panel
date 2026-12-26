# 预注册 R46 — 结构性上限：Calmar 与 Sharpe 的比例恒等式（不是再找 alpha）

> 冻结纪律：§1–§6 在**跑实验之前**写定并**单独 commit**；§7/§8 只追加，不改判据。
> 复现前提：`export TICK_HEAVY_MIN_AVAILABLE_BYTES=0`

## 1. 本轮要解决的问题

R34–R45 共 **12 轮 / 120 条**预注册假设，全部满足同一个形态：**MDD 与 CAGR 同向变动，Calmar 不升**。
每轮都被判「纯分散化」。R45 还给出了教科书式单调性（cap 收紧 → MDD 改善 → CAGR 下降 → Calmar 单调下降）。

**本轮不再找 alpha**，而是回答一个更根本的问题：

> 「OOS Calmar ≥ 13.30 且 MDD 不劣于 −6.0210%」这个目标组合，
> 在当前约束集（纯多头、无杠杆、A 股、日频、成本 0.0014）下，是**尚未找到**还是**结构上不可达**？

如果答案是「结构不可达」，则按最高原则 1 与冲突优先级（回撤不劣化 > 可证实收益），
必须给出**证据 + 帕累托前沿 + 下一步扩展路径**，且**不得降低目标**。

## 2. 判据的数学形式（先写死，再验证）

三个指标的定义（`r29_candidates.metrics_from_daily` 口径）：

```
CAGR   = 年化复利收益
MDD    = min_t ( NAV_t / max_{s<=t} NAV_s - 1 )        （≤ 0）
Calmar = CAGR / |MDD|
Sharpe = mean(r_d) / std(r_d) * sqrt(244)              （rf = 0）
```

**核心恒等式（本轮要验证的对象）**：

```
Calmar / Sharpe = σ_annual / |MDD|
```

推导：`Sharpe = CAGR/σ` 在 rf=0 且用同一 CAGR 时成立（两者都由同一条日收益序列年化而来），
故 `Calmar/Sharpe = (CAGR/|MDD|) / (CAGR/σ) = σ/|MDD|`。
该比值只依赖**收益分布形状**（波动率与回撤深度的比），**与收益水平无关**。

**推论（本轮 H0）**：若 `σ/|MDD|` 在 120 条候选上近似常数，
则「10× Calmar」在数学上等价于「10× Sharpe」——
而任何**风险标量**（仓位缩放、暴露闸、行业上限、事件否决）都只缩放 σ 与 |MDD| 的分子分母，
**必然保持 Calmar/Sharpe 不变，因此不可能单独提高 Calmar**。

## 3. 假设（H0–H3，跑前冻结）

| ID | 假设 | 证伪条件 |
|---|---|---|
| **H0** | 120 条候选的 `Calmar/Sharpe` 比值离散度极小（CV < 0.15）→ Calmar 只是 Sharpe 的线性重标度 | CV ≥ 0.15 |
| **H1** | 达成 Calmar ≥ 13.30 且 \|MDD\| ≤ 6.0210% 所需 CAGR = **80.08%**；所需 Sharpe = 该 CAGR / 实测 σ | 若所需 Sharpe 落在历史上 A 股纯多头策略可达区间（≤ 3.0）内，则目标不算结构性不可达 |
| **H2** | 120 条候选的 Sharpe 上界远低于所需 Sharpe（差 ≥ 3 倍） | 若最大 Sharpe ≥ 所需 Sharpe 的 1/3 |
| **H3** | 帕累托前沿上不存在「Calmar ≥ 基线 且 MDD ≤ 基线」的点（除 C20 类破 MDD 者） | 若存在同改善点 |

**H1 的 σ 取值口径**：用**基线 C00 的 OOS 年化波动率**（由 `oos_daily_mean` 重算），
不使用候选的 σ —— 因为候选的 σ 已被风险标量压缩，用它会让「所需 Sharpe」偏小、结论偏乐观。

## 4. 数据与口径（冻结）

| 项 | 值 |
|---|---|
| 候选来源 | `out/r34_external_results.json` … `out/r45_indcap_results.json`（12 份，共 120 条） |
| 基线 | C00：OOS CAGR **7.9343%** / MDD **−6.0210%** / Sharpe **0.949** / Calmar **1.3297** |
| 目标 | OOS Calmar ≥ **13.30**（= 1.3297 × 10），且 MDD ≥ −6.0210% |
| OOS 区间 | 2025-01-01 → 2026-12-11（锁定，不重跑） |
| 口径 | close 逐标的、5-offset 均值、成本 0.0014 往返 |

## 5. 不变量（I1–I5）

- **I1 口径一致**：所有候选的 `oos` 指标必须来自同一 `metrics_from_daily` 实现（同目录同函数）
- **I2 恒等式**：`Calmar == CAGR/|MDD|` 对每条候选必须成立（容差 1e-9），否则该条数据不可用
- **I3 不混轮次**：每条候选必须带来源文件名，报告中必须能追溯到轮次
- **I4 不删候选**：120 条全部进表，不得只挑「好看的」
- **I5 不伪造 σ**：所需 Sharpe 必须用**实测** σ，不得用假设值

## 6. 判定规则

| 判据 | 门槛 |
|---|---|
| H0 | `CV(Calmar/Sharpe) < 0.15` |
| H2 | `max(Sharpe) < 所需Sharpe / 3` |
| **结论措辞** | 只有 H0 ∧ H2 同时成立，才允许写「**结构性不可达（当前约束集下）**」；否则只能写「当前已试路径未达标」 |
| 目标 | **不降级**：报告里必须同时写出「目标不变」与「所需 Sharpe」两个数字 |

## 7. 产物

| 路径 | 内容 |
|---|---|
| `scripts/r46_bound_lab.py` | 恒等式验证 + 上限推导 + 帕累托前沿 |
| `tests/test_r46_bound.py` | I1–I5 + 结构（≥6 条） |
| `out/r46_bound_results.json` | 结果（只落盘，`out/` 被 gitignore） |
| `ACCEPTANCE_PACKAGE_R46.md` | 12 节验收 |
| `R46_ARTIFACT_MANIFEST.json` | 文件 sha256 |
| 判据 `㉔` | 机器判据 |

**复现**：
```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r46_bound_lab.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r46_bound.py -q
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```

## 8. 已判定为阻塞的路径（本轮登记，不再重试）

| 路径 | 证据 | 判定 |
|---|---|---|
| akshare 分钟线 `stock_zh_a_hist_min_em` | **6 次** `ConnectionError: RemoteDisconnected`，含**近期区间**（本应有数据）→ 是限流/断连而非历史深度不足 | **网络级阻塞**（同错误纠正 2 次后登记） |
| TSP `sync_minute` | HTTP 403 需 Pro+（早前实测） | 权限阻塞 |
| `moneyflow` 主力资金 | 已判伪黑名单 | 已否证 |
