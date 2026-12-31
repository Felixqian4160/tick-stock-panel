# R92 —— GAP-T2 财务字段第 2 批（4 条）三窗口 eval：0/4 过门槛

> 预注册 `PREREG_R92_D1_FIN_BATCH2.md` ｜ 脚本 `scripts/r92_d1_fin_factors_batch2.py`
> 产物 `out/r92_d1_fin_factors_batch2.json` ｜ 口径同 R91（fwd20、逐日横截面 Spearman、≥30 只、announce_date 后 T+1）

## 1. 结果

| 因子 | train_2020_2024 IC / IR | oos_2025_2026 | holdout_2026 | 判定 |
|---|---|---|---|---|
| `uf_fin_current_ratio` | −0.0239 / −0.160 | −0.0069 / −0.060 | −0.0154 / −0.124 | ❌ 三段同为负 |
| `uf_fin_asset_turnover` | +0.0021 / 0.018 | +0.0082 / 0.080 | **−0.0051** / −0.055 | ❌ 符号翻转 |
| `uf_fin_capex_ratio` | −0.0169 / −0.154 | +0.0106 / 0.119 | −0.0031 / −0.029 | ❌ 符号翻转 |
| `uf_fin_selling_exp_ratio` | −0.0192 / −0.118 | −0.0289 / −0.201 | **+0.0042** / 0.027 | ❌ 符号翻转 |

**门槛**：三段 IC 同号为正 且 holdout |IC| ≥ 0.02 → **0/4 通过**。

## 2. 判定

- 本批 4 条**全部不入面板**（按预注册失败即停）。
- `uf_fin_current_ratio` 三段同为负（−0.024/−0.007/−0.015）但 |IC| 都 < 0.02 → 即使取反也达不到幅度门槛。
- 其余 3 条三段符号不一致 → 无稳定方向。

## 3. 累计（D1 选项 A，GAP-T2 财务字段）

| 批 | 因子 | 结果 |
|---|---|---|
| R91 | `uf_fin_ocf_ratio` | ✅ 过门槛（+0.0230 / +0.0147 / +0.0564） |
| R91 | `uf_fin_accrual` | ⚠️ 三段同号但为负（−0.0321 / −0.0142 / −0.0400） |
| R91 | `uf_fin_roa` | ❌ train 为负 |
| R92 | current_ratio / asset_turnover / capex_ratio / selling_exp_ratio | ❌ 0/4 |

**过门槛：1 条（`uf_fin_ocf_ratio`）**。未写面板、未改 registry、未跑策略层。
