# DICT_AUDIT_R28 — 字典 12 项字段合规审计（因子字典 / 数据字段字典）

> 审计对象：`hermes_bridge/FACTOR_DICTIONARY.md` + `out/r16_factor_dictionary.json`（762 条：uf 434 / tv 218 / base 110）、
> `hermes_bridge/DATA_FIELD_DICTIONARY.md` + `out/r16_field_dictionary.json`（19 表 / 806 字段）。
> 真相源：`registry/factor_definitions.json`、`registry/field_definitions.json`（由 `scripts/r16_dictionary.py`、`scripts/r16_field_dictionary.py` codegen）。
> 实测环境：`backend/.venv/bin/python` + polars；数据 `data/factor_values/2019-2026.parquet`（每日约 800 只 PIT 宇宙，全年 193,489 行）、`data/financials/*`、`data/adj_factor/all.parquet`。
> 本文件只读审计，未修改任何既有代码/文档/数据。

## 结论摘要

用户列出的「12 项」实际枚举了 **13 个键**（schema、定义、公式、数据依赖、频率、时区、复权、PIT 可得性、来源、版本、去重键、验证状态、样本外表现），本审计按 13 个键逐条核对。

| 判定 | 因子字典（762） | 数据字段字典（806） |
|---|---|---|
| 完全覆盖 | 3 项：定义（形式）、公式、版本 | 4 项：schema（表+dtype）、定义、复权、验证状态 |
| 部分覆盖 | 5 项：schema（仅文件级）、数据依赖、PIT、来源、验证状态 | 4 项：公式、PIT、来源、版本 |
| 结构性缺失 | 5 项：频率、时区、复权、去重键、样本外表现 | 4 项：数据依赖、频率、时区、去重键 |
| 不适用 | — | 1 项：样本外表现（数据字段无此语义） |

一句话结论：**两个字典都停在「可读的字段说明」层，没有到「可复算、可去重、可评估」层。**
13 个键里 9 个在两个字典上都缺或只有布尔占位；`audit_status` 在因子字典里 762/762 全写「已审计」，等于验证状态没有区分度。
另有 4 处**实测与字典不一致**的单位/公式错误（见「抽样验证」），其中 `turnover_rate` 的公式错 10⁴ 倍。

---

## 覆盖矩阵

口径：`键存在率` = 条目里是否有该键；`有效值率` = 键存在且值非空、非占位、非恒定废话。
因子字典条目 762，数据字段字典条目 806。

| # | 目标字段 | 因子字典（762 条） | 数据字段字典（806 条） | 判定 |
|---|---|---|---|---|
| 1 | schema | ✗ 条目级 0%；仅文件级 `schema=hermes_bridge.factor_definitions.v1` | ◐ 100% 有 `table`+`dtype`，但无版本化 schema 名（`version` 语义混用，见 #10） | 部分 |
| 2 | 定义 definition | ◐ 键 100%；**有效 68.9%**（525/762）——196 条「自定义 因子（无描述）」+41 条「从 factorlib 等价移植」 | ✓ 键 100%；有效 99.5%（4 条 `未登记`） | 部分 |
| 3 | 公式 formula | ✓ 100%（762/762，无空值） | ◐ 66.4%（535/806 有 `formula_if_derived`；其余 271 条是源列，空值合理但未声明「源列」） | 部分 |
| 4 | 数据依赖 data_source | ◐ 72.6%（553/762）；**209 条 uf 为空** | ✗ 0%——无 `inputs` 键，依赖只隐含在公式文本里 | 部分 |
| 5 | 频率 frequency | ✗ 0%（全部隐含日频，无键） | ✗ 0%（日频/季频/事件频混杂，无键） | **结构性缺失** |
| 6 | 时区 timezone | ✗ 0% | ✗ 0%（`quote_ts` 只写 epoch，未写时区） | **结构性缺失** |
| 7 | 复权 adjust_basis | ✗ 条目级 0%；全表隐含「前复权」（实测已确认，见抽样 #3） | ✓ 100%（806/806，取值含 `复权价/未复权/-/源站累积因子`） | 部分 |
| 8 | PIT 可得性 | ◐ `causal` 布尔 100%，但 762/762 恒为 `true`，无生效时点/滞后/财务披露规则 | ◐ `causal`+`missing_semantics`；财务 T+1 规则只写在因子字典的 `pb_latest` 里，字段字典未登记 | 部分 |
| 9 | 来源 source | ◐ `implementation` 100%（本地代码路径）+ `tv_origin` 28.6%（218）；**无上游 vendor/dataset/URL** | ◐ `source_layer` 100%（仅 L0/L1/L2 层号，非数据来源） | 部分 |
| 10 | 版本 version | ✓ 100%（取值 1/2/3/4，语义=公式版本） | ◐ 键 100%，但 **529/806 填的是因子公式版本 1-4**，与 `r16b.1`（表 schema 版本）混在同一键 | 部分 |
| 11 | 去重键 dedup_key | ✗ 0%（`id` 唯一但不是行级去重键） | ✗ 0%（只有 4 张财务表在 `missing_semantics` 文字里提到「按 (symbol, period_end, announce_date) 去重」） | **结构性缺失** |
| 12 | 验证状态 audit_status | ◐ 键 100%，但 **762/762 全为「已审计」**，无「未审计/值级审计」态，无证据引用 | ✓ 100%（已审计 697 / 已审计(重构拆分) 99 / 未登记 4 / 有已知缺口 4 / 已审计(空列) 2） | 部分 |
| 13 | 样本外表现 OOS | ✗ 0%（OOS 只以整策略口径散落在 `REPORT_R*.md`，无 per-factor 记录） | N/A（数据字段无 OOS 语义） | **结构性缺失** |

