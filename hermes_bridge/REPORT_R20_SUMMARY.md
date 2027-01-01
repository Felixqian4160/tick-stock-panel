# R20 总结报告 — PIT 口径重做定稿：旧达标不成立

日期：2026-12-21　目录：`/media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/`

## 一、一句话结论

**R20 把 R5–R16 的「达标」结论放到合法 PIT 宇宙上重做了一遍 —— 旧达标（A 档 15%/8%/1.875）不成立。**
模拟器 OOS 从 15.54%/−6.80%/Calmar 2.285 降到 **12.27%/−6.67%/1.839**；TSP trunc 从 18.73%/−11.35%/1.65 降到 **17.43%/−10.17%/1.71**。差额可完整分解为「数据代际差 + 宇宙差」两部分。未为保达标调参。

## 二、验收

| 项 | 结果 |
|---|---|
| `bash bin/verify` | **209 PASS / 0 FAIL / 1 SKIPPED，RC=0**（新增 `bin/verify_r20.sh` [25] 段 12 ck） |
| `pytest tests` | **1179 passed / 3 skipped**（1173 + `tests/test_r20_checks.py` 6 项，I53–I56） |
| `ruff check scripts bridge tests` | All checks passed |
| TSP 源码零改动 | `check_backend_unchanged.py` → baseline `f7dbf2aa` 一致 |
| 写入白名单 | 仅 `data/ext_data/hb_r20_pit_score`（新表）+ 策略经 TSP API 落盘 `custom_hb_r20_pit_trunc` |

## 三、O-1→O-7 逐条结果

### O-1 前置：813 池 vs factor_values 到底是什么关系（`out/r20_pool_relation.json`）

- `universe_813.json` = **静态 2026 名单**（HS300∪CSI500 冻结快照，无日期维度）→ **非 PIT**。
- `factor_values` 的每日 symbol == `universe_pit` 的 asof 快照（~800 只/日；203 月度快照×800；8 年中 6 年年内并集逐集相等）。
- 旧 `panel_w20`（`data/research/window_variants_20261212/`）的 symbol 100% ⊂813，但 **≠ 现在的 factor_values∩813**：2019-12 是 659 vs 484、2020 是 707 vs 532（175 只只在旧 panel 出现）→ 旧 panel = **更早一版数据代际** + 静态 813 过滤，两层偏差叠加。
- **方向裁定**：PIT 重做 = 去掉静态 813 这一层（不是「统一到全池」这个说法；R18 的命名不准）。

### O-1 + O-5：PIT 口径定稿数字（`out/r20_pit_final.json`）

| 口径 | 模拟器 IS | 模拟器 OOS | OOS MDD | OOS Sharpe | OOS Calmar | TSP trunc（2025-01-01~2026-12-11） |
|---|---|---|---|---|---|---|
| 旧（静态 813，非 PIT） | 9.49% | 15.54% | −6.80% | 1.405 | 2.285 | 18.73% / −11.35% / 1.65（663 笔 / 暴露 0.5013） |
| **PIT（R20 重做）** | **1.28%** | **12.27%** | −6.67% | 1.134 | **1.839** | **17.43% / −10.17% / 1.71**（682 笔 / 暴露 0.5165） |

- **A 档判定（CAGR≥15% / MDD≤8% / Calmar≥1.875）：不成立。**
  - 模拟器：12.27% < 15%，Calmar 1.839 < 1.875；
  - TSP：MDD −10.17% 超 8% 线，Calmar 1.71 < 1.875。
- PIT 口径下 **IS 只有 1.28% 而 OOS 12.27%** → IS 段没有可用的选参信号（选出来也没用）；这是结构性事实，不是调参能改的。
- TSP 口径说明（与旧数字同口径，只换打分列）：新 ext `hb_r20_pit_score`（1927 分区 / 289050 行）→ 策略 `custom_hb_r20_pit_trunc`（由 `custom_hb_r7_full_i19fix` 克隆，仅替换打分列）；symbols=1337、max_positions=50、等权、mode=position、holding_days=20、matching=open_t+1、fees 0.0002 + slip 5bps。

### O-2：D 段归因重做 —— 数据不能「已排除」（`out/r20_d_attribution.json`）

三段可加和闭合（同 1927 轴、同 5-offset、同 gate，gate 现算与旧缓存逐日一致 diff=0）：

| 段 | IS CAGR | OOS CAGR | OOS Calmar |
|---|---|---|---|
| A 旧数据 + 静态 813 | 9.49% | 15.54% | 2.285 |
| B 新数据 + 静态 813（→ **数据代际差** IS −1.79pp / OOS −1.48pp） | 7.70% | 14.06% | 2.120 |
| C 新数据 + PIT 全池（→ **宇宙差** IS −6.42pp / OOS −1.79pp） | 1.28% | 12.27% | 1.839 |

