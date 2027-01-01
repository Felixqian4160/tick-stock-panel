# REPORT_R15 — TradingView 100 资产集成 · 产物总览

> 日期：2026-12-20｜目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
> TSP 源码零改动（`git status` 无 backend 改动）｜所有数字取自真实落盘 JSON，未手算。

## 0. 一句话结论

**R15 闭合。** `bash bin/verify` → **158 PASS / 0 FAIL / 0 SKIP（exit 0）**；`pytest` → **710 passed / 3 skipped**；`ruff` → All checks passed。
**TradingView 100 资产（23 策略 + 50 核心 ta.* 指标 + 27 社区开源脚本）在 A股 813 池 / 2020-2026 无独立增量** → 候选池 0 → **未纳入**，定稿不变（trunc 18.71% / −11.35% / Calmar 1.65 / 664 笔 / 暴露 0.5013）。
**八条原则 R15：4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）。**

---

## 1. 交付物（文件 → 说明）

| 文件 | 大小 | 说明 |
|---|---:|---|
| `out/r15_tv_inventory.json` | 81,839 B | **恰好 100 条** TV 资产编目：23 策略 + 50 指标 + 27 社区；每条含 id/name/type/kind/pine_version/source_availability/core_logic/ashare_fit/ported/port_fn/param_space(Signal+Risk)/default_params |
| `out/r15_tv_backtest.json` | 177,747 B | 77 因子 + 23 策略 = 100 资产的逐项 IS/OOS 指标、排名、一致性、beats_a/beats_b、相关审计（433 uf）、corr_final、纳入决策 |
| `out/r15_principles.json` | 3,329 B | 八条核心原则 R15 判定 |
| `out/r15_pre.json` | 23,194 B | 前置四项：IS↔OOS 诊断 / 254 相位配置 / beats_b 定稿 / ④ 放弃 |
| `out/r15_grid_rows.json` | 551,019 B | R14 1350 网格 slim rows（前置四项用） |
| `out/r15_tv_augment.json` | 10,210 B | 探索性「TV 因子加入 icw_small」组合试验 + 关键项重跑（rolling/phase/sensitivity） |
| `out/r15_verify_block.txt` | 3,014 B | `bin/verify` 段 **[19]** 的源文件（已 splice 进 `bin/verify`） |
| `out/snapshots/r15_verify.txt` | 12,369 B | verify 全量输出快照（158 PASS） |
| `AUDIT_R15.md` | 14,177 B | 完整审计：前置四项 + TV 移植审计 + 防重绘/零值测试报告 + 八条原则 |
| `RESULT.md`（R15 块） | — | 最新结论块（R15 置顶） |
| `ITERATIONS.md`（R15 节） | — | R15 迭代记录（含 R15-100 改定） |
| `STOP_REASON.md`（R15 节） | — | 停止依据（停止条件 ① 命中） |
| `ASSUMPTIONS.md` | 21,081 B | 追加 **CONFLICT-R15-1**（④ 代码砍半正式放弃）与 **CONFLICT-R15-2**（TV 站点被拦 → 文档重建 + stars 代理） |
| `scripts/tv_indicators.py` | 601 行 | 公共算子 + 50 核心指标（本轮新增 15：hma/ao/efi/eom/fisher/kst/mass/pgo/ppo/qstick/rvi/stc/stochrsi/uo/vortex） |
| `scripts/tv_community.py` | 237 行 | 27 个社区脚本（COMMUNITY dict + `_kendall`/`_mnma`） |
| `scripts/tv_strategies.py` | 268 行 | 23 策略 state 矩阵 + `apply_ashare_mask`（涨跌停禁新开仓 / 停牌 / T+1） |
| `scripts/tv_assets.py` | 323 行 | **100 资产注册表** + 统一接口 `extract_features` / `generate_signals` / `get_param_space`（`assert len(ASSETS)==100`） |
| `scripts/r15_pre.py` · `r15_tv_inventory.py` · `r15_tv_backtest.py` · `r15_tv_augment.py` · `r15_principles.py` | — | 本轮 5 个脚本（可复现，读 TSP 只读数据） |
| `tests/test_r15_tv.py` | 229 行 / **397 tests** | 防重绘（39 指标 + 23 策略 + 77 资产）、零值（全零/全 NaN）、A股涨停、第二实现、100 注册表 |
| `vendor/tradingview/` | 35 `.pine` | 源码快照 + GPL-3.0 `LICENSE` + `SOURCES.md` + tree_paths.txt（210 .pine） |