补充矩阵信息：

| 维度 | 数字 |
|---|---|
| 字典条目 vs 面板列 | 762 条目中 544 条能在 `factor_values` 找到列（uf 434 + base 110）；**218 条 tv_\* 全部无面板列**，其 IC/OOS 无法计算 |
| base 因子命名桥接 | 面板列名是 `amihud_20d`，字典 id 是 `std_amihud_20d`；靠 `aliases` 映射，109/110 命中，缺 `panel_column` 显式键 |
| lookback 有值率 | 因子 198/762（26.0%）；字段 202/806（25.1%）——大量 0 表示「无回看」而非「未知」 |
| 数据依赖聚集度 | 762 条里 434 条只落在 16 个依赖集合上；最大集合 `{open,high,low,close,volume}` 含 **220** 个因子 |
| 空列 | `quote_ts` 在 `factor_values/yearly/kline_daily/kline_daily_enriched` 2023 年实测 **100% 为 null**（193,489/193,489），字典已标「有已知缺口」，但 4 个表都挂着该列 |

---

## 抽样验证

方法：2023 全年 `factor_values`（193,489 行 / 241 个交易日 / 每日约 800 只），PIT 财务快照按 `period_end<=d AND announce_date<d`（T+1）取最新一期。全部用 `backend/.venv/bin/python` + polars 实算。

