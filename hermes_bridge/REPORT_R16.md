# REPORT_R16 — 因子词典 · 老因子/数据审计统一化 · TV 复合打分 IS 验证（产物总览）

> 日期：2026-12-21｜目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
> TSP 源码零改动（`git status` 无 backend 改动）｜所有数字取自真实落盘 JSON，未手算。

## 0. 一句话结论

**R16 闭合。** `bash bin/verify` → **164 PASS / 0 FAIL / 1 SKIP（exit 0）**；`pytest` → **765 passed / 3 skipped**；`ruff` → All checks passed。
**因子词典建成**（627 条 = 433 uf + 103 base + 91 tv，单一真相源 + codegen + drift 测试）；**老因子 433 审计完**（命名 0 坏 / 数值重复 455 对 / 冗余 3880 对 / 前视 0）；**6 个数据源字段级审计 + schema 真相源**；**TV 复合打分 IS 选参→OOS 验证 = 无增量**（v2=False，exploratory 被证为 OOS 窥探噪声）。
**八条原则 R16：4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）。**
> 唯一 SKIP = `hermes mcp test`（`timeout 90` 的 CLI 自检，R14/R16 超时→SKIP、R15 4.7s→PASS，无代码改动，环境耗时波动）。

---

## 1. 交付物（文件 → 说明）

| 文件 | 大小 | 说明 |
|---|---:|---|
| `out/r16_factor_dictionary.json` | 636,323 B | **627 条词典**；每条 16 字段（id/name/aliases/family/definition/formula/implementation/params/data_source/units/lookback/causal/tv_origin/redundancy/audit_status/version）+ counts + 命名规范 + 重复 alias 表 |
| `FACTOR_DICTIONARY.md` | 72,477 B | 词典可读版（codegen 生成；uf 433 / tv 91 / base 103 三张全表） |
| `registry/factor_definitions.json` | 429,751 B | **因子词典唯一真相源**（改它 → 重跑 `scripts/r16_dictionary.py` 重新生成 JSON/MD/测试） |
| `registry/data_schema.json` | 36,160 B | **数据 schema 唯一真相源**（6 源列名+dtype） |
| `out/r16_factor_audit.json` | 342,846 B | 433 uf_* 审计：命名/文档/公式/数值重复/冗余对/引列/前视/IC 筛查 |
| `out/r16_data_audit.json` | 204,306 B | 6 源字段级审计（dtype/单位/复权口径/null率/±5σ离群/覆盖区间）+ 6 不一致 + 3 缺口 |
| `out/r16_tv_backtest_v2.json` | 5,600 B | 前置①：TV 因子 IS 选参→OOS 验证（trials、best_by_is、v2_candidate） |
| `out/r16_is_discipline.json` | 3,010 B | 前置②：IS 选参正面作用论证（A/B/C 三机制 + 选择对照） |
| `out/r16_tv_expand.json` | 10,785 B | TV 剩余 183 分类 + 新增 14 移植评估 |
| `out/r16_principles.json` | 3,796 B | 八条核心原则 R16 判定 |
| `out/r16_verify_block.txt` | 3,220 B | `bin/verify` 段 **[20]** 源文件（已 splice） |
| `out/snapshots/r16_verify.txt` | 13,214 B | verify 全量输出快照（164 PASS） |
| `AUDIT_R16.md` | 12,905 B | 完整审计（前置四项 + 词典 + 因子审计 + 数据审计 + TV 扩展 + 八条原则） |
| `RESULT.md`（R16 块） | — | 最新结论块置顶 |
| `ITERATIONS.md` / `STOP_REASON.md`（R16 节） | — | 迭代记录 / 停止依据（停止条件 ① 命中） |
| `ASSUMPTIONS.md` | — | 追加 **CONFLICT-R16-1**（TV backlog 125 未移植 → 未验证，非已否证） |
| `scripts/r16_dictionary.py` | 338 行 | 定义构建 + codegen（JSON/MD/drift 测试） |
| `scripts/r16_factor_audit.py` | 174 行 | 433 uf 审计（rank 相关冗余） |
| `scripts/r16_data_audit.py` | 195 行 | 6 源字段审计 + schema 输出 |
| `scripts/r16_tv_v2_is.py` | 109 行 | 前置① |
| `scripts/r16_is_discipline.py` | 123 行 | 前置② |
| `scripts/r16_tv_expand.py` · `scripts/tv_expand.py` | 141 + 141 行 | TV 扩展开销脚本 + 14 个新移植因子 |
| `scripts/r16_principles.py` | 136 行 | 八条原则 |
| `tests/test_r16_dictionary.py` | 7 tests | **drift**：词典↔实现↔数据三处一致 |
| `tests/test_r16_tv_expand.py` | 43 tests | 14 个新因子的防重绘 / 零值 / A股掩码 |
| `tests/test_r16_invariants.py` | 5 tests | I40/I41/I42 + R16-NB1/NB3 回归 |

