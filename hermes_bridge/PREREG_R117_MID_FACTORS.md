# PREREG R117 —— `factor_values_mid` 99 个中间因子：三窗口 IC 扫描（新候选池）

- 编号：R117 ｜ 日期：2027-01-01 ｜ 状态：**预注册（跑前写）**
- 数据源：`data/factor_values_mid/{year}.parquet`（17 年，101 列 = symbol/date + 99 个 `mid_*`）
- 脚本 `scripts/r117_mid_factor_scan.py` ｜ 产物 `out/r117_mid_factor_scan.json`

## 1. 为什么

`factor_values_mid` 的 99 个 `mid_*` **不在 768 条因子注册表里、也不在 eval_v1 里**（`mid defs 0`、`eval mid in eval 0`）
→ 从未被评估过，是一块**未开采的候选池**（101 列，非空率 100%）。

## 2. 假设

- H1：99 个 `mid_*` 里存在「三窗口 IC 同号为正 且 holdout |IC| ≥ 0.02」的候选。
- 单变量：每个 mid 因子算三窗口 IC（同 R80/R91/R92 口径）。

## 3. 口径

- fwd20（close[t+20]/close[t]−1）；逐日横截面 Spearman IC（≥30 只）
- 三窗口：train 2020–2024 / oos 2025–2026 / holdout 2026
- **门槛**：三段 IC 同号为正 且 holdout |IC| ≥ 0.02；BH-FDR q=0.10（n=99）
- 通过者 → 再走 C00 harness 策略层验证（同口径 5 offset）

## 4. 失败即停

- 全部未过门槛 → 路径级失败，记录。
- 通过者才进 harness；harness 未过 → 不入面板。

## 5. 不改

不改 schema、不删 alias、不采购、不接 cron；只做扫描。
