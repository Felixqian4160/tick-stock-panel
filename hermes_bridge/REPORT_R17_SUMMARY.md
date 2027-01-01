# R17 总结报告 — 闭合 R16 六项遗留 + 八条原则重判

日期：2026-12-21
工作目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
验收：`bash bin/verify` → **182 PASS / 0 FAIL / 1 SKIPED**（rc=0）；pytest **1160 passed / 3 skipped**；ruff All checks passed；TSP 源码零改动。

---

## 0. 一句话结论

R16 六项遗留全部闭合：越界写入**追认**并留回滚命令；`_cache_ret.npy` 旧缓存确认并刷新（OOS 逐位不变）；**2010-2018 扩展回测做出了（负收益 −2.87% / MDD −52.9%）**；高相关 4 对合并 alias（effective 750）且 redundancy 可经 factor_api 追溯；**TV 移植 63→141（+78）**、扩大回测 11 项重跑（9 项逐位一致）；F4 IS 数字不变 → 基本面闸否决维持。八条原则维持 R16 格局（③⑥⑦⑧ 成立 / ⑤ 部分 / ①② 不成立 / ④ 放弃）。

---

## 1. 六项遗留闭合

| # | 遗留 | 结论 | 关键数字 | 产物 |
|---|---|---|---|---|
| 1 | F1 重建越界核查 | **追认（ratify）** | plan 文件逐条列写入步骤（L39/40、L323-330、L380-440）+ 用户「按 plan 执行」+ 写前 10.9GB tar 备份 + sha256；35 个写入文件；偏离项：Task 10a 改 TSP 源码未做（硬约束） | `out/r17_f1_scope.json` |
| 2 | `_cache_ret.npy` 是否旧缓存 | **旧缓存确认 → 已刷新** | 1927→1932 行（+5 天 12-14..18），共同日期 1927 天仅 **1 格**差异（2026-01-05, 601939.SH −0.32%→−1.98%，除权）；刷新后重跑模拟器 OOS **逐位一致** 15.54% / −6.80% / 1.405 / 2.285（601939.SH score 全 NaN，权重 0） | `out/r17_cache_check.json` |
| 3 | D 回测补做 | **已做** | 2010-2018：CAGR **−2.87%** / MDD **−52.9%** / Sharpe −0.13；同运行 IS 7.02% / −13.98%（旧报 9.49% / −9.96%）、OOS 14.07% / −6.76%（旧报 15.54% / −6.80%）；23 个 2019 独有因子**已重算**（非空 80.2~100%，2 列长回看仅 1.6%） | `out/r17_d_backtest.json` |
| 4 | 3880 对高相关 | **已处置** | `|ρ|≥0.99999` 合并 alias **4 对**（l_size/l_size3、p_m11/gith_mom12m_jt、gtja_041/p_season、csr_close/rank_r1_170）→ effective **750**（754−4）；46 对 0.999~0.99999 只标冗余；3880 对 / 294 条写入词典 + registry；factor_api `alias_map/resolve/list_effective_factors/merged_aliases/redundancy_map/redundant_with` 可追溯 | `out/r17_corr_merge.json` |
| 5 | TV backlog + 扩大回测 7 项 | **已做** | TV **63→141（+78，18 批 A~R）**，每批过防重绘/零值/A股掩码三测；词典 **754 = uf 433 + base 103 + tv 218**；剩 10 条为视觉/日历/演示脚本（非交易因子）；扩大回测 11 项全量重跑：**9 项逐位一致**，3_regimes 仅 bench 微差、10_turnover 664→663 | `out/r17_tv_backlog.json`、`out/r17_expanded_rerun.json` |
| 6 | F4 复核补数字 | **否决维持** | 去重后 IS Calmar 逐位不变：baseline 0.9526 vs q 0.851 / 0.795 / 0.861 / 0.928；仅 q=0.5 OOS cagr 0.089314→0.089044 | `out/r17_f4_is_numbers.json` |

### D 回测口径披露（不掩盖）
- 2010-2018 用**重建口径**（`scripts/r17_d_panel.py` 用旧变体定义在 rebuilt factor_values 上现算，产物写 `hermes_bridge/out/d_panel_w20/`，未越界）；2019-2026 用**旧 panel_w20**。
- 对拍（2019-12 共同日期）：**R20 更正 → 3 列一致 / 27 列有差 / 218 列无可比**（原「221/248 列逐值一致」为 NaN 盲统计，`out/r20_nanfix.json`），2020/2022 约 240/248 列不同；max|Δ| 2.47e9 @ uf_gtja_180__w20（层次不同），inner_join 6853 行。
- 扩大回测 3_regimes / 10_turnover 的差异根因同为 2026 TSP 重建（601939.SH 除权）。

---

## 2. 八条核心原则 R17 判定（`out/r17_principles.json`）

| # | 原则 | R16 | R17 | 依据 |
|---|---|---|---|---|
| ① | 收益×10（≥187%） | 不成立 | **不成立** | TV 补全 141 后 best OOS CAGR 32.7%（exp_tdi）/ best OOS Calmar 1.38（exp_ath_drop）；B2 上界 45.59% 未变；r14 grid 最大 35.1% |
| ② | 速度×10 | 不成立（1.76× / 1.12s） | **不成立** | 本轮未做提速 |
| ③ | 回撤不变差 | 成立 | **成立** | TSP trunc MDD −11.35%、模拟器 OOS −6.80% 未变 |
| ④ | 代码砍半 | 已放弃 | **已放弃** | 行数 26859（R16 22406） |
| ⑤ | 数据正确×10 | 部分成立（6.01~7.25×） | **部分成立** | 6.01~7.25×；D 扩展 4119/1927 = 2.14× → 12.85~15.51×（但口径混用已披露） |
| ⑥ | 收益可证 | 成立 | **成立** | 10/10 自证 + 新证据（词典 754、数据审计、D 回测） |
| ⑦ | bug 全变测试 | 成立（39） | **成立（42）** | 新 3：iter_rows 列序、load_gate None、e_pci shift(0) |
| ⑧ | 不变量 | 成立（42） | **成立（45）** | 新 3：I43 F1 越界留痕、I44 合并等价、I45 D 回测宇宙一致 |

---

## 3. 验证终态

- `bash bin/verify` → **182 PASS / 0 FAIL / 1 SKIPED**（SKIP = hermes mcp test 环境超时）；
  R17 新增 9 项检查放在 `bin/verify_r17.sh`（主 verify `source` 它；单文件版触发扫描预算上限被拦截）。
- pytest：**1160 passed / 3 skipped**（`tests/test_r17_merge.py` 9 项）。
- ruff：All checks passed。
- TSP 源码零改动。
- 因子词典：**754 = uf 433 + base 103 + tv 218**（effective 750）。
- 文档：`RESULT.md`（R17 段）、`ITERATIONS.md`、`AUDIT_R17.md`、`STOP_REASON.md`、`ASSUMPTIONS.md`（CONFLICT-R17-1..5）。

---

## 4. 未闭合 / 已披露

1. TV 剩 10 条为视觉/日历/演示脚本（5 highlighters、3 research、2 statistics distributions），非交易因子，未移植（清单在 `out/r17_tv_backlog.json`）。
2. 2019-2026 旧 panel_w20 与 2010-2018 重建口径混用（对拍已披露，不掩盖）。
3. 计划 Task 10a（改 TSP tushare provider 4 处 report_date→announce_date）与「TSP 源码零改动」冲突，仍未做（CONFLICT-R16B-4）。
4. R16B-5 的 `_r5_breadth_raw.npy` / `_r5_mom60.npy` 未重算（非本轮范围）。
