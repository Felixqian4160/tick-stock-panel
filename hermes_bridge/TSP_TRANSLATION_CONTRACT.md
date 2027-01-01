# TSP_TRANSLATION_CONTRACT — TSP 翻译层语义契约与字段映射（R90 Step2，只读盘点）

> 单一真相源：`registry/field_definitions.json`（24 表 / 1409 字段）+ `registry/factor_definitions.json`（766 定义）
> 字段级映射表：`FIELD_MAPPING.csv`（1409 行）

## 1. 源字段 → TSP 语义字段映射规则

| 规则 | 内容 | 证据 |
|---|---|---|
| 命名 | 源站列一律不覆盖：`trade_date` 保留 + 新增 `date`；`vol` 保留 + `volume`（股）；`amount` 单位元 | `field_contract.py` |
| 单位 | volume=股、amount=元、turnover_rate=百分比(5.0=5%)、symbol=CODE.EXCH | `backend/app/field_contract.py` |
| 复权 | `adj_factor/ex_factor` 除权日归一 → `close = raw_close × ex_factor`；`raw_close` 保存未复权实际价 | `data/adj_factor/` + factor_values |
| 频率 | 1d（`kline_daily` 等）→ `yearly` → `factor_values` | L1→L2→L3→L4 分层 |
| 窗口 | 因子 `lookback` 写在 `custom_factors/*.json` 的公式文本里；暖机 1 年（`_build_factor_values` 只拼 year-1） | `factor_values_build.py` |
| PIT 对齐 | `financials_*` 按 `announce_date` 因果对齐；`namechange` 用 start/end 时间轴；行情表按 T 日收盘可得 | `announce_date` / `st_history.parquet` |
| 可用因子 | 766 定义（753 effective + 13 alias）、550 面板列、17 年（2010–2026） | registry |

## 2. 因子定义与面板列

| 项 | 数 | 口径 / 证据 |
|---|---:|---|
| 因子定义 | **766** | `registry/factor_definitions.json`（`len(factors)`） |
| 面板列 | **550** | `registry/field_definitions.json` → `tables.factor_values.columns` |
| effective | **753** | 766 − 13 alias（`factor_api.list_effective_factors`） |
| alias | **13** | 见 §3 |
| eval_v1 | **2298 行** | `out/factor_eval_v1.parquet` = 766 × 3 窗口（train_2020_2024 / oos_2025_2026 / holdout_2026） |
| 新增（R80） | 4 | `uf_val_ep` `uf_val_bp` `uf_val_sp` `uf_val_dy`（三窗口 IC 全正） |
| 撤列（R80） | 1 | `uf_val_size`（IC 未过门槛 → 按预注册撤列，**不复活**） |
| 情绪类 | 0 条 | **分类误判**（`std_amplitude` 等已在库）→ **R84 自更正** |

## 3. 13 条 alias（逐条可追溯，`out/r85_alias_audit.json`）

| alias | → canonical | 面板列还在 | 恢复 |
|---|---|:---:|---|
| `uf_acad_l_size3` | `uf_acad_l_size` | 是 | 可 |
| `uf_acad_p_season` | `uf_gtja_041` | 是 | 可 |
| `uf_gith_mom12m_jt` | `uf_acad_p_m11` | 是 | 可 |
| `uf_rank_r1_170` | `uf_csr_close` | 是 | 可 |
| `uf_alpha101_068` | `uf_gtja_041` | 是 | 可 |
| `uf_alpha101_086` | `uf_gtja_041` | 是 | 可 |
| `tv_exp_ao` | `tv_c_ao` | 否 | 可 |
| `tv_exp_cmo` | `tv_c_cmo` | 否 | 可 |
| `tv_exp_coppock` | `tv_c_coppock` | 否 | 可 |
| `tv_exp_demarker` | `tv_c_demarker` | 否 | 可 |
| `tv_exp_kri` | `tv_c_kairi` | 否 | 可 |
| `tv_exp_dema` | `tv_c_dema` | 否 | 可 |
| `tv_exp_lwma` | `tv_c_lwma` | 否 | 可 |

- 依据：R16 值级审计 `|ρ| ≥ 0.99999` 数值重复 → 合并为 alias（`audit_status=值级审计`）。
- **6 条 `uf_*` alias 的面板列保持不动**（本轮不改 schema、不删 alias）。
- 7 条 `tv_exp_*` 不在面板（tv 类不入面板）。
- `uf_val_size` **已撤列**，本轮不复活。

## 4. 翻译层契约（输入源表/字段 → 输出因子/面板列）

| 契约 | 内容 | 证据 |
|---|---|---|
| 输入 | 源表 = `kline_daily`(+`adj_factor`) / `yearly` / `financials_*` / `factor_values_mid` / ext_data | §1 表 |
| 输出 | `factor_values/{year}.parquet`（17 年，550 列，Date 类型） | `_schema_gate()` |
| 算分口径 | IC = 横截面 rank 后的 Pearson，fwd = close[t+20]/close[t]−1 | `tsp.factor_eval.v1` rev1.1 |
| 三窗口 | train_2020_2024（1212 日） / oos_2025_2026（479 日） / holdout_2026（236 日） | `out/factor_eval_v1.parquet` |
| holdout 口径 | 2026 全年锁定，仅评估一次，不得回改参数 | `OUTPUT_SCHEMA_V1.json` |
| 记账 | IC/RankIC/分组收益/t 值（NW lag=20）/27 列 | eval_v1 |

## 5. 翻译层缺口（详见 GAP_REGISTER.md）

| 缺口 | 描述 | 证据 | 优先级 |
|---|---|---|---:|
| GAP-T1 | `kline_daily_enriched` / `kline_daily_raw` 未进因子面板（enriched 15 列 / raw 11 列） | `step1_stats` 表清单 | P2 |
| GAP-T2 | 财务五表 16+11+9+16+4 列里只有 7 个进入面板（ep/bp/sp/dy + 已有 roe/gross_margin 等） | `FACTOR_PANORAMA_COVERAGE` | P1 |
| GAP-T3 | `factor_values` 的 `missing_semantics` 是「NaN=暖机不足」；暖机只有 1 年 → 长回看因子首段缺 | `PIT_AUDIT_R16B.md` / memory | P1 |
| GAP-T4 | alias 物理列 6 条仍在面板（与 canonical 数值等价） | `r85_alias_audit.json` | P2 |
| GAP-T5 | `uf_val_*` 4 因子只有 2019–2026 有源（`r35_daily_basic`），2010–2018 为 NaN | R80 报告 + 源覆盖 | P1 |
| GAP-T6 | 行业字段不在面板（r42_sw_l1 无退出历史）→ 行业中性化不可做 | `r42_sw_l1` out_date 全空 | P2 |
