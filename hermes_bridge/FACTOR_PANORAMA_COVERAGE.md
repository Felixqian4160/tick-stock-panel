# 量化因子 12 类全景图 —— 我们因子库的覆盖对照（R79）

> **R80 更新**：已用 Tushare daily_basic 补入 4 个价值/红利因子（`uf_val_ep` / `uf_val_bp` / `uf_val_sp` /
> `uf_val_dy`，见 `REPORT_R80_VALUE_FACTORS.md`）；`uf_val_size` 未过门槛已按预注册撤列。
> 定义数 762 → **766**，列数 546 → **550**；价值 2→4、红利 0→1；规模 3 不变；情绪 / 另类 仍空白。

> 输入：用户提供的《量化因子 12 类全景图》（12 大类 · 23 子类 · 87 指标）。
> 对照源：`registry/factor_definitions.json`（762 条定义）+ `out/factor_eval_v1.parquet`（2286×27，3 窗口）
> + `data/factor_values/*.parquet` 546 列。脚本 `scripts/r79_factor_panorama.py` → `out/r79_factor_panorama.json`

## 1. 覆盖总表（按 id/name 关键词 + family/group 归类）

| 全景图类别 | 我们定义数 | 面板内 | 该类最佳（|ICIR|） | 覆盖判定 |
|---|---|---|---|---|
| 01 价值 | **2** | 2 | `uf_acad_v_bm` IC +0.0964 / ICIR +0.345 (holdout_2026) | ⚠️ 极薄：只有 `pb_latest` + `uf_acad_v_bm`；**无 PE / PS / PCF** |
| 02 动量 | 65 | 16 | `std_momentum_120d` IC −0.0475 / ICIR −0.243 (oos_2025_2026) | ✅ 有（12-1 动量的 `mom12`/`resmom` 也在） |
| 03 质量 | **4** | 4 | `std_net_margin_latest` IC +0.0536 / ICIR +0.520 (holdout_2026) | ⚠️ 薄：roe/gross_margin/net_margin/debt_ratio；**无杜邦拆解、无现金转化** |
| 04 成长 | **2** | 2 | `std_net_income_yoy_latest` IC −0.0491 / ICIR −0.308 | ⚠️ 薄：只有营收/净利 yoy 两条；无 CAGR、无 8 季增速 |
| 05 规模 | 3 | 3 | `std_log_float_mv` IC −0.0221 / ICIR −0.208 | ✅ 有 |
| 06 波动风险 | 32 | 16 | `uf_gith_idiovola_clmx` IC −0.1494 / ICIR −0.472 | ✅ 有（含 idio/beta/downside） |
| 07 流动性 | 8 | 8 | `std_turnover_std_20d` IC −0.0501 / ICIR −0.666 | ✅ 有（含 `std_amihud_20d`） |
| 08 技术 | 368 | 214 | `uf_talib_ad` IC +0.0522 / ICIR +0.634 | ✅ 主力（TA-Lib/ZB/均线/指标） |
| 09 情绪 | 1 | 1 | `std_mkt_ret_1d` | ⚠️ **R84 更正：不是空白**——情绪代理在库但被关键词分类器分到了「技术/波动/流动性」（`std_amplitude` holdout IC −0.106、`std_limit_up_count_20d` −0.066、`std_turnover_z_60d` −0.016、`std_vol_ratio_10d` −0.029）；**真正缺的是独立情绪数据源**（分析师/北向/资金流）|
| 10 红利 | **0** | 0 | — | ❌ **完全空白**：无股息率 / 分红率 / 连续分红 |
| 11 另类 | **0** | 0 | — | ❌ **完全空白**（另类数据在 R34–R45 试过但未落进因子库） |
| 12 组合用法 | — | — | 已有：ICW 复合分（`_score_icw_w20`）、中性化在 R40 试过（被否） | ⚠️ 无 IC_IR 加权（我们用的是 |IC| 加权） |

`其他(扩展/未归类)`：277 条（GTJA/Alpha101/扩展库移植，ID 无词根，靠关键词归不进去）；最佳 `uf_gtja_062` IC +0.0584 / ICIR +0.854。
**合计 762 条：技术类占 368（48%），量价/技术体系已经堆满；基本面+情绪+红利+另类合计只有 ~9 条。**

## 2. 面板里实际有什么（`data/factor_values` 546 列的基底列）

| 字段 | 有没有 |
|---|---|
| pb | ✅ `pb_latest` |
| pe / ps / pcf | ❌ 全无 |
| 股息 / 分红 | ❌ 无 |
| roe | ✅ `roe_latest` |
| 成长 | ✅ 只有 `net_income_yoy_latest` / `revenue_yoy_latest` |
| 情绪 / 北向 | ❌ 无 |

## 3. 缺口与可补路线（已验证数据源）

- **Tushare `daily_basic` 可用**（2026-12-29 实测 5576 只，字段 `pe_ttm, pb, ps_ttm, dv_ratio, total_mv, circ_mv, turnover_rate` 都在）→
  可一次性补齐：价值（PE/PS/PCF + 10 年分位）、红利（股息率）、规模（总/流通市值）。
- 质量（杜邦三因子 = 净利率 × 周转率 × 权益乘数）可从现有 `financials` 表算（`net_margin`, 周转率, 资产负债率）；
- 情绪（换手比、北向）与另类（事件 CAR）无免费数据源，需另议（北向：Tushare 已停；事件：R44 公告事件已证无增量）。

## 4. 结论（一句话）

**我们是一支「技术/量价单腿」的库**：12 类里 3 类空白（情绪、红利、另类）、4 类极薄（价值 2 / 质量 4 / 成长 2 / 规模 3），
技术类 368 条。要按全景图补，最便宜的一步是 Tushare `daily_basic` 补齐价值+红利+市值三块（已验证可取），
下一步再考虑杜邦拆解。