---

## 2. 前置四项（R15 遗留）

### 前置① TV 因子→icw_small 的 IS 选参 → OOS 验证

| 项 | 值 |
|---|---|
| IS 选参规则 | 只按 `r15_tv_backtest.json` 的 **IS Calmar** 排名（不得按 OOS 排名筛）；w 也只用 IS 选 |
| IS top3 | **c_alma (0.900) / ind_sma (0.874) / c_mad (0.807)** |
| baseline icw_small | IS 0.722 → OOS **0.743**（20.79% / −27.99%） |
| trials OOS Calmar | c_alma .776/.797/.659；ind_sma .809/.823/.642；c_mad .808/.700/.515（w=.2/.5/1） |
| best_by_is | **ind_sma w=1.0 → OOS 17.4% / −27.1% / 0.642**（ΔCalmar −0.10，ΔMDD −0.009） |
| v2 候选 | **False**（改善需 ≥0.1 且 MDD 不恶化 → 两项都不满足） |
| 与 exploratory top3 | **重叠 = 空**（exploratory = ind_fisher/ind_linreg/ind_hma = OOS 排名的产物）→ 判定为 **OOS 窥探噪声**，不采纳 |

### 前置② IS 选参仍必须的论证（1350 组网格）

- corr(IS Calmar, OOS Calmar) = **−0.345**（复用 R14）
- **A 排除 IS 极差 → 否定**：IS 最差 10% 的 OOS 均值 2.821；排除后 **2.057 < 整体 2.133**（更差）
- **B IS 回撤约束 → 成立**：corr(IS MDD, OOS MDD) = **+0.585**
  - |IS MDD|≤15% (n=906)：OOS MDD 均值 **−7.51%** / 最差 **−10.71%**
  - |IS MDD|>15% (n=444)：OOS MDD 均值 **−8.83%** / 最差 **−11.81%**（OOS Calmar 2.457 vs 1.974，收益端反向）
- **C 排除尖峰 → 弱正向**：邻域（同维单步）尖峰 n=5 → OOS 1.77 < 非尖峰 2.135；corr(excess, OOS) = −0.129
- **D 排序对照**：IS top-1 1.92 / top-10 1.90 / bottom-10 3.32 / 随机 2.13

**结论**：IS 选参的正面作用 = **风险闸（IS 回撤→OOS 回撤）+ 剔除尖峰**；收益排序能力为 **负**。流程上仍必须（OOS 选参不可验证）。

### 前置③ 0 SKIP 的变化

同一段命令 `timeout 90 ./bin/hermes-tsp --config config/hermes.yaml mcp test hermes-bridge | grep 'Tools discovered: 3'`：
R14 超时 → SKIP；R15 完成 → PASS；**R16 verify 又超时 → SKIP**（实测本机该命令 4.7s 可成功）。
**无代码改动** → 属环境耗时波动，不是判据变化。

### 前置④ 39 vs 50 + 2 条 verified=False

- 39 = `tests/test_r15_tv.py` 的 `IND` dict（R15-v1）；50 指标与它 **交集 33**，**新增 17**（adx/ao/dpo/efi/eom/fisher/hma/kst/mass/pgo/ppo/qstick/rvi/stc/stochrsi/uo/vortex），**移出 6** 个 helper（cog/correlation/dev/highest/lowest/percentrank）。
- R15-100 的 `test_no_repaint_asset` / `test_asset_zero_input` 已按 **77 资产（50 指标 + 27 社区）** 参数化 → **50 全覆盖**，「11 个不做」是 50−39 的算术误读。
- 23 策略 2 条 `verified=False`：**st_stochastic_fast** / **st_volty_expan_open**（官方页未逐条核对、tradingview.com 被拦 → 文档重建）；**偏差未量化**（无原版可比），已披露，两者也均未过候选门槛。

---

## 3. 一、因子词典

