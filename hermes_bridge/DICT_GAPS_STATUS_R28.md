# 字典缺口收口状态（R28-D）

对照 `DICT_AUDIT_R28.md` 的 16 条缺口（A1–A8 / B1–B13），逐条给状态与证据。
本文件只写**已实测**的结果；未做或未验证的明确标出来。

## 一、结构性缺失（A）

| # | 缺口 | 状态 | 落地方式与证据 |
|---|---|---|---|
| A1 | 频率 | ✅ 完成 | 字段字典每表 `frequency`（`_frequency_of` 规则化，未登记的表直接抛异常）；因子字典每条 `frequency="1d"` |
| A2 | 时区 | ✅ 完成 | 字段字典顶层 `timezone="Asia/Shanghai"`；`quote_ts` 列级 `epoch_unit="ms"` + `timezone` |
| A3 | 去重键 | ✅ 完成 | 每表 `dedup_key`；测试对真实 parquet 断言 `unique().height == height` |
| A4 | 样本外表现 | ✅ 完成 | `scripts/r28_factor_oos_stats.py` → `out/factor_oos_stats.parquet`（1611 行 / 537 因子 × 3 窗口），按 `panel_column` 绑定；无统计的写 `oos=null` |
| A5 | 条目级 schema | ✅ 完成 | `schema="tsp.factor.v2"` + `panel_table` + `panel_column`（544/762 命中） |
| A6 | 复权口径 | ✅ 完成 | 每条 `adjust_basis="前复权（close = raw_close × ex_factor）"` |
| A7 | 数据依赖 | ✅ 完成 | 字段字典 520 个派生列补 `inputs`（公式引用列，排除 self-ref 与 base 的 pointer 写法） |
| A8 | 来源 | ✅ 完成 | 每表 `source={vendor,dataset,...}`，vendor 读 `data/user_data/preferences.json`（daily=tushare / adj=fuyao / financials=tushare），不写死 |

## 二、数据缺失 / 值错误（B）

| # | 问题 | 状态 | 证据 |
|---|---|---|---|
| B1 | `turnover_rate` 公式歧义 | ✅ 完成 | 公式改为 `volume(股) / float_shares(股) * 100（由 financials_shares 万股×1e4 按 announce_date 因果对齐）`；**生产代码本来是对的**，错的是字典文字 |
| B2 | `change_pct` 单位 | ✅ 完成 | 改「比例」；实测 `≡ close/prev_close−1`，最大差 0.0 |
| B3 | `amplitude` 单位 | ✅ 完成 | 改「比例」；实测 `≡ (high−low)/prev_close`，最大差 0.0 |
| B4 | `financials_shares.float_shares` 单位 | ✅ 完成 | 改「万股」+ 按表覆盖；实测 600519：125008.1601（万股）vs instruments 1250081601.0（股），差 1e4 |
| B5 | 因子定义占位 | ✅ 完成 | 196 条改模板化定义 + `definition_quality="auto_from_formula"`（manual 566 / auto 196） |
| B6 | `data_source` 空 | ✅ 完成 | `_cols_used` 支持 DSL 裸列名；**209 → 15**。剩 15 条全部 `col_ref_ok=False`（引用了面板不存在的 `uf_mid_*`），是真缺口不是解析漏抓 |
| B7 | 验证状态无区分度 | ✅ 完成 | 三档 + `evidence`：值级审计 329 / 静态审计 225 / 未审计 208（762 全「已审计」→ 有区分度） |
| B8 | `version` 语义混用 | ✅ 完成 | 拆 `schema_version="r16b.1"` 与 `factor_version` |
| B9 | `quote_ts` 全空 | ✅ 完成 | `scripts/r28_null_rate.py` 逐字段实测空值率 → `out/field_null_rate.json`；全空列标 `已审计（全空列，不可用）`，**字段不删**（用户禁止删字段）。实测 8 个全空字段 |
| B10 | 财务披露日近似 | ✅ 完成 | 实测 `announce==period_end` 比例：只有 `financials_shares` 为 1.0 → 标 `period_end(近似，非真实披露日)`；其余 4 张表标 `announce_date(真实披露日)` |
| B11 | tv 因子无面板列 | ✅ 完成 | 218 条 `in_panel=false` + `panel_column=null`；测试锁死「tv 不得命中面板列」 |
| B12 | 公式等价漏检 tv | ✅ 完成 | 等价清单改为从 `r19_fixed.json` 派生并带 `max_abs_diff`（8 条），不再手写口号 |
| B13 | 面板列名与 id 不一致 | ✅ 完成 | `panel_column` 显式键；测试反向校验「字典声称的面板列必须真在面板 schema 里」 |

## 三、本轮新发现（审计原报告未覆盖）

1. **15 条因子引用了面板不存在的列**（`uf_mid_*` 全部不存在，`factor_values_mid` 的前缀是 `mid_*`）：
   `uf_gtja_001/005/055/064/069/090/137/154/163/166/172/181/186/190`、`uf_alph_alpha005_v2`、`uf_alph_alpha052_v2` 等。
   → 这些因子在当前面板下**算不出来**，字典已标 `col_ref_ok=False` + `data_source=[]`。
2. **`r16_factor_audit.py` 只查 `ctx.col("..")` 形式的列引用**，漏掉裸列名写法：`col_ref_missing` 由 25 条 / 10 因子 → **80 条 / 24 因子**。同时去掉 `[:50]` 截断（截断会让字典漏判 10 个因子）。
3. **`financials_metrics.operating_cash_to_revenue` 100% 全空**（此前未记录）。
4. **`uf_gith_resmom_6m` / `uf_idio20` 在面板里 100% NaN**（polars 的 `drop_nulls` 不掉 NaN，容易被误判成有数据）。

## 四、仍未做（明确标注）

| 项 | 原因 |
|---|---|
| `audit_status` 接入 commit/date 证据 | 需要稳定的 commit 语义（当前 165 个文件曾长期未提交），暂只记 `audit_round` |
| 因子字典里逐条 `source.vendor` 的细分 | 只做到表级；因子级依赖 `data_source` 列的来源，未逐条展开 |
| 查重的 IC / 收益 / 换手三维 | 审计子代理已算出（IC≥0.95 有 5004 对、IC 并查集 529→271 簇），但**未并入字典产物**，只在 `DICT_AUDIT_R28.md` 里 |

## 五、复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel
backend/.venv/bin/python hermes_bridge/scripts/r28_null_rate.py        # B9 空值率
backend/.venv/bin/python hermes_bridge/scripts/r28_factor_oos_stats.py # A4 OOS 统计
bash hermes_bridge/scripts/rebuild_dict_chain.sh                        # 7 步字典链
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python -m pytest hermes_bridge/tests -q
```

当前：**1273 passed / 4 skipped / 0 failed**；字典 762 条 / 806 字段。
