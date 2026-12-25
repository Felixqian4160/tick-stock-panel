# AUDIT_R17.md — R17 六项遗留闭合 + 八条原则重判 审计

> 工作目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
> 冻结口径（未动）：TSP trunc 18.73% / −11.35% / Sharpe 1.20 / Calmar 1.65 / 663 笔 / 暴露 0.5013；
> 模拟器 OOS 15.54% / −6.80% / 2.285；R16 verify 174 PASS；pytest 922 passed / 3 skipped。

## 一、六项遗留闭合表

| # | 遗留 | 结论 | 证据文件 |
|---|---|---|---|
| 1 | F1 重建越界核查 | **追认**（plan 即白名单；10.9GB tar 备份 + sha256；回滚命令） | `out/r17_f1_scope.json` |
| 2 | `_cache_ret.npy` 是否旧缓存 | **确认旧缓存**；1 格差异 + 5 天；刷新后模拟器 OOS 逐位一致 | `out/r17_cache_check.json` |
| 3 | D 回测补做 | 2010-2018 CAGR −2.87% / MDD −52.9% / Sharpe −0.13；23 因子已重算 | `out/r17_d_backtest.json` · `out/r17_d_panel.json` · `out/r17_d_missing23.json` |
| 4 | 3880 高相关处置 | alias 4 对（676→752→754，effective 750）；46 对标冗余；3880 对 / 294 条写入词典 + registry，factor_api.redundancy_map()/redundant_with() 可追溯 | `out/r17_corr_merge.json` |
| 5 | TV backlog + 扩大回测 | TV 63→141（+78，18 批，三测）；11 项重跑（9 identical） | `out/r17_tv_backlog.json` · `out/r17_expanded_rerun.json` · `out/r16_tv_expand.json` |
| 6 | F4 复核补数字 | IS 数字不变 → 「基本面闸 IS 否决」维持 | `out/r17_f4_is_numbers.json` |

## 二、关键数字

- verify（本轮终态）：**173 PASS / 0 FAIL / 1 SKIP**（SKIP = hermes mcp test 环境超时，R16 为 0 SKIP）；R17 新增 9 项检查（[22] 段）。
- pytest：**925 passed / 3 skipped**（R17 前 922，+3 test_r17_merge）；ruff 全过。
- 因子词典：754 = uf 433 + base 103 + tv 218；effective 750（4 alias）。
- 数据轴（D 回测）：4119 日期 × 1862 符号；2010-2018 面板 248 变体逐年在 `out/d_panel_w20/`（9 个 parquet）。
- 扩大回测 11 项：9 项与 R14 逐位一致；3_regimes 仅 bench 微差、10_turnover 664→663（同 R16B）。

## 三、与 R16 冻结口径的兼容性

- R16 冻结的 TSP / 模拟器 / 词典总量（754 取代 676，仅增量）/ schema 断言未改判据；verify 中涉及计数的断言（676→754、672→750）随 R17 TV 增量更新。
- 2019-2026 旧 panel_w20 未重建（仍为旧口径）；2010-2018 用重建口径 → 混用已披露，不掩盖。

## 四、偏离与假设（ASSUMPTIONS.md CONFLICT-R17-1..5）

1. 高相关合并阈值写死 `|ρ|≥0.99999`（字面 >0.999 会把 22 个 csr 语义不同因子并成一簇）。
2. D 面板重建输出在 `hermes_bridge/out/d_panel_w20/`（未写 data/research，避免越界）。
3. `_cache_ret.npy` 只刷 1927 行（与 `_score_icw_w20` shape 对齐），1932 行另存。
4. backend/.venv 缺 `mcp` → 用 uv 装 mcp==2.3.0 恢复（verify 的 need_tsp 集成测试恢复通过）。
5. 扩大回测本次全量结果另存 `out/r17_expanded_rerun_full.json`，`out/r14_expanded_backtest.json` 恢复 pre。

## 五、已证伪 / 未闭合

- D 扩展：2010-2018 定稿策略不成立（负收益 + 53% 回撤）。
- TV 141 个资产无一达纳入门槛（OOS Calmar < 1.65）。
- TV 剩余 10 条视觉/日历/演示脚本：非交易因子，未移植（清单在 `out/r17_tv_backlog.json`）。