| # | 字段 | 字典声明 | 实测 | 结论 |
|---|---|---|---|---|
| 1 | `uf_acad_v_bm` | `1/pb_latest` | n=193,353，`max\|v_bm − 1/pb_latest\| = 0.0`，违反 0 条 | ✅ 一致 |
| 2 | `turnover_rate` | `volume*100/float_shares`，单位 % | 按字典公式：中位相对误差 **9999.0**，799/799、800/800、800/800 全违反；改用 `volume/(float_shares*1e4)*100`：**0 违反**（例 600801.SH：volume 5,862,232，float_shares 136,187.99，turnover 0.4305% → 隐含股本 1,361,879,855 股） | ❌ **公式缺 ×10⁴：`financials_shares.float_shares` 实际单位是万股** |
| 3 | `close` vs `raw_close` | 复权价（raw × ex_factor） | `close/raw_close/adj_factor` 逐 symbol 恒定，CV 中位 **7.4e-17**，最大 3.2e-16；join `adj_factor` 缺 0 行 | ✅ 复权实现与字典一致 |
| 4 | `volume` / `amount` | 股 / 元 | `amount/volume` 落在 `[raw_low*0.99, raw_high*1.01]` 内 **193,489/193,489**；中位 `avgpx/raw_close=1.0005` | ✅ 单位正确（且证明 `amount` 是未复权成交额口径） |
| 5 | `uf_acad_l_size` | `log(amount*100/turnover_rate)` | n=193,489，`max\|diff\| = 0.0`；000001.SZ：amount 2.97e9 / turnover 1.1307 → circ_cap 2.628e11，factor 26.2947 = 复算值 | ✅ 一致 |
| 6 | `uf_acad_l_turnm` | `log(rolling_mean(amount/circ_cap,21))` | n=176,485，`max\|diff\| = 8.9e-16` | ✅ 一致 |
| 7 | `change_pct` | 单位「%」，定义「涨跌幅%」 | 实测 `0.004472`（=0.447%），与 `close/prev_close−1` **完全相等**（max diff 0.0，corr 1.0）；与 ×100 版本差 0.96 | ❌ **实际单位是比例，不是 %** |
| 8 | `amplitude` | 单位「%」，定义「振幅%」 | 实测 `0.014311`，与 `(high−low)/prev_close` **完全相等**（max diff 0.0，违反 0 条）；与 ×100 版本中位差 2.29 | ❌ **实际单位是比例，不是 %** |
| 9 | `mkt_ret_1d` | `mean(close over date)/shift(1)−1` | 241 个交易日，`max\|diff\| = 0.0`，corr 1.0 | ✅ 一致 |
| 10 | `pb_latest` / `roe_latest` | 收盘价/最新已公告 BPS，**公告日次日生效** | `pb_latest == raw_close/bps` 中位相对误差 **0.0**（用 `close` 则中位 6.4%、685/798 违反 → 证明 PB 用未复权价）；`roe_latest == roe` 中位误差 0.0；PIT 规则：`announce<date` 违反 **0**，`announce<=date` 违反 108–243 → **确认 T+1 生效** | ✅ 一致（但字典没写「用 raw_close」） |

附加实测（数据缺失类，不是定义错）：

- `quote_ts`：2023 年 4 张表全空（100% null）。
- `financials_shares.announce_date`：**299,764/299,764 行等于 `period_end`**，即没有真实公告日，PIT 对齐是近似（用报告期代替披露日）。
- `instruments.float_shares` 单位是「股」（3.66e8），与 `financials_shares` 的「万股」不同名同义不同单位 —— 字典两处都写「股」，其中一处错。
- `turnover_rate` 用 PIT 股本而非 `instruments` 快照：与当前快照中位差 1.8%（452/799 超 1%），说明历史股本确有变动，PIT 路径是对的。

---

## 查重五维

现有实现盘点（代码层）：

| 维度 | 现有实现 | 位置 | 覆盖范围 |
|---|---|---|---|
| 1 公式等价 | 有（文本归一化 + 数值秩相关） | `scripts/r16_factor_audit.py` → `duplicates.textual_formula_dups`、`numeric_gt_0.999` | 仅 uf 433 |
| 2 数据依赖相同 | **无**（`data_source` 只被写进字典，没有任何按依赖分组/查重的代码） | — | — |
| 3 IC 相关性 | **无**（`lookahead_ic_screen` 只算单因子 IC 均值，不建相关矩阵） | — | — |
| 4 收益相关性 | **无**（`redundancy_pairs` 用的是逐日截面**秩相关**，不是收益相关） | `r16_factor_audit.py:96-108` | uf 433 |
| 5 换手相关性 | **无** | — | — |

本次实测（2019-01-02 → 2026-12-16，每 10 个交易日取 1 日，共 **199 个采样日**，529 个因子列；20 日前瞻收益；RankIC / 十分位多空 / 日间秩自相关换手）：

| 维度 | 口径 | ≥0.95 对数 | 涉及因子 | ≥0.90 对数 |
|---|---|---:|---:|---:|
| 1 公式等价（文本） | 归一化公式字符串完全相同 | 5 对 / 5 簇 | 10 | — |
| 2 数据依赖相同 | `data_source` 集合完全相同 | 31,420 对 | 434 | — |
| 3 IC 相关 | 199 个采样日的 20 日 RankIC 序列 Pearson | **5,004** | 301 | 6,036 |
| 4 收益相关 | 十分位多空 20 日收益序列 Pearson | **3,856** | 261 | 5,630 |
| 5 换手相关 | `1 − Spearman(rank_t, rank_{t−1})` 序列 Pearson | **124** | 135 | 253 |