- **627 条 = 433 uf + 103 base + 91 tv**（77 R15 + 14 R16 扩展）
- 字段写死 16 个：`id / name / aliases / family / definition / formula / implementation / params / data_source / units / lookback / causal / tv_origin / redundancy / audit_status / version`
- 命名：`uf_*` 原名不动（不破坏下游）｜TV → `tv_*`｜基础 → `std_*`｜别名表处理同因子多叫法
- 重复/线性等价 → **alias（7 组）**：tv_ulcer↔tv_c_ulcer（同公式，值完全相同）；tv_stoch↔tv_wpr（wpr=stoch−100）；tv_ao/tv_cmo/tv_ppo/tv_pgo/tv_alma ↔ 各 `c_*` 社区同源
- **单一真相源 → codegen**：`registry/factor_definitions.json` → `scripts/r16_dictionary.py` → JSON + MD + `tests/test_r16_dictionary.py`（7 项 drift：counts / tv_assets 全覆盖 / uf 列全登记 / base 全登记 / 16 字段齐 / id 唯一 / 未知因子被拒）
- family 分布：技术 / 量价 / 波动 / 动量 / 市值 / 市场状态 / GTJA191 / Alpha101 / 扩展因子 / 自定义 / TA-Lib / 旧库 / AF因子 / 测试

## 4. 二、老因子审计（433 uf_*）

| 检查 | 结果 |
|---|---|
| 命名合规 `uf_[a-z0-9_]+` | **0 bad** |
| 缺 description | **196 / 433**（词典占位「<group> 因子（无描述）」） |
| 公式文本重复 | 0 |
| **数值重复 \|ρ\|>0.999** | **455 对**（例：uf_acad_p_m11 ≡ uf_gith_mom12m_jt = 1.0；uf_csr_open≈uf_csr_low/close/high/vwap 群 0.9998~0.9999） |
| **冗余 \|ρ\|>0.8** | **3880 对**（写入每条词典的 `redundancy` 字段） |
| 公式引列缺失 | **25**（10 个因子引 `uf_mid_*`，属 factor_values_mid 跨表依赖） |
| 未知算子 | 0 |
| 前视静态扫描（负 shift / lead / future） | **0 疑** |
| 前视反例筛查（截面前瞻 IC，\|IC\|>0.2） | **0**（431 因子有 IC，均值 0.047） |

**统一化**：重复→alias/redundancy 标注；非因果 0 个无需废弃；命名 0 个不合规。
**自动更新**：改 `factor_definitions.json` → 重跑 codegen；verify [20] 断言词典计数/字段/覆盖；未登记因子被 `test_unknown_factor_rejected` 拒绝。

## 5. 三、老数据审计

| 源 | 列 / 规模 | 覆盖 |
|---|---|---|
| factor_values | **538** 列（433 uf + 105 base） | 2010–2026（2025 行 194,097） |
| factor_values_mid | **101** 列（mid_*） | 2019–2026 |
| kline_daily | 8 列 / **4119 分区** | 2010-01-04 → 2026-12-18 |
| kline_index_daily | 8 列 / 335 分区 | 2025 起 |
| kline_etf_daily | 8 列 / 335 分区 | 2025 起 |
| instruments | 13 列 / 5931 行 | 快照 |

- 每字段：`dtype / unit / adj_basis / null_rate / mean / std / min / max / outlier_5sigma_frac`（全表在 `out/r16_data_audit.json`）
- **不一致 6 项**（逐条给方案）：INC-1 close(复权) vs raw_close(原始) 双价格｜INC-2 「538 列」vs 433 uf｜INC-3 limit_up/limit_down 全空（设计）｜INC-4 无行业列｜INC-5 分钟 0 分区（Pro+ 权限）｜INC-6 引 `uf_mid_*` 跨表
- **缺口 3 项**：行业列、分钟数据、指数/ETF 复权口径
- **统一化**：命名（date/symbol/volume=股/amount=元/turnover_rate=%）、单位（涨跌幅=%、价格=元、成交量=股）、复权（回测用 close 复权价；涨跌停/盘口用 raw_close+prev_close）、缺失（NaN=停牌/未上市/无值，不填 0）
- **自动更新**：`registry/data_schema.json` 为 schema 真相源；verify 断言 schema 列集 == parquet 真实列集

## 6. 四、TV 资产扩展

- vendor 210 .pine（本轮补齐下载 183 个）− R15 used 27 = **剩余 183**
- 分类：**non-portable 27**（Pine 独有：movings 5 / research 9 / statistics 9 / utils 2 / volume 1 / trailing_stops 1）｜**duplicate_of_r15 17**｜**portable_new 139**
- **本轮移植 14**（`scripts/tv_expand.py`）→ 全部过防重绘/零值/A股三测并写入词典 → **backlog 125**（ASSUMPTIONS CONFLICT-R16-1 记「未验证」）
- 新 14：exp_adema, exp_lsma, exp_vhf, exp_gapo, exp_mgm, exp_rms, exp_rwi, exp_dwma, exp_lma, exp_median, exp_tma, exp_disparity, exp_ac, exp_trd
- 评估（813 池单因子 harness）：**最好 exp_vhf OOS Calmar 1.02**（CAGR 21.4%），exp_ac 0.67

