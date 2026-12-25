# AUDIT_R19.md — R19 六层全面体检

日期：2026-12-21　目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`
结构化结果：`out/r19_audit_report.json`（33 条：8 P0 / 5 P1 / 7 P2 / 13 ok）

---

## P0（推翻达标结论 / 必须先裁）

### P0-1　813 池非 PIT（最优先）
`data/universe_813.json` 是静态 813 只名单（`scripts/build_pit_universe.py` 自述「2026 年的 HS300∪CSI500 名单」）：
与最新 PIT 快照（2026-11-30，800 只）只重叠 797，16 只不在最新快照里，且不等于任何连续 1~14 个快照的并集 → **无日期维度、非 PIT**。
真正的 PIT 表 = `data/universe_pit/constituents.parquet`：203 个月度快照（2010-01-29 ~ 2026-11-30），**每快照恰好 800 只（300+500）**，定义 = 每月末 HS300+CSI500 指数成分（Tushare `index_weight`），回测按「交易日 asof 最近快照 backward」过滤。
`factor_values` 本身已是 PIT 过滤（`factor_values_build._universe_pit` → `_filter_pit`：每日 ~798-800 只、2010 每日 ~778 只）。
**旧 panel_w20（2019-2026，659~805 只/年）的 symbol 100% ⊂ 静态 813** → 旧口径是非 PIT。
→ 裁定（`out/r19_pool_813_definition.json`）：**正确方向 = 用 PIT 宇宙重建 2010-2018（已做 = D 段）+ PIT 重建 2019-2026（R18 已做）**；R18 说的「统一到全池」命名不对（那其实是 PIT 过滤后的 factor_values，不是无过滤全市场）。
→ **定稿的 15.54% / −6.80% / 2.285（以及 TSP 定稿 18.73%）建立在静态 813 的旧 panel 上 → 已被削弱**。

### P0-2　R18「池差」归因不完整 → 混了「数据代际差」
旧 panel_w20 是 2026-12-12 建的，早于 2026-12-13 的 turnover_rate（万分比→百分比）与 volume（手→股）单位修正：
- `uf_acad_l_turna__w20`：旧 −0.869 vs 重建 −5.545（差 ≈ ln(100)）→ turnover 100×
- `uf_gtja_180__w20`：旧 −1.53e8 vs 重建 −44 → volume 走了 `-volume` 分支
→ R18 把旧 vs 重建的差全归「symbol 池不同（813 vs 886-896）」不完整：真实差异 = 宇宙差 + 数据代际差。**D 段「数据排除」需改写为「未定」**。

### P0-3　「IS 最优点 = 定稿基线」不成立
- R14 的 1350 网格（旧 1927 轴，与定稿同相位）：IS 最优 = **K35 L60 M30 hold20 l1 0.15 vt 0.2，IS Calmar 1.053**，不是基线（0.953）。
- R18 的全轴重算（另一口径）：最优 K35 L120 M40 hold30 l1 0.5（0.862）；**基线排 584/1350（56.8% 分位）**。
- 「IS 最优点 = 定稿基线」只出自 **R13 的 225 子网格**（旧 IS 0.937）。
→ 三个口径都不支持原句；需追溯标注。

### P0-4　IS/OOS 三组数字不是同一口径
| 组 | 值 | 口径 |
|---|---|---|
| A 9.49% / OOS 15.54% | 旧 `_score_icw_w20.npy` | 旧 1927 轴（2019-01-02 起）+ 静态 813 panel + 旧相位 |
| B 7.02% / 14.07% | `_d_score_icw_w20_ext.npy` | 全轴 4119（2010-01-04 起，2010 暖机）+ 全轴 offset（相位 +7） |
| C 1.28% / 12.27% | `_score_r18_unified_w20.npy` | 重建 PIT panel 2019-2026 + 旧 1927 轴 |

RESULT.md 的「定稿」数字以 A 组为准 → 已被 P0-1 削弱。

### P0-5　达标结论逐条
| 结论 | 状态 |
|---|---|
| A 档 15% / MDD 8% / Calmar 1.875 | **已被削弱**（OOS 2.285 基于非 PIT panel） |
| TSP 定稿 18.73% / −11.35% / 1.65 | **已被削弱**（数字未变，但 score 由静态 813 panel 派生） |
| 模拟器 15.54% / −6.80% / 2.285 | **已被削弱** |
| 八条原则 R18 判定 | 维持（③⑥⑦⑧ 成立 / ⑤ 部分 / ①② 不成立 / ④ 放弃） |

### P0-6　TSP 源码状态：05:31 update_tsp 事故（已修）
`logs/update_tsp.log` 05:31:29 拉到 `3e34d243`，本地补丁 0001/0002/0003/0008 重放全 rejected → 自动回滚 `7e7b5d67` → **丢了 `backend/app/backtest/__init__.py` 的 `scoring_compat.install()` 挂载**（baseline 4 个 modified 文件 → 3 个）→ `check_backend_unchanged.py` 红。
**已修**：从 `patches/0008-scoring-compat.patch` 原样补回挂载 → `check_backend_unchanged.py` 报 baseline sha `f7dbf2aa` 一致（4 文件）。**不是研究轮改的源码**。

### P0-7　「221/248 列逐值一致」是 NaN 盲统计
`r17_d_panel.py:107` 是 `(a==a).any() and (a==a).any()`（应为 `(b==b)`）：b 全空时整列被跳过计「一致」。正确分解：**3 列一致 / 27 列有差 / 218 列两侧无可比非空**。已写进 RESULT.md:866 / REPORT_R17_SUMMARY.md:28 / ASSUMPTIONS.md:405，需更正。

### P0-8　「TSP 源码零改动」当前状态
`git status -- backend/app backend/tests` 非空（3 modified + untracked）= baseline 本地补丁集（已 reanchor），`check_backend_unchanged.py` 通过 → **本轮无新增改动**。

---

## P1（影响后续方向）

1. **相位错位影响面**（`out/r19_phase_audit.json`）：k=2187, k mod 20=7；`simulate_weighted` 的 offset 是轴 index 基准。受影响 = `r17_d_backtest` / `r18_d_rootcause` / `r18_is_oos_change`(C,D,E) / `r18_is_opt_recheck`（全轴 4119 族）；**R5–R16 的 1927 轴族不受影响**（r13/r14/r15/r16/r17 expanded 全部 `bt.load_core`→`_cache_dates`）。
2. **新鲜度**：`factor_values` 曾停 2026-12-18（kline 12-21）→ **R19 已修**：`r16_rebuild_range.py --latest` 重建 2026 → 538 列/186,661 行，契约 PASS；`adj_factor` / `kline_daily_raw` 仍停 **2026-12-14**（P1 余项）。
3. **扩大回测 11 项口径**：全走 1927 轴（相位一致），宇宙 = 静态 813（同定稿，受 P0-1）。
4. **verify 覆盖缺口**：191 项没有相位对齐断言、宇宙（PIT/静态）一致性断言、口径声明断言 → 本轮新增 `bin/verify_r19.sh`。
5. **不变量文档缺口**：I1–I34 有 `out/r13_invariants.md` 清单；**I35–I48 无独立清单**。

## P2（文档层）

- 517 个因子无 description（uf 196 + tv 218 + base 103）→ 未闭合。
- 7 对 `exp_≡tv_c_` 已合并（`out/r19_fixed.json`）：754 / alias 4 / effective 750 → **754 / 11 / 743**。
- ext_data 73 张全有 config：66 持 12-11、4 停 11-13（b_variant_score/b_variant_score2/dyn_ic_score/hb_r7_score）、3 张 0 分区（ext_auction_scan/ext_gn_ths/ext_hy_ths）。
- R18 d_rootcause 的 nogate 消融成本口径不一致（port vs port*w−c|Δw|）→ 不能当干净消融。
- 行数：scripts 21,633 / bridge 1,204 / tests 5,204 = 28,041 行；71 个脚本未被 tests 引用。
- 测试：`backend/.venv` → 1169 passed / 1 skipped（缺 hypothesis）；`.venv` → 3 skipped（需 polars）。

---

## 本轮自动修（`out/r19_fixed.json`）
1. 7 对 `exp_* ≡ tv_c_*`（maxdiff 0.0）合并 alias → effective 750→743（registry 备份 `.bak_r19`）。
2. 05:31 `update_tsp.sh` 事故：补回 `backend/app/backtest/__init__.py` 的 scoring_compat 挂载（baseline `f7dbf2aa`）。
3. `test_r17_merge.py` / `verify_r17.sh` 数字同步（alias 4→11、effective 750→743）。

## 交付物
- `out/r19_audit_report.json`（六层 33 条）
- `AUDIT_R19.md`（本文件）
- `out/r19_conclusion_ledger.json`（26 条：成立 17 / 部分 7 / 不成立 2 / 9 需追溯）
- `out/r19_retro_labels.md`
- `out/r19_pool_813_definition.json` / `out/r19_phase_audit.json` / `out/r19_data_inventory.json` / `out/r19_fixed.json`
