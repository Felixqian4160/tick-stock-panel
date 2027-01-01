# R117 —— factor_values_mid 的 99 个 mid_* 因子三窗口 IC 扫描 + harness 策略层

> 预注册 `PREREG_R117_MID_FACTORS.md` ｜ 脚本 `scripts/r117_mid_factor_scan.py`、`scripts/r117_mid_harness.py`
> 产物 `out/r117_mid_factor_scan.json`、`out/r117_mid_harness.json`

## 1. 为什么做

`factor_values_mid` 的 99 个 `mid_*` **不在 768 条因子注册表、不在 eval_v1**（`mid defs 0`、`eval mid in eval 0`）→ 从未评估过的候选池。

## 2. 三窗口 IC 扫描（99 个）

- fwd20，逐日横截面 Spearman IC（≥30 只），train 2020–2024 / oos 2025–2026 / holdout 2026
- **7/99 过门槛**（三段同号为正 且 holdout |IC| ≥ 0.02）

| factor | train | oos | holdout | IR |
|---|---:|---:|---:|---:|
| mid_157_lhs | 0.0193 | 0.0338 | 0.0634 | 0.30 |
| mid_quan_go_gapma | 0.0171 | 0.0308 | 0.0618 | 0.48 |
| mid_042_num | 0.0605 | 0.0208 | 0.0611 | 0.25 |
| mid_042_div | 0.0605 | 0.0208 | 0.0611 | 0.25 |
| mid_0ab7cb7d | 0.0150 | 0.0271 | 0.0489 | 0.23 |
| mid_157_rrd | 0.0057 | 0.0268 | 0.0473 | 0.22 |
| mid_quan_lvlh2_sig | 0.0006 | 0.0081 | 0.0202 | 0.18 |

- **BH-FDR q=0.10（n=94）→ 0 条拒绝**（holdout 的 IC IR 都不显著）
- `mid_042_num` 与 `mid_042_div` 数值完全相同（重复对）

## 3. harness 策略层（6 个去重后）

> **第 7 个（`mid_042_div`）为何未进 harness**：它与 `mid_042_num` 的 **Spearman = 0.9999997**（数值不同但秩完全同序，属单调变换的同一因子，三段 IC 逐位相同）→ **按重复对去重**，只保留 `mid_042_num`。

口径同 C00：rank 百分位、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014。

| factor | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---|---|---:|
| mid_157_lhs | −3.72% / −0.12 | 5.20% / 0.42 | −13.19% |
| mid_quan_go_gapma | −2.89% / −0.11 | 8.02% / **1.08** | −7.40% |
| mid_042_num | 0.16% / 0.01 | 0.02% / 0.00 | −5.63% |
| mid_0ab7cb7d | −3.58% / −0.12 | 4.99% / 0.47 | −11.02% |
| mid_157_rrd | −3.70% / −0.11 | 6.03% / 0.48 | −12.87% |
| mid_quan_lvlh2_sig | −1.85% / −0.09 | 1.57% / 0.24 | −6.53% |

**基线 C00**：IS 2.57% / 0.20；OOS 7.93% / **1.33**；MDD −6.02%。

## 4. 判定

- **全部低于基线**（最高 OOS Calmar 1.08 < 1.33），且 5/6 的 IS 为负 → **策略层失败**（路径级）
- 再次印证「**因子层 IC 正 ≠ 策略层有效**」
- **不改变 R86 上限推导**（R117 变体 Calmar ≤ 1.08，未进入高 Calmar 候选区间）
- 未入面板、未改 schema

## 4.1 委派说明（P1-b）

R117 的两步（IC 扫描 / harness）**按 goal 第 9 节标准理论上可委派 Flash**（脚本自包含、验收命令明确）。
**本轮未委派的具体原因**：harness 依赖主仓 `out/` 下**未入库的缓存**（`_cache_ret.npy` / `_cache_symbols.npy` / `_cache_dates.npy` 等，被 `.gitignore` 排除，子代理拿不到）与既有 C00 基线数字（`out/r52_*`），
委派需先把缓存与口径合同打包复制给子代理，成本高于主代理直接跑（IC 扫描 3 分钟、harness 6 分钟）。
**下轮计划**：把「缓存打包 + 口径合同」做成一个可委派的入口（`scripts/r119_delegate_pack.py`），之后 R11x 研究类任务委派 Flash 执行、Pro 复核。

## 5. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r117_mid_factor_scan.py
../backend/.venv/bin/python scripts/r117_mid_harness.py
```