关键读数：

- **IC 与收益同时 ≥0.95：3,841 对**；三维（IC+收益+换手）同时 ≥0.95：**114 对 / 121 个因子**。这 114 对是「真正同质」的最小集合，应合并为 alias 或直接下线。
- IC≥0.95 的并查集：529 个因子塌缩为 **271 个簇**，最大簇 **99 个**（`ma5…ma60`、`ema5…ema60`、`uf_csr_open/close/high/low`、`uf_gtja_012/054/093`、`uf_talib_avgprice` 等）、次大簇 **68 个**（`macd_dif/dea`、`rsi_6/14/24`、`uf_csr_stochk`、`uf_gith_winner_ratio` 等）。也就是说**名义 529 个因子，独立信息量约 271 个**。
- 换手维度只有 124 对超阈值（vs IC 的 5,004 对）—— 说明**只看 IC 会严重过度合并**，五维必须联合判定，不能任一维超阈值就删。
- 现有 `redundancy_pairs`（值层面秩相关）有 3,880 对 ≥0.8、2,380 对 ≥0.95、1,714 对 ≥0.99，但这是**同一日的截面值相关**，会把「同族不同窗口」（ma5/ma20）误判为重复；不能替代 IC/收益维度。
- 公式等价维度只抓 5 簇（`tv_pmo~tv_exp_pmo`、`tv_smi~tv_exp_smi`、`tv_c_coppock~tv_exp_coppock`、`tv_c_demarker~tv_exp_demarker`、`tv_c_kairi~tv_exp_kri`），且**都没进 `duplicates_as_alias`**；`r16_factor_audit` 报 `textual_formula_dups=[]` 是因为它只扫 uf，tv 的 exp_ 系列漏了。
- 数据依赖维度若单独使用会给出 31,420 对「重复」（220 个因子都用 OHLCV），无区分度；正确用法是**在公式族内**做二次筛选。

推荐判定式（可自动化的最小规则）：

```
duplicate(a,b) := same_data_deps(a,b)
                  AND (textual_formula_equal(a,b) OR |IC_corr|>=0.95)
                  AND |LS_corr|>=0.95
                  AND |turnover_corr|>=0.90
```

按此式在本次数据上命中 **114 对**，与「公式等价 5 对」相比多出 109 对真正的重复（如 `change_pct ~ uf_csr_returns`、`uf_acad_l_size ~ uf_acad_l_size3`、`uf_alpha101_028 ~ uf_gtja_191`、`uf_talib_var ~ uf_zb_std20`，三者 IC/收益/换手全为 1.000）。

---

## 缺口清单

按「结构性缺失（字典结构里没有这个键）」与「数据缺失（键在但值为空/占位/错）」分开，每条给具体字段名与可自动化方式。P0=不补就无法做去重/评估，P1=影响可用性，P2=整洁性。

### A. 结构性缺失（结构里根本没有这个键）

