# R19 总结报告 — 六层全面体检 + 待解决问题清单

日期：2026-12-21　目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`

## 一、R19 做了什么（一句话）

六层体检（数据/因子/回测/代码/结论/TSP 集成）共 **33 条**：**8 P0 / 5 P1 / 7 P2 / 13 ok**；
产出结论账本 26 条（成立 17 / 部分成立 7 / 不成立 2）、追溯标注 12 条；
自动修 3 项：7 对 exp≡tv_c 合并（750→743）、05:31 update_tsp 事故补回、factor_values 2026 重建到 12-21。
验收：**verify 199 PASS / 0 FAIL / 0 SKIPED（RC=0）**；pytest **1173 passed / 3 skipped**。

## 二、8 个 P0（体检结论）

| # | 结论 | 证据 |
|---|---|---|
| P0-1 | **813 池（`universe_813.json`）是静态 2026 名单，非 PIT** → 定稿 15.54%/−6.80%/2.285、TSP 18.73% 建立其上 → **已被削弱**。合法 PIT = `universe_pit`（203 月度快照×800，asof backward）；`factor_values` 已 PIT 过滤 | `out/r19_pool_813_definition.json` |
| P0-2 | R18「池差」归因不完整：旧 panel 生于 12-12，早于 12-13 单位修正（turnover 万分比→百分比 / volume 手→股）→ 差异 = 宇宙差 + **数据代际差**；「数据排除」应改「未定」 | `out/r19_audit_report.json` |
| P0-3 | 「IS 最优点 = 定稿基线」**不成立**：R14 1350 网格 IS 最优 K35 L60 M30 hold20 l1 0.15 vt 0.2（1.053）≠ 基线 0.953；R18 全轴基线排 584/1350；原句只出自 R13 225 子网格 | `out/r14_expanded_backtest.json`, `out/r18_is_opt_recheck.json` |
| P0-4 | IS/OOS 三组数字三套口径：**9.49 / 7.02 / 1.28**（旧 1927 轴+静态813 / 全轴 4119+相位+7 / PIT 重建+旧 1927 轴） | `out/r18_is_oos_change.json`, `out/_r18_unified_rerun.json` |
| P0-5 | 达标结论逐条：A 档 15/8/1.875 · TSP 定稿 18.73/−11.35/1.65 · 模拟器 15.54/−6.80/2.285 → **已被削弱**；八条原则 R18 维持 | `out/r19_audit_report.json` §5 |
| P0-6 | 05:31 `update_tsp.sh` 事故：拉到 3e34d243 → 补丁全 rejected → 回滚 7e7b5d67 丢 `scoring_compat.install()` 挂载 → **已修**（baseline `f7dbf2aa` 一致） | `logs/update_tsp.log` |
| P0-7 | 「221/248 列逐值一致」NaN 盲统计（`r17_d_panel.py:107` `(a==a)` 应为 `(b==b)`）→ 真实 **3 一致 / 27 有差 / 218 无可比** | `scripts/r17_d_panel.py:107` |
| P0-8 | TSP 源码零改动：本轮无新增改动（= baseline 本地补丁集） | `scripts/check_backend_unchanged.py` |

## 三、R19 自动修的 3 项

1. 7 对 `exp_*≡tv_c_*`（maxdiff 0.0）合并 alias → **754 / alias 4 / effective 750 → 754 / 11 / 743**（registry 备份 `.bak_r19`）；`test_r17_merge.py` / `verify_r17.sh` 数字同步。
2. 05:31 update_tsp 事故：补回 `backend/app/backtest/__init__.py` 的 `scoring_compat.install()` 挂载。
3. `factor_values` 2026 停 12-18 → `r16_rebuild_range.py --latest`（带 v0.5.3 注册兼容层）重建 → **538 列 / 186,661 行 / 到 12-21**，契约 PASS。
   （坑：直接 `rebuild_latest_year()` 只有 518 列——少了 `r16_v053_registry_compat`，20 个 custom factor 注册失败。）

## 四、待解决问题（按优先级）

### P0 — 必须先裁定/重做（推翻达标结论的）

| # | 问题 | 建议动作 |
|---|---|---|
| O-1 | **定稿数字建立在非 PIT 宇宙上**（静态 813） | 用 PIT 宇宙重做 2019-2026 的 IS 选参 → OOS 判定 → 重定定稿基线（TSP trunc 与模拟器两套都重） |
| O-2 | **D 段「数据排除」被推翻一半**（数据代际差混在池差里） | 在统一单位下重算旧 vs 重建的逐格对比（拆「宇宙差 / 数据代际差」），并重做 D 段归因 |
| O-3 | **「IS 最优点=定稿基线」不成立** | 追溯标注已写（`r19_retro_labels.md` #2）；需在统一（PIT）口径下重跑 1350 网格并报新最优点 |
| O-4 | **IS/OOS 三组数字口径不一**（9.49 / 7.02 / 1.28） | 明确定稿以哪组为准；`RESULT.md` 全部定稿数字加「PIT 口径重定」注 |
| O-5 | **达标结论（A 档 / TSP 定稿 / 模拟器）已被削弱** | 与 O-1 一起：PIT 口径重定后再判是否达标 |
| O-6 | **`r17_d_panel.py:107` 的 `(a==a)` bug 未修** | 改成 `(b==b)` 后重算「221/248」一致性统计（真实 3/27/218），并更正 RESULT.md:866 / REPORT_R17_SUMMARY.md:28 / ASSUMPTIONS.md:405 |
| O-7 | **追溯标注 12 条只落清单未落文** | 按 `out/r19_retro_labels.md` 逐条改 RESULT.md / REPORT_R17_SUMMARY.md / AUDIT_R18.md / ASSUMPTIONS.md |

### P1 — 影响后续方向

| # | 问题 | 建议动作 |
|---|---|---|
| O-8 | `adj_factor` / `kline_daily_raw` 停 2026-12-14（kline_daily 12-21） | 补数/重同步 |
| O-9 | 不变量 I35–I48 无独立清单文档（只有 r13_invariants.md 到 I34） | 补一份 I1–I48 全表（陈述+测试） |
| O-10 | 全轴 4119 族 4 份产物（r17_d_backtest / r18_d_rootcause / r18_is_oos_change CDE / r18_is_opt_recheck）相位 +7 | 用对齐相位重算或全部标口径 |
| O-11 | R18 d_rootcause 的 nogate 消融成本口径不一致（port vs port·w−c|Δw|） | 重做干净消融（同成本口径） |
| O-12 | 扩大回测 11 项 / 对照 (a)(b) 宇宙 = 静态 813（受 O-1） | 随 O-1 一起用 PIT 重跑 |

### P2 — 文档/清理层

| # | 问题 | 建议动作 |
|---|---|---|
| O-13 | 517 因子无 description（uf 196 / tv 218 / base 103） | 补描述或显式标「无描述」 |
| O-14 | ext_data：66 张持 12-11、4 张停 11-13（b_variant_score/b_variant_score2/dyn_ic_score/hb_r7_score）、3 张 0 分区（ext_auction_scan/ext_gn_ths/ext_hy_ths） | 标注/清理 |
| O-15 | 测试日期漂移：`test_integration_mcp.py` 2 条随日期 skip（本轮 1173+3 而非 1175+1） | 改成固定 fixture 日期 |
| O-16 | 71 / 113 个 scripts 无 tests 引用；行数 28,041 | 归档一次性脚本 / 标活代码 |
| O-17 | R18 的 4 份全轴产物与 R5–R16 的 1927 轴数字不可比（已在 phase audit 记录） | 在 R18 文档加显式口径注 |

## 五、交付物

`out/r19_audit_report.json`（33 条）· `AUDIT_R19.md` · `out/r19_conclusion_ledger.json`（26 条）· `out/r19_retro_labels.md`（12 条）· `out/r19_pool_813_definition.json` · `out/r19_phase_audit.json` · `out/r19_data_inventory.json` · `out/r19_fixed.json` · `bin/verify_r19.sh` · `tests/test_r19_checks.py` · `RESULT.md`（R19 段）· `ITERATIONS.md` · `STOP_REASON.md`（R19 段）
