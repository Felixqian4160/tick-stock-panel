# PREREG R80 —— 价值 / 红利 / 市值 5 因子进面板（Tushare daily_basic）

- 编号：R80 ｜ 日期：2026-12-30 ｜ 状态：**预注册（跑前写）**
- 数据源：本地 `data/research/r35_daily_basic/year=2019..2026.parquet`（R35 已抓，Tushare
  `daily_basic`，字段 pe_ttm/pb/ps_ttm/dv_ratio/dv_ttm/circ_mv；**覆盖仅 2019 起**）
- 起因：《量化因子 12 类全景图》对照（`FACTOR_PANORAMA_COVERAGE.md`）指出 价值只有 2 条、
  红利 0 条、市值 3 条 —— 三类极薄/空白。

## 0. 五个新因子（定义写死，不进参数搜索）

| id | 定义 | 方向 |
|---|---|---|
| `uf_val_ep` | 1 / pe_ttm（pe_ttm ≤ 0 → null） | 越大越便宜 |
| `uf_val_bp` | 1 / pb（pb ≤ 0 → null） | 越大越便宜 |
| `uf_val_sp` | 1 / ps_ttm（ps_ttm ≤ 0 → null） | 越大越便宜 |
| `uf_val_dy` | dv_ratio（股息率，% ） | 越大越分红 |
| `uf_val_size` | ln(circ_mv)（流通市值，万元） | 越大越大盘 |

## 1. 评估口径（与 `r31_eval_dataset.py` 的 tsp.factor_eval.v1 一致）

- fwd = close[t+20]/close[t]−1；逐日横截面 **spearman** IC，最少 30 只
- 窗口：train_2020_2024 / oos_2025_2026 / holdout_2026
- ICIR = mean(IC)/std(IC)（日度 IC 序列）
- 单变量、不中性化、不分组加权（与本库既有 eval 同口径）

## 2. 判定（跑前写死）

- **进面板**：三窗口 IC **同号** 且 |IC_mean| ≥ 0.02 且 holdout_2026 IC 与 OOS 同号
- 否则记路径级失败，不入面板（数据留着）
- 5 个因子同时检验 → BH-FDR(q=0.10)

## 3. 已测结果（跑完回填）

见 `out/r80_value_factors.json`：ep / bp / sp / dy 四个三窗口全正，
dy 最强（holdout IC 0.152 / IR 0.509）；size 两窗口近零/为负 → 不入面板。

## 4. 写盘纪律

- 只**追加列**，已有 546 列逐位不变（写盘后校验：原列 hash 不变才保留）
- 2010–2018 无 daily_basic → 新列为 null（列集合 17 年仍一致，满足 `_schema_gate`）
- 备份目录 `.backups/r80_value_cols/`
- 字典：5 条定义写入 `registry/factor_definitions.json` 后跑 `rebuild_dict_chain.sh`
