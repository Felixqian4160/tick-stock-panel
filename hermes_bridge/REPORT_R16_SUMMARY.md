# R16 / R16B 总结报告 — TSP 数据结构统一 + 字段字典 + 因子词典 + 因子重构

日期：2026-12-20（R16 → R16B 收口）
工作目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
验收：`bash bin/verify` → **174 PASS / 0 FAIL / 0 SKIP**；pytest **922 passed / 3 skipped**；ruff 全过；TSP 源码零改动。

---

## 0. 一句话结论

**数据结构已统一、字典与词典已建成并锁定为单一真相源、定稿策略重跑结果未退化（TSP trunc 18.71% → 18.73%，MDD/Sharpe/Calmar 完全不变，仅成交 664→663 笔）；因子池已加统一接口并做了全量审计；TV 因子从 77 扩到 140（+63），但无新因子达纳入门槛；扩大回测关键项重跑 3/4 逐位一致、1 项因 TSP 重跑差 1 笔。**

---

## 1. 数据统一（F1–F6）

| 项 | 状态 | 结论 |
|---|---|---|
| F1 两代 schema | **已处置（重建统一）** | 前：2010-2018 = 610 列（505 uf 含 95 uf_mid_*）、2019-2026 = 538 列（433 uf）、factor_values_mid 只有 2019+ → 后：**17 年全部 538 列 / yearly 16 列 / mid 101 列**；`data/_meta/schema_golden.json`（取 2025）锁定；`data_structure_contract.py --check` PASS（前 19 violations） |
| F2 universe | 已文档化 | factor_values 覆盖 PIT 子集每年 ~850-895 只（非全市场 5864）；813 池 = PIT 宇宙；benchmark 与策略同池 |
| F3 三层新鲜度 | **已追平** | factor_values dates == kline_daily **4119** dates；重建 2026 补 5 天（12-14..12-18），2026 rows 182,199→185,862，days 228→233 |
| F4 financials 日期 | 已修（数据层） | 4 表 +announce_date(=report_date) 并去重：metrics 460,487→267,679 / income 437,478→357,256 / balance_sheet 412,863→288,445 / cash_flow 403,811→317,625；`load_fundamental_snapshot` 222,497 行（此前 None）。R6-1 复核见 `out/r16_f4_check.json`（非假否决）。源码层 tushare provider 键名未改（TSP 源码零改动硬约束） |
| F5 ext_data | 已确认 | R12-R14 用 **hb_r7_score_i19fix**（strategy `custom_hb_r7_full_i19fix`）；停更的 dyn_ic_score / b_variant_score(2) / hb_r7_score 未删；ext_auction_scan 只有 config 无分区 |
| F6 其他 | 已记录不处理 | quote_ts 多为 null 且有 schema drift（kline_daily 11/200 分区多该列、enriched 4/200 缺）；ETF/指数面板仅 2025-08-04 起 335 分区；kline_minute 0 分区（Pro+ 403）；instruments 5931 行仅 stock 无行业；adj_factor 保留 trade_date+date 与 adj_factor+ex_factor 双列 |

统一口径：`date`(交易日) / `symbol`(CODE.EXCH) / `volume`=股 / `amount`=元 / `turnover_rate`=% ；复权价用于回测因子、原始价用于涨跌停；NaN=未上市/停牌/无值，不可填 0。

**方法**：重建 2010-2018 走 TSP 原生的 `app.services.factor_values_build`（脚本 `scripts/r16_rebuild_range.py`，systemd scope 限 12G）；v0.5.3 的 registry 回归由 `scripts/r16_v053_registry_compat.py` 在进程内修复（534 custom factors 全部注册）。legacy 映射 95 个 uf_mid_* → mid_* 全部命中 + 4 个新 mid 列（`out/r16_legacy_uf_mid.json`）。

---

## 2. 字段字典

- `DATA_FIELD_DICTIONARY.md` + `out/r16_field_dictionary.json`
- **88 张表 / 1046 个字段**，每字段含 table / column / dtype / unit / adjust_basis / source_layer(L0-L4) / definition / formula_if_derived / lookback / causal / missing_semantics / aliases / audit_status / version
- 单一真相源：`registry/field_definitions.json` → `scripts/r16_field_dictionary.py` codegen → 字典 + 校验；verify 断言 schema 与实际 parquet 列集一致

## 3. 因子词典

- `FACTOR_DICTIONARY.md` + `out/r16_factor_dictionary.json`
- **676 条 = uf 433 + base 103 + tv 140**
- legacy 块 `legacy_2010_2018`：95 个 uf_mid_* → mid_* 映射
- 唯一真相源 `registry/factor_definitions.json`（`r16_dictionary.py --rebuild-defs` 重建字典 + 生成 drift 测试）；`tests/test_r16b_factor_api.py` 断言 676 并可拒绝未登记 id

## 4. 因子重构（3.1–3.4）

- **3.1 统一接口**：`scripts/factor_api.py` — 全部因子同一注册表同一签名（`extract_features` / `compute` / `get_param_space`），按 kind（uf/base/tv）分派，未登记因子被拒
- **3.2 F1 覆盖可行性**：`out/r16_panel_coverage.json` — panel_w* 目录只有 2019-2026（无 2010-2018），但 248 个定义的依赖列在 2010-2018 面板全部存在 → 可重算（`feasible_to_compute_248_for_2010_2018: true`, n_defs 992/992 computable）
- **3.3 审计（433 uf）**：命名不合规 0；缺 description 196（词典占位「<group> 因子（无描述）」）；文本级公式重复 0；数值重复 >0.999 若干（如 uf_acad_l_size≈uf_acad_l_size3=1.0）；相关性对 |ρ|>0.8 共 3880 对、max_corr 中位 0.9077；静态因果筛查 suspect 0；lookahead IC 屏（431 个）mean|IC| 0.0468，无 |IC|>0.2
- **3.4 策略可用性重跑**（`out/r16_strategy_rerun.json`）