| # | 缺口 | 落在哪 | 补什么（字段名） | 自动化方式 | 优先级 |
|---|---|---|---|---|---|
| A1 | 频率 | 两字典 | 因子：`frequency:"1d"`；字段：表级 `frequency`（`1d`/`1q`/`event`） | `scripts/r16_field_dictionary.py` 的 CORE 表元数据加常量（kline\*/yearly/factor\*=1d，financials=1q+event，ext_data=1d）；`scripts/r16_dictionary.py` 对 762 条统一写 `1d`，tv 若为周线口径单独标 | P0 |
| A2 | 时区 | 两字典 | 全局 `timezone:"Asia/Shanghai"`；`quote_ts` 增 `epoch_unit:"ms", tz:"CST"` | 生成器顶部加常量，写入 JSON 顶层与每条 field；测试断言 806 条全覆盖 | P0 |
| A3 | 去重键 | 字段字典 | 表级 `dedup_key:[...]` | 在 `registry/field_definitions.json` 的 `tables` 里加 `dedup_key`；生成器直出。键已实测唯一：`factor_values/yearly/kline*=[symbol,date]`、`financials_*=[symbol,period_end,announce_date]`、`adj_factor=[symbol,date]`、`instruments=[symbol]`（10 张表 dup=0）。再加 `tests/test_field_dict.py` 用 polars `df.unique().height==df.height` 断言 | P0 |
| A4 | 样本外表现 | 因子字典 | 每条 `oos:{start,end,n_dates,ic_mean,ic_std,ic_ir,ic_pos,ls_mean,turnover}` | 复用本次脚本（见「复现」）：输出 `out/factor_oos_stats.parquet`，在 `r16_dictionary.py` 生成时按 id left join；218 条 tv 无面板列 → 写 `oos:null, in_panel:false` | P0 |
| A5 | 条目级 schema | 因子字典 | `schema:"tsp.factor.v2"` + `panel_table:"factor_values"` + `panel_column` | 生成器常量注入；`panel_column` 由 `aliases ∩ panel.columns` 自动解析（现 109/110 命中，缺的 1 条人工补） | P1 |
| A6 | 复权口径（因子） | 因子字典 | `adjust_basis:"前复权(close=raw*ex_factor; raw_close 未复权)"` | 常量注入（实测已确认全表前复权）；对引用 `raw_close` 的因子标 `mixed` | P1 |
| A7 | 数据依赖（字段） | 字段字典 | `inputs:[...]`（派生列）/ `upstream:{vendor,api,dataset}`（源列） | 对 535 条有公式的字段，用 `r16_dictionary._cols_used` 同款解析器从公式提取列名；对 271 条源列按表映射到 L0 表名 | P1 |
| A8 | 来源（上游） | 两字典 | `source:{vendor,dataset,url}` | uf → `factorlib/<path>`（已在 `implementation` 里，正则抽取）；tv → `tv_origin` 已有 218 条，补 `tv_script_url`；源列 → 按 L0 表名映射 vendor | P1 |

### B. 数据缺失 / 值错误（键在，值不可用）

| # | 问题 | 规模 | 修法 | 自动化方式 | 优先级 |
|---|---|---|---|---|---|
| B1 | `turnover_rate` 公式错 10⁴ | 3 张表 × 全部行（字典文本错，数据本身对） | 公式改为 `volume / (float_shares*1e4) * 100`，或把 `financials_shares.float_shares` 单位改成「股」并重算 | 改 `registry/field_definitions.json` 的 `formula_if_derived`；加测试：抽样 3 日与 `volume/(float_shares*1e4)*100` 比对，要求 0 违反 | P0 |
| B2 | `change_pct` 单位错（%→比例） | 1 字段 | `unit:"比例"`，`definition:"日收益率（比例，0.01=1%）"` | 同上改 registry + 加断言：`max|change_pct-(close/prev_close-1)|<1e-12` | P0 |
| B3 | `amplitude` 单位错（%→比例） | 1 字段 | `unit:"比例"`，公式补 `(high-low)/prev_close` | 断言：`max|amplitude-(high-low)/prev_close|<1e-12` | P0 |
| B4 | `financials_shares.float_shares` 单位「股」实为「万股」 | 1 字段（299,764 行） | `unit:"万股"`，并加 `unit_scale:1e4` | 与 `instruments.float_shares`（股）做比值分布检查，中位应在 1e4 量级 | P0 |
| B5 | 因子定义占位 | 196 条「无描述」+41 条「等价移植」 | 生成模板化定义：`<family>：<formula 的人读版>`，并加 `definition_quality:"auto"/"manual"` | 从公式 AST 生成；`r16_factor_audit.metadata_audit.missing_description` 已能统计（196），改成生成后再归零 | P1 |
| B6 | `data_source` 空 | 209 条 uf | 修 `_cols_used` 解析（对 `ctx.col("x")` 双引号/单引号、`.over()`、嵌套调用漏抓）后重跑 codegen | `scripts/r16_dictionary.py:121`；验收：209 → 0，且抽查 10 条与人工一致 | P1 |
| B7 | 验证状态无区分度 | 762/762「已审计」 | 拆成 `audit_status ∈ {未审计, 静态审计, 值级审计}` + `evidence:{test, commit, date}` | 静态审计=公式可解析+列存在（可自动）；值级审计=有逐值比对记录（读 `out/r16_factor_audit.json`）；无证据的一律降为「未审计」（196 条无描述因子首当其冲） | P0 |
| B8 | `version` 语义混用 | 529/806 填的是因子公式版本 1-4 | 拆 `schema_version:"r16b.1"` 与 `factor_version` | 生成器按 table 分流；断言 `factor_values` 表的 `schema_version` 全为 `r16b.1` | P1 |
| B9 | `quote_ts` 全空 | 4 表 × 2023 全年 100% null | 要么回填，要么从 4 张表删除该列并在字典标 `deprecated` | 生成器加 `null_rate` 实测列（读 1 天分区即可），null=100% 自动标 `已审计(空列)` | P2 |
| B10 | `financials_shares.announce_date == period_end` | 299,764/299,764 | 标注 `pit_precision:"period_end(近似)"`，避免被当成真实披露日 | 生成器对 5 张财务表算 `announce==period_end` 比例，>95% 自动打标 | P1 |
| B11 | tv 因子无面板列 | 218 条 | 加 `in_panel:false`，并从「可评估因子」统计中排除，避免 762 被当成有效因子数 | 生成器比对 `panel.columns`（现 uf/base 全覆盖，tv 全缺） | P1 |
| B12 | 公式等价漏检 tv | 5 簇 / 10 因子 | 把 `tv_exp_*` 5 对写入 `duplicates_as_alias` | `r16_factor_audit` 的 `textual_formula_dups` 扫描范围从 uf 扩到全 762 | P2 |
| B13 | 面板列名与字典 id 不一致 | 110 条 base（`amihud_20d` vs `std_amihud_20d`） | 加 `panel_column` 显式键（见 A5） | 自动解析 aliases，失败项人工 | P2 |

