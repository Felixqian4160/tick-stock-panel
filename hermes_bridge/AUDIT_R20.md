# AUDIT_R20.md — R20 PIT 口径重做定稿 + NaN bug 修 + 追溯标注落文

日期：2026-12-21　目录：hermes_bridge/

## 一、P0 闭合（O-1 → O-7）

| 项 | 状态 | 证据 |
|---|---|---|
| O-1 前置 813 vs factor_values 关系 | ✅ 已闭合 | `out/r20_pool_relation.json`：813 = 静态 2026 名单（非 PIT）；factor_values 日截面 == universe_pit asof 快照（~800/日）；旧 panel_w20 ⊂813 但 ≠ 现 factor_values∩813（2019-12 659 vs 484；2020 707 vs 532）→ 旧数据代际 |
| O-1+O-5 PIT 重做定稿 | ✅ 已闭合 | `out/r20_pit_final.json`：模拟器 OOS 12.27%/−6.67%/1.839（旧 15.54%/−6.80%/2.285）；TSP trunc 17.43%/−10.17%/1.71（旧 18.73%/−11.35%/1.65）→ **A 档不成立** |
| O-6 NaN bug | ✅ 已修 | `scripts/r17_d_panel.py:107` → `both=(a==a)&(b==b)`；`out/r20_nanfix.json`：3 一致 / 27 有差 / 218 无可比（inner_join 6853） |
| O-2 D 段归因 | ✅ 已闭合 | `out/r20_d_attribution.json`：数据代际差 OOS −1.48pp / 宇宙差 −1.79pp（IS −1.79 / −6.42）；D 过滤 813 → +1.30%/−44.6%（原 −2.87%/−52.9%） |
| O-3 1350 网格重跑 | ✅ 已闭合 | `out/r20_grid_rerun.json`：PIT 口径新 IS 最优 K25 L250 M60 hold30 l1 0.15 vt 0.2（IS Calmar 0.316）；基线 632/1350（53.3%）；OOS 最优 K25 L250 M20 hold20 l1 0.5 vt None（27.24%/9.16%/2.973） |
| O-4 口径统一 | ✅ 已闭合 | RESULT.md 顶部表：三组数字（9.49/7.02/1.28）逐组口径已列出；定稿以 PIT 口径为准 |
| O-7 追溯标注 12 条 | ✅ 已落文 | `out/r20_retro_landed.json`（12/12 已落文）；改 RESULT.md / REPORT_R17_SUMMARY.md / ASSUMPTIONS.md / AUDIT_R18.md |
| 八条原则重判 | ✅ 已写 | RESULT.md R20 头段（①不成立 ②不成立 ③成立 ④放弃 ⑤部分 ⑥成立 ⑦成立 ⑧成立） |

## 二、关键数字

- 模拟器（同 1927 轴，5-offset 均值，cost 0.0014，M=50 invvol hold20，gate l1=0.30）：
  - 旧（静态 813）：IS 9.49% / −9.96% / 0.953；OOS 15.54% / −6.80% / 1.405 / 2.285
  - PIT：IS **1.28%** / −26.05% / 0.049；OOS **12.27%** / −6.67% / 1.134 / **1.839**
- TSP trunc（2025-01-01~2026-12-11，symbols=1337，max_positions=50，等权，holding 20，open_t+1）：
  - 旧 `custom_hb_r7_full_i19fix`：18.73% / −11.35% / 1.20 / 1.65 / 663 笔 / 暴露 0.5013
  - 新 `custom_hb_r20_pit_trunc`（ext `hb_r20_pit_score`）：**17.43% / −10.17% / 1.10 / 1.71 / 682 笔 / 暴露 0.5165**
- PIT 1350 网格：基线 632/1350；best IS K25 L250 M60 hold30 l1 0.15 vt 0.2（IS 3.86%/Calmar 0.316; OOS 8.50%/1.352）；best 225 (l1=0.30 vt=None) K25 L250 M60 hold30（IS 2.95%/0.149; OOS 10.01%/1.361）；best OOS K25 L250 M20 hold20 l1 0.5 vt None（27.24%/2.973）
- 分解：旧→新813（数据代际）OOS −1.48pp（IS −1.79pp）；813→PIT（宇宙差）OOS −1.79pp（IS −6.42pp）；D 段过滤 813：+1.30%/MDD −44.6%（宇宙差 +4.17pp），其余（−4.17pp）为数据代际 + 策略/市场

## 三、结论

1. **旧达标（A 档 15%/8%/1.875）不成立**：PIT 口径 OOS 12.27%（<15%）与 Calmar 1.839（<1.875）；TSP PIT 17.43%/−10.17%/1.71（MDD 超 8%）。
2. PIT 口径下 2019-2026 的 IS 只有 1.28% 而 OOS 12.27% → 不存在「IS 选参」的可用 alpha 信号（选出来也没用）。如实记录，未调参。
3. 813 静态池 + 旧数据代际同时贡献了旧定稿的 3.27pp OOS（1.48 数据代际 + 1.79 宇宙差）；旧定稿的「α」有一部分是幸存者偏差。
4. 数据不能「已排除」：D 段归因须含数据代际/宇宙两类（新数字见上）。
5. R19 retro labels 12 条全部落文。

## 四、产物

`out/r20_pool_relation.json`、`out/r20_nanfix.json`、`out/r20_grid_rerun.json`、`out/r20_pit_final.json`、`out/r20_d_attribution.json`、`out/r20_retro_landed.json`、`out/r20_tsp_pit_trunc.json`（+`_metrics.json`）、`out/_score_r20_pit_k{15,25,35}l{60,120,250}.npy`、`out/variants_r20_813/`、`out/d_panel_w20_813/`、`scripts/r20_*.py`、`AUDIT_R20.md`、RESULT.md（R20 头段）、ITERATIONS.md（R20 段）