---

## 2. 关键数字

### 2.1 前置四项
| 项 | 结论 |
|---|---|
| ① IS↔OOS −0.345 | Pearson −0.345 / Spearman −0.236 / trim −0.304；组内中位全负（K −0.38、L −0.34、M −0.15、hold −0.58、l1 −0.40、vt −0.35）→ 根因 **IS/OOS 分布差异（机制翻转）**；IS 前 10 名 OOS 均值 1.898 < 随机 2.133 < IS 后 10 名 3.324 → IS 选参仍必须，但「IS 排序预测 OOS」被证伪 |
| ② 254 个 ≥3/5 配置 | ge3 中位 OOS Calmar **2.443**（全网格 2.047）、CAGR **18.58%**（16.07%）、最差 MDD −8.77%；**208/254 ≥ 定稿 2.281**、244/254 CAGR ≥ 15.51% → 「相位一致性不可改善」**被证伪**；只能靠 OOS 选 → 不改定稿 |
| ③ 定稿 vs beats_b 82 | 定稿 beats_a=True / beats_b=False → **不在 82 组**；OOS rank **469/1350**、IS rank 54/1350；「92 变体第 1」≠ 全局最优 |
| ④ ④ 代码砍半 | **正式放弃**（CONFLICT-R15-1），20,826 行 / 活代码 13,964 >> 6,242 |

### 2.2 TV 100 资产回测（5-offset 等权 top-50 hold20 cost 0.0014；IS 2020-2024 / OOS 2025-2026）
| 项 | 结果 |
|---|---|
| 资产总数 | 100 = 23 策略 + 50 指标 + 27 社区（n_factors 77 / n_strategies 23） |
| 最佳因子（OOS Calmar） | **ind_fisher 0.951**（CAGR 16.9%，IC 0.0007） |
| 最高 CAGR 因子 | **ind_linreg 26.41%**（Calmar 0.649） |
| 最佳策略 | **st_parabolic_sar 0.461**（CAGR 10.4%）；最高 CAGR st_bar_up_dn 15.3% |
| 基准 (a) 813 等权 | 6.09% / Calmar 0.2535；被超过：因子 15/77、策略 6/23 |
| 消融 (b) 随机分数 | 4.83% / Calmar 0.1876；被超过：因子 20/77、策略 14/23 |
| 一致性（OOS ≥ 0.5×IS） | 因子 24/77、策略 21/23 |
| 相关审计 | 433 个 `uf_*`；max \|ρ\| **0.748**（ind_fisher ↔ uf_zb_kdj_k_k）；冗余 0；与定稿 score \|corr\| ≤ 0.05 |
| 纳入决策 | 候选门槛 OOS Calmar>1.65 → **0 个 → 未纳入** |
| 探索性（非预注册） | top3 加 icw_small：ind_linreg w=1.0 OOS Calmar 0.743→**0.879**；ind_fisher 0.849；ind_hma 0.813 → 仅记录，不作 v2 |
| 扩大回测 | TV 未纳入 → R14 的 11 项不变；TV-aug rolling 14 段 10/14 正，最差 2022H1 −28.5% MDD |