- **逐格对比**（2020 全年 inner join 116086 行 / 248 列）：equal 4 / corr>0.99 **152** / 0.9–0.99 52 / 0.5–0.9 34 / <0.5 4 / 无可比 2。
- 单位差列**只有 1 个**（`uf_acad_l_turna__w20`，median_ratio 0.148、shift 4.24≈ln100）→ **差异主体是整列数值漂移，不是单位换算**（R19 的「turnover/volume 单位修正」解释只能解释 1/248）。
- **D 段 2010-2018**：原 −2.87% / MDD −52.9%（PIT 全池口径）→ 过滤到静态 813 后 **+1.30% / MDD −44.6%**（宇宙差 +4.17pp）。剩下 −1.3pp 级差为数据代际 + 策略/市场。
- 结论：R18 的「数据排除」**不成立**；D 段归因 = 策略（选股腿无 alpha，主）+ 市场（回撤幅度）+ 数据代际/宇宙（口径，已量化）。

### O-3：PIT 口径重跑 1350 网格（`out/r20_grid_rerun.json`）

9 个 PIT score（`out/_score_r20_pit_k{K}l{L}.npy`，K∈{15,25,35}×L∈{60,120,250}）+ PIT gate，31 秒跑完 1350 组。

- **新 IS 最优 = K25 L250 M60 hold30 l1 0.15 vt 0.2**（IS 3.86% / Calmar 0.316；OOS 8.50% / Calmar 1.352）。
- 定稿基线（K25 L120 M50 hold20 l1 0.30 vt None）**排 632/1350（53.3% 分位）**，IS Calmar 仅 0.049。
- 225 子网格（l1=0.30 / vt=None）IS 最优 = K25 L250 M60 hold30（IS 2.95% / 0.149）。
- OOS 最优 = K25 L250 M20 hold20 l1 0.5 vt None（27.24% / −9.16% / 2.973）—— 但那是 OOS 挑的，不可用。
- **「IS 最优点 = 定稿基线」在三个口径下都不成立**（R13 225 子网格 / R14 1350 旧口径 / R20 1350 PIT 口径）。

### O-4：口径统一（写入 RESULT.md 顶部表）

定稿数字**以 PIT 口径为准**。三组 IS/OOS 数字的逐组口径：
- 9.49 / 15.54：1927 轴（2019-01-02 起）+ 静态 813 旧 panel + 旧 gate（R5/R6 原始口径）
- 7.02 / 14.07：全轴 4119（2010-01-04 起暖机）+ 相位相对旧轴平移 7 天（k mod 20 = 7）+ 静态 813（R17/R18 同运行口径）
- **1.28 / 12.27**：PIT panel（2019 起，build_score lag=21）+ PIT gate + 旧 1927 轴相位（**R20 定稿口径**）

### O-6：NaN 盲统计 bug（`out/r20_nanfix.json`）

- `scripts/r17_d_panel.py:107`：`(a == a).any() and (a == a).any()` → `both = (a == a) & (b == b)`。
- 重算：**3 列逐值一致 / 27 列有差 / 218 列无可比非空**（inner_join 6853；worst `uf_gtja_180__w20` 2.47e9）。
- 「221/248 列逐值一致」**作废**；三处表述已更正：RESULT.md:889、REPORT_R17_SUMMARY.md:28、ASSUMPTIONS.md:405。

### O-7：追溯标注 12 条全部落文（`out/r20_retro_landed.json`）

| # | 文件 | 标注内容 |
|---|---|---|
| 1 | RESULT.md | 定稿数字基于静态 813 非 PIT → PIT 重做后 A 档不成立 |
| 2 | RESULT.md | 「IS 最优点=基线」三口径均不成立（R20：基线排 632/1350） |
| 3 | RESULT.md + AUDIT_R18.md | 数据不可「排除」；代际 −1.48pp / 宇宙 −1.79pp；D 过滤 813 后 +1.30% |
| 4 | RESULT.md / REPORT_R17_SUMMARY.md / ASSUMPTIONS.md | 221/248 → 3/27/218 |
| 5 | RESULT.md + AUDIT_R18.md | 「重建为全池」→ 应为「PIT 过滤 factor_values（~800/日）」 |
| 6 | RESULT.md | effective 750 → 754 − 11 alias = 743 |
| 7 | RESULT.md | 全轴 4119 族 4 份产物相位 +7，与 1927 轴不可直接比 |
| 8 | RESULT.md | 新鲜度：factor_values 到 12-21；adj_factor/kline_daily_raw 仍 12-14 |
| 9 | RESULT.md | 无 description 517（uf 196 / tv 218 / base 103） |
| 10 | RESULT.md | I1–I48；I35–I48 未落独立清单 |
| 11 | RESULT.md | verify：R19 新增 r19、R20 新增 r20 |
| 12 | RESULT.md | nogate 消融成本口径与带闸门不同 → 非干净消融 |

