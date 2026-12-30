# R80 —— 价值 / 红利 / 市值 5 因子进面板（Tushare daily_basic）

> 预注册 `PREREG_R80_VALUE_FACTORS.md`（跑前写）｜脚本 `r80_value_factors.py`、`r80_append_value_columns.py`、
> `r80_register_value_factors.py`｜数据源 `data/research/r35_daily_basic`（2019–2026，Tushare daily_basic）

## 1. 结果（tsp.factor_eval.v1 口径，逐日横截面 spearman IC，≥30 只，三窗口）

| 因子 | 定义 | train_2020_2024 IC / IR | oos_2025_2026 IC / IR | holdout_2026 IC / IR | 判定 |
|---|---|---|---|---|---|
| `uf_val_dy` | dv_ratio（股息率 %） | +0.0574 / +0.323 | +0.0678 / +0.244 | **+0.1519 / +0.508** | ✅ 进面板 |
| `uf_val_ep` | 1/pe_ttm | +0.0315 / +0.146 | +0.0766 / +0.297 | **+0.1307 / +0.488** | ✅ 进面板 |
| `uf_val_bp` | 1/pb | +0.0610 / +0.257 | +0.0529 / +0.210 | **+0.0994 / +0.357** | ✅ 进面板 |
| `uf_val_sp` | 1/ps_ttm | +0.0358 / +0.191 | +0.0354 / +0.191 | +0.0545 / +0.254 | ✅ 进面板 |
| `uf_val_size` | ln(circ_mv) | −0.0031 / −0.020 | −0.0226 / −0.211 | −0.0112 / −0.096 | ❌ 未过门槛 → **已按预注册撤列**（`r80_drop_size_column.py`） |

**四个价值/红利因子三窗口 IC 全正**——这是我们库里极少数在 train / OOS / holdout 三段都同号为正的因子
（对比：技术类因子大量为负或 sign 翻转）。股息率最强：holdout IC 0.152 / IR 0.508 / 正比例 66.5%。

## 2. 做了什么

1. `r80_value_factors.py`：用本地 r35_daily_basic 算 ep/bp/sp/dy/size，按 eval_v1 口径出 `out/r80_value_factors.json`。
2. `r80_append_value_columns.py`：把 5 列追加进 `data/factor_values/{year}.parquet`（2010–2018 填 null），
   写前备份到 `.backups/r80_value_cols/`，写后读回校验原 546 列 hash 不变。
3. `r80_register_value_factors.py`：5 条定义进 `registry/factor_definitions.json`（762 → 767），
   随后按预注册把未过门槛的 `uf_val_size` 撤掉（`r80_drop_size_column.py`）→ **766**。
4. 重跑 `r31_eval_dataset.py`（766 因子）→ `r28_factor_oos_stats.py` → `r32_dict_eval_merge.py` → `rebuild_dict_chain.sh`。
5. 列数 **546 → 550**（5 列写入、size 撤列后 550）；17 年列集合一致（`_schema_gate` 通过）。

## 3. 踩坑（已修，留记录）

- **`date` 列被 cast 成 String**：追加脚本为了 join 把 `date` cast 成 Utf8 并写回，
  导致 `r28_factor_oos_stats.py` 报 `'str' object has no attribute 'year'`。
  已回滚类型（17 年全部还原 Date，原列 hash 校验通过）+ 脚本改为 join 后还原。
- 新增列后 3 条测试报红（字典未登记 / schema 基准未更新 / wiki 未索引）→ 按链重跑后全绿。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r80_value_factors.py
../backend/.venv/bin/python scripts/r80_append_value_columns.py     # 幂等
../backend/.venv/bin/python scripts/r80_register_value_factors.py
../backend/.venv/bin/python scripts/r31_eval_dataset.py
../backend/.venv/bin/python scripts/r28_factor_oos_stats.py
../backend/.venv/bin/python scripts/r32_dict_eval_merge.py
bash scripts/rebuild_dict_chain.sh
```

## 5. 下一步

- 单因子 IC 不等于策略：下一步是把 4 个价值因子与现有 ICW 复合分做**正交/组合检验**（多因子组合会不会提升 Calmar），
  这才是 10× 目标相关的一步；本轮只完成「进面板 + 评估」。
- 情绪 / 另类仍空白（无免费数据源）。