### 建议的落地顺序

1. **P0（一次 codegen 就能全解决）**：A1/A2/A3/A5 + B1/B2/B3/B4 —— 全是 `registry/*.json` 加键 + `scripts/r16_*.py` 直出，不动数据。
2. **P0（要跑一次计算）**：A4 + B7 —— 用本次的 199 采样日 IC/收益/换手口径产出 `out/factor_oos_stats.parquet`，再把 `audit_status` 与证据绑定。
3. **P1**：A6/A7/A8 + B5/B6/B8/B10/B11。
4. **P2**：B9/B12/B13。

补全后，13 个键的覆盖率可从「因子 3 完全 / 5 部分 / 5 缺失」提升到「12 完全 / 1 部分（来源的 vendor 细节）」。

---

## 复现

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel
SCRATCH=/media/felix/f/hermes-agent/hermes-home/profiles/buffett/cache/scratch

# 抽样验证（10 字段）
backend/.venv/bin/python $SCRATCH/chk1.py

# 五维查重：199 采样日 IC / 多空收益 / 换手序列
backend/.venv/bin/python $SCRATCH/corr_audit.py     # 产出 ic_series/ls_series/turn_series.parquet
backend/.venv/bin/python $SCRATCH/corr_summary.py   # 产出 corr_pairs.json + factor_ic_stats.csv
backend/.venv/bin/python $SCRATCH/clusters.py       # 公式簇 / 依赖簇 / IC 并查集
```

本次审计用到的中间产物（未入库，均在 `$SCRATCH`）：`chk1.json`、`ic_series.parquet`、`ls_series.parquet`、`turn_series.parquet`、`corr_pairs.json`、`factor_ic_stats.csv`。

口径声明（避免误读）：

- 面板是 **PIT 宇宙（每日约 800 只）**，不是全市场；IC 水平与全市场不可直接比较。
- IC 为 20 日前瞻 RankIC，采样为每 10 个交易日 1 天，共 199 个观测；相关系数用 pairwise（`min_periods=60`）。
- 「换手」用日间秩自相关 `1−ρ(rank_t, rank_{t−1})` 代理，不是真实组合换手率；用于**因子间相对比较**成立，绝对值不可当成交额换手解读。
- 五维中的「收益相关」是十分位多空组合的 20 日收益序列相关，不是个股层面收益相关。