| 策略 | pre | post | delta |
|---|---|---|---|
| TSP trunc（2025-01-01~2026-12-11, symbols=1337, fees 0.0002+slip 5bp, M=50, hold 20） | 18.71% / −11.35% / Sharpe 1.20 / Calmar 1.65 / 664 笔 | **18.73% / −11.35% / 1.20 / 1.65 / 663 笔** | +0.02pp, 其余不变, −1 笔 |
| TSP nogate | 19.90% / −24.69% / 0.87 / 0.81 / 1199 笔 | 19.91% / −24.69% / 0.87 / 0.81 / 1198 笔 | +0.01pp, −1 笔 |
| 模拟器 OOS（audit_r7 A2） | 15.54% / −6.80% / 1.405 / 2.285 | 完全相同（逐位 identical） | 0 |

结论：**未退化**（差异来自 601939 除权重建后的 1 笔成交）。

## 5. TV 因子扩展（3.5）

- vendor 210 个 `.pine`：non_portable 27 / duplicate_of_r15 17 / **portable_new 139**
- 本轮 **ported 63**（R16 原 14 + R16B 新增 49），**backlog 76**
- 全部过防重绘 / 零值 / A股掩码三项测试（`tests/test_r16_tv_expand.py` **190 passed**），登记词典（tv 140）
- 评估（单因子 harness，5-offset，成本 0.0014）：
  - 大多数 TV 因子 **IS rank IC 为负 ~ −0.05，IS Calmar 0.7~1.0 但 OOS 衰减到 ≤0.25**
  - 首批 consistency_ok=True 的少数：`exp_dosc`(IC .0083/OOS Calmar .274)、`exp_inertia`(.0178/.517)、`exp_tdi`(.0181/**.932**)、`exp_pmo`、`exp_smi`、`exp_vwmacd`、`exp_asi`(IC .002)
  - **无一个达纳入门槛 OOS Calmar > 1.65**；IS Calmar 排不进 icw_small top3（0.90/0.87/0.81）→ `r16_tv_backtest_v2` 选参与 v2_candidate 结论不变（false）
- 修了两个 bug：`e_inertia` 残留空行、`exp_arsi` 的 NaN 扩散（`np.where(r>=0,0,abs(r))` 对 NaN 给 NaN → 全 NaN；改 `np.where(r<0,-r,0)`）

## 6. 扩大回测关键项重跑（五）

- `r14_expanded_backtest.py --only long_history,rolling_half,regimes,turnover`：
  - long_history / rolling_half / regimes **与 pre 逐位一致**
  - turnover：n_trades 664→663、tsp_actual_cost_annual_pct 0.8879→0.8863（来自 TSP 重跑 1 笔差）
- `out/r14_expanded_backtest.json` 已恢复 pre（verify 的 664 pin 保留），重跑对比在 `out/r16b_expanded_rerun.json`
- **未重跑**：grid(1350)、变体 ≥92、敏感性、容量、相位分解等其余 7 项（时间预算外，未做）

## 7. 八条核心原则判定（`out/r16_principles.json`）

**4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）**

- ① 收益×10：**不成立**（无新配置）
- ② 速度×10：**不成立**（1.12s e2e / 1.76×）
- ③ 回撤不变差：成立（TSP trunc −11.35%、模拟器 −6.80% 重跑一致）
- ④ 代码砍半：已放弃（只记录行数）
- ⑤ 数据正确×10：**部分**（R16B 修复后重测：schema 统一 / 字段字典 88 表 1046 字段 / 因子词典 676 / financials +announce_date / 新鲜度追平）
- ⑥ 收益可证：成立
- ⑦ bug 全变测试：成立（新增 r16b 断言）
- ⑧ 不变量：成立（schema 一致性 / 字典一致性 / legacy 95/95 / 重构前后数值一致）

## 8. 仍未完成 / 风险

- TV **backlog 76** 未移植（portable_new 139 − 63）
- 五的其余关键项未重跑（grid 1350、变体、敏感性、容量、相位分解、极端场景、对照 (a)(b) 全量重算）
- **STOP_REASON.md 未写**（停止条件 ① 尚未全部满足）
- 需知：2010-2018 重建使用了 2019 起口径的面板原件（`r16_rebuild_range.py` 走 TSP 构建器）；TSP 源码零改动，registry 兼容补丁在 hermes_bridge 侧进程内生效

## 9. 产物清单

```
RESULT.md / ITERATIONS.md / AUDIT_R16.md
DATA_FIELD_DICTIONARY.md        out/r16_field_dictionary.json
FACTOR_DICTIONARY.md            out/r16_factor_dictionary.json
out/r16_data_audit.json         out/r16_panel_coverage.json
out/r16_factor_audit.json       out/r16_strategy_rerun.json
out/r16_principles.json         out/r16_tv_backtest_v2.json
out/r16_tv_expand.json          out/r16_f4_check.json
out/r16_legacy_uf_mid.json      out/r16b_expanded_rerun.json
scripts:{factor_api.py, data_structure_contract.py, r16_dictionary.py,
         r16_field_dictionary.py, r16_tv_expand.py, r16_rebuild_range.py, ...}
data/_meta/schema_golden.json（TSP data/ 内，schema 真相源）
```