## 7. 五、扩大回测

无新纳入（v2=False；14 个新 TV 因子无人过 1.65 门槛）→ **R14/R15 的 11 项数字不变**（1350 网格 / 92 变体 / 14 半年度 / 敏感性 / 容量 / 相位 / 极端场景）。

## 8. 六、八条核心原则 R16

| # | 原则 | 判定 | 关键数字 |
|---|---|---|---|
| ① | 收益×10 | **不成立** | B2 45.59%；R14 网格最大 35.11%；TV 最高 Calmar 0.951；IS-选 TV 补丁 OOS 0.642 |
| ② | 速度×10 | **不成立** | audit e2e 1.12s（1.74×）；TV io 0.30 + compute 13.53s（77 因子）；新目标 ≤5s 未达 |
| ③ | 回撤不变差 | **成立** | TSP −11.35% 未变（无新配置） |
| ④ | 代码砍半 | **已放弃** | CONFLICT-R15-1；22,406 行（继续增长，仅记录） |
| ⑤ | 数据正确×10 | **部分成立** | 6.01~7.25× 维持 + 词典 627 条 + 数据审计 6 源 |
| ⑥ | 收益可证 | **成立** | 自证 10/10 + v2 IS→OOS 验证 + 词典/数据审计独立复核 |
| ⑦ | bug 全变测试 | **成立** | 36 → **39**（NB1 词典二次读 dict / NB2 pandas to_numpy 只读 / NB3 重复调用 2-3×） |
| ⑧ | 不变量 | **成立** | 39 → **42**（I40 词典↔实现 / I41 schema↔parquet / I42 alias 等价） |

**TV 管线速度拆解**：io 0.30s + compute 13.53s；top 成本 c_kendall 3.1s / ind_stc 0.84s / c_iqr_bands 0.77s / ind_cci 0.46s；已做 bb/kc/donchian/dmi/aroon 去重（14.58→13.53s），c_kendall 向量化尝试 57.7s 更慢 → 回滚；新目标 ≤5s。

## 9. 门禁与测试

| 门禁 | 结果 |
|---|---|
| `bash bin/verify` | exit 0 → **164 PASS / 0 FAIL / 1 SKIP**（SKIP=hermes mcp CLI 超时） |
| `bin/verify` [20] | 7 项新增断言（产物齐 / 词典 627 / 因子审计 / 数据审计+schema / v2=False / 原则 4-1-2-1 / R16 测试全绿） |
| `pytest tests -q` | **765 passed / 3 skipped**（含 test_r16_* 55 条） |
| `ruff check scripts bridge tests` | All checks passed |
| TSP 源码 | 零改动 |

## 10. 复现

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
../backend/.venv/bin/python scripts/r16_dictionary.py --rebuild-defs   # 词典 codegen
../backend/.venv/bin/python scripts/r16_factor_audit.py                # 433 uf 审计
../backend/.venv/bin/python scripts/r16_data_audit.py                  # 6 源数据审计 + schema
../backend/.venv/bin/python scripts/r16_tv_v2_is.py                    # 前置① IS→OOS
../backend/.venv/bin/python scripts/r16_is_discipline.py               # 前置② IS 论证
../backend/.venv/bin/python scripts/r16_tv_expand.py                   # TV 扩展分类+评估
../backend/.venv/bin/python scripts/r16_principles.py                  # 八条原则
bash bin/verify                                                        # 门禁
```

## 11. 风险与限制

- 1 SKIP：`hermes mcp test` CLI 自检超时（环境波动，非回归；stdio 直连在上文已覆盖）
- 数据上限：纯多头无杠杆下 MDD −11.35% 已贴近该数据/约束的 Calmar 天花板（Calmar≈2.3，R6 已穷尽）
- `uf_mid_*` 25 处引用是跨表依赖（10 个因子）；行业列、分钟数据仍为缺口
- TV 扩展：backlog 125 未移植 → 相关结论**只能覆盖已测 91 个 TV 因子**，不可外推
- exploratory（OOS 排名的 ind_fisher/ind_linreg/ind_hma 组合）被本轮 IS 选参验证判为 OOS 窥探噪声，不得再引用