## 四、八条核心原则 R20 判定

| # | 原则 | 判定 | 依据 |
|---|---|---|---|
| ① | 收益×10（≥187%） | **不成立** | PIT 口径更远：B2 上界未变，新 IS 最优 OOS 仅 8.50% |
| ② | 速度×10 | **不成立** | 沿用 1.76×（本轮未提速） |
| ③ | 回撤不变差 | **成立** | PIT 定稿 MDD −6.67%（模拟器）/ −10.17%（TSP），相对同口径未变差 |
| ④ | 代码砍半 | **已放弃** | R18 裁定 |
| ⑤ | 数据正确×10 | **部分成立** | 按 PIT 重做重判：维持 6.01~7.25×，但口径注已补；数据「正确」在旧代际上不成立 |
| ⑥ | 收益可证 | **成立** | 自证 + R20 新证据（PIT 复现、1350 网格、分解闭合） |
| ⑦ | bug 全变测试 | **成立** | 44 → 46（R20-NB1 NaN 盲统计 / R20-NB2 旧 panel 数据代际） |
| ⑧ | 不变量 | **成立** | 48 → 50（I53 PIT 宇宙一致性 / I54 PIT 定稿可复现） |

## 五、新增/修改文件

**新增脚本**：`scripts/r20_pool_relation.py`、`r20_pit_scores.py`、`r20_nanfix_stats.py`、`r20_grid_rerun.py`、`r20_tsp_build.py`、`r20_tsp_run.py`、`r20_pit_final.py`、`r20_d_attribution.py`

**新增产物**：`out/r20_pool_relation.json`、`r20_nanfix.json`、`r20_grid_rerun.json`、`r20_pit_final.json`、`r20_d_attribution.json`、`r20_retro_landed.json`、`r20_tsp_pit_trunc.json`（+`_metrics.json`）、`out/_score_r20_pit_k{15,25,35}l{60,120,250}.npy`（9 个）、`out/variants_r20_813/`、`out/d_panel_w20_813/`

**新增测试/验收**：`tests/test_r20_checks.py`（6 项，I53–I56 + 分解闭合）、`bin/verify_r20.sh`（12 ck，已 source 进 `bin/verify`）

**文档**：`AUDIT_R20.md`、`RESULT.md`（R20 头段置顶）、`ITERATIONS.md`（R20-0~R20-6）、`STOP_REASON.md`（R20 段）

**改代码**：`scripts/r17_d_panel.py:107`（O-6 bug 修）；`scripts/r20_d_attribution.py` / `r20_pit_scores.py`（ruff）

## 六、遗留问题（未做，非阻塞）

| # | 问题 | 性质 |
|---|---|---|
| O-8 | `adj_factor` / `kline_daily_raw` 停 2026-12-14（kline_daily 已到 12-21） | 数据新鲜度 |
| O-9 | 不变量 I1–I48 无独立全表文档（`out/r13_invariants.md` 止于 I34） | 文档 |
| O-10 | 全轴族 4 份 R18 产物未重算（仅在 RESULT.md 加相位注） | 口径 |
| O-11 | nogate 消融成本口径不一致（仅加注，未重跑） | 口径 |
| O-12 | 扩大回测 11 项 / 对照 (a)(b) 未随 O-1 用 PIT 重跑 | 口径 |
| 新增 | PIT 口径下真实天花板尚未重估（Calmar 1.839 是「静态 813 非 PIT」时代的 2.285 的替代值，是否还有可优化空间需新一轮实验） | 研究 |
| 新增 | `factor_values` 2026 年有 5 个 kline 日期缺失（467 vs 800 只/日，2026-12-18 采样）—— 样本外尾部覆盖需复核 | 数据 |

## 七、对后续方向的直接影响

1. **不要再引用 15.54% / 2.285 / 18.73% / Calmar 1.875 作为达标证据** —— 它们只在静态 813 非 PIT 宇宙上成立。
2. 定稿基线（K25 L120 M50 hold20 l1 0.30）在 PIT 口径下 IS Calmar 0.049 → **IS 选参这条路在 PIT 数据上基本无信号**；任何新配置必须在 PIT 上重新证明。
3. 数据代际差（−1.48pp OOS）说明旧 panel 与当前 factor_values 不是同一份数据 → 所有「复现旧数字」的努力在 PIT 上都不会成功，这是预期内的。
4. 若还要追 A 档（15%/8%/1.875），PIT 口径下需要的是**新 alpha 源**（行业中性需行业列、另类数据需采购、分钟数据需 Pro+ 权限），不是调参。
