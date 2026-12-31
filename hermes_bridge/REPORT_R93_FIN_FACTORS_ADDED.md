# R93 —— D1 选项 A：2 个财务因子写入面板（uf_fin_ocf_ratio / uf_fin_accrual_inv）

> 用户 2026-12-31「接受」三点：① 接受 ocf_ratio 用 cash_flow/income 现算口径；② 写面板；
> ③ accrual 取反后写面板。
> 脚本 `scripts/r93_append_fin_columns.py`、`scripts/r93_register_fin_factors.py` ｜ 备份 `.backups/r93_fin_cols/`

## 1. 改动

| 项 | 之前 | 现在 |
|---|---:|---:|
| 面板列（factor_values） | 550 | **552** |
| registry 因子定义 | 766 | **768** |
| eval_v1 行 | 2298 | **2304**（768×3） |
| schema golden | fv=550 | **fv=552** |

新增 2 列（17 年列集合一致，`data_structure_contract --check` PASS）：
- `uf_fin_ocf_ratio` = `net_operating_cash_flow / revenue`（revenue>0）
- `uf_fin_accrual_inv` = `-(net_income - net_operating_cash_flow) / total_assets`（取反，越大越好）

PIT：`announce_date` 之后 T+1 生效；每交易日取已生效的最新报告期；4 张表生效日取最晚（保守）。

## 2. 守卫

- 原 550 列逐位不变（17 年写盘后读回 hash 校验 `原列不变=True`）
- 新列非空率 ~98%（2025：190,684/194,097）
- 备份 `.backups/r93_fin_cols/`
- 未删 alias、未复活 uf_val_size、未接 cron、未改 TSP 核心框架

## 3. eval_v1（重跑后）

| 因子 | train IC/IR | oos IC/IR | holdout IC/IR |
|---|---|---|---|
| `uf_fin_ocf_ratio` | 0.0206 / 0.252 | 0.0237 / 0.232 | 0.0564 / 0.618 |
| `uf_fin_accrual_inv` | 0.0347 / 0.443 | 0.0184 / 0.229 | 0.0403 / 0.436 |

（与 R91 独立评估一致：ocf_ratio +0.0230/+0.0147/+0.0564；accrual 取反后 +0.0321/+0.0142/+0.0400）

## 4. 复现链

`r93_append_fin_columns.py` → `r93_register_fin_factors.py` → `r31_eval_dataset.py` → `r28_factor_oos_stats.py` → `r32_dict_eval_merge.py` → `rebuild_dict_chain.sh` → `data_structure_contract.py --golden 2025` → `wiki_build.py`

## 5. 未做

- 未跑策略层（单因子 IC 正 ≠ 策略有效）
- 未跑 C00 harness 组合测试
