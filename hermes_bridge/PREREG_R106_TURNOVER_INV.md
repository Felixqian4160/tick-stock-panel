# PREREG R106 —— 低换手因子（−turnover_rate_f 取反版）

- 编号：R106 ｜ 日期：2026-12-31 ｜ 状态：**预注册**
- 数据源：`data/research/r35_daily_basic/year=*.parquet`（`turnover_rate_f`，2019–2026，现有数据）
- 脚本 `scripts/r106_turnover_f_inv.py` ｜ 产物 `out/r106_turnover_f_inv.json`

## 1. 来源与诚实披露

R105 发现 `turnover_rate_f`（自由流通换手率）三段 IC **同号为负**且幅度大：
train −0.0806 / oos −0.0584 / holdout −0.1372（IR −0.489 / −0.217 / −0.486）。
按「低换手 → 未来收益更高」的**既有先验**（换手率异象）取反为 `uf_db_turnover_inv = −turnover_rate_f`。

**披露**：符号是看到 R105 结果后才定的（**post-hoc**），不是独立假设；
因此本轮的验证重点放在**策略层**（C00 harness），不把因子层 IC 当作新证据。

## 2. 假设

- H1：`−turnover_rate_f` 在 C00 harness 的 OOS 上 Calmar > C00 基线（1.33）且 MDD 不劣于 −6.02%
- H2：与基线 50/50 混合后 OOS Calmar 不劣于基线

## 3. 口径

- 因子层：fwd20、逐日横截面 Spearman、三窗口（同 R105，仅取反）
- 策略层：C00 harness 同口径（5 offset、IS 2020–2024 / OOS 2025–2026、invvol、m_pos=50、hold=20、双闸门、成本 0.0014）
- 多重比较：2 条（H1、H2）→ BH-FDR q=0.10

## 4. 失败即停

- 策略层 OOS Calmar ≤ 基线 → **不入面板**，记路径级失败。
- 若通过 → 仍需用户确认后才写面板。

## 5. 不改

不改 schema、不删 alias、不采购、不接 cron。