### 2.3 八条原则 R15
| # | 原则 | 判定 | 关键数字 |
|---|---|---|---|
| ① | 收益×10 | **不成立** | B2 45.59% 封顶；网格最大 OOS 35.11%；TV 最高 Calmar 0.951 |
| ② | 速度×10 | **不成立** | audit e2e 1.11s（1.76×）；TV 管线 io 0.31 + compute 14.58 |
| ③ | 回撤不变差 | **成立** | TSP −11.35% 未变；R14 最差 −9.69% |
| ④ | 代码砍半 | **已放弃** | CONFLICT-R15-1（20,826 行） |
| ⑤ | 数据正确×10 | **部分成立** | 6.01~7.25×；TV 过防重绘/零值（397 测试） |
| ⑥ | 收益可证 | **成立** | 自证 10/10 + TV 二实现 + 100 资产逐项回测 |
| ⑦ | bug 全变测试 | **成立** | 34 → 36（R15-NB1 supertrend NaN 初始化、R15-NB2 stochastic_fast d=1） |
| ⑧ | 不变量 | **成立** | 36 → 39（I37 防重绘 / I38 涨跌停 / I39 零值） |

---

## 3. 复现顺序

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
PY=../backend/.venv/bin/python

$PY scripts/r15_pre.py           # → out/r15_pre.json + out/r15_grid_rows.json
$PY scripts/r15_tv_inventory.py  # → out/r15_tv_inventory.json   (恰好 100 条)
$PY scripts/r15_tv_backtest.py   # → out/r15_tv_backtest.json    (~1m15s)
$PY scripts/r15_tv_augment.py    # → out/r15_tv_augment.json
$PY scripts/r15_principles.py    # → out/r15_principles.json
bash bin/verify                  # → 158 PASS / 0 FAIL / 0 SKIP (exit 0)
$PY -m pytest tests -q           # → 710 passed / 3 skipped
ruff check --config ../backend/pyproject.toml scripts bridge tests   # → All checks passed
```

依赖的数据（只读）：`../data/factor_values/{2019..2026}.parquet`（538 列，含 433 个 `uf_*`）、
`out/_cache_dates.npy` / `_cache_symbols.npy`（1337）/ `_cache_ret.npy`、`out/_score_icw_small.npy`、
`out/_score_icw_w20_i19fix.npy`、`out/benchmark.json`、`out/_tv_ohlcv.npz`（由 `tv_indicators.load_ohlcv()` 生成）。

---

## 4. 披露与局限（必须一并读）

1. **TradingView 站点不可达**（web_extract 被拦）→ 23 内置策略为「官方文档描述重建」（`source_availability=official_docs_rebuild`，非原码），21 条 verified=True / 2 条补充项 verified=False。
2. **boosts 排名不可得** → 27 社区脚本用公开仓库 `pinecoders/tradingview-pinescript-indicators`（GPL-3.0，stars=62，210 个 .pine）作代理，类别均衡取样；逐条 `rank_basis` 已披露（ASSUMPTIONS CONFLICT-R15-2）。
3. **538 vs 433**：`data/factor_values` 共 538 列，其中 `uf_*` 实际 433 个；相关审计用全部 433 个 uf_* 真列。
4. **重复/近似资产**（已在 AUDIT_R15.md 披露）：`c_ulcer` 与 `ind_ulcer` 同公式（值完全相同）、`ind_wpr` 与 `ind_stoch` 线性等价、`c_ao/c_cmo/c_ppo/c_pgo` 等与指标层同源；`c_kendall` 由原跨品种改为同标的 close vs volume；`c_rvi` / `c_stc` 为近似实现。
5. **口径**：本节 harness 是**单因子打分口径**（5-offset 等权 top-50 hold20 cost 0.0014），与 R14 的 gate/invvol 口径（Calmar 2.281）不可直接比较；候选门槛 1.65 取 TSP 定稿 Calmar。
6. **④ 代码砍半正式放弃**（CONFLICT-R15-1）；R15 起 ④ 的判定为「已放弃（不再判定）」。
7. **探索性结果均标 exploratory**（用 OOS 排名筛的 top3 加入 icw_small），不构成 v2 定稿候选。
8. **本报告不含未落盘数字**；所有引用均可在 `out/r15_*.json` 与 `out/snapshots/r15_verify.txt` 中核对。
