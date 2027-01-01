# GAP_REGISTER — 缺口登记（R90 Step3，只读盘点）

> 分类：数据源层 / 翻译层 / PIT / 面板 / 证据。每条：编号、描述、证据、影响、优先级、是否需决策、建议。
> **不替用户做 D1–D6 选择**；只列选项与建议。

## A. 数据源层缺口

| 编号 | 描述 | 证据 | 影响 | 优先级 | 需决策 | 建议 |
|---|---|---|---|---:|---|---|
| GAP-D1 | `daily_basic` 仅 2019–2026（8 年），2010–2018 缺 → `uf_val_*` 早年 NaN | `data/research/r35_daily_basic` year=2019..2026 | 价值因子回测只剩 2019+ | P1 | 否 | 记录为覆盖局限；回溯成本未评估 |
| GAP-D2 | `kline_etf_daily` 仅 2025-08-04 起（337 分区），且 etf-sync `allow_network=false` | `data/kline_etf_daily` | 跨资产只能用 Tushare fund_daily（R87 已用） | P2 | 否 | 维持 |
| GAP-D3 | `fund_basic` 未落库（3084 行，实测可取） | 实测返回 25 列 | ETF 名录只能手写 | P2 | 否 | 需要时再拉 |
| GAP-D4 | `kline_index_daily` 仅 2019-05-06 起（1861 分区） | `data/kline_index_daily` | 早期基准不可比 | P2 | 否 | `POST /api/index/sync_daily?days=2800` 已用过 |
| GAP-D5 | 申万行业 `r42_sw_l1` **无退出历史**（out_date 全空） | `data/research/r42_sw_l1/_manifest.json` | 行业中性化、行业权重上限受限 | P2 | 否 | 记录 |
| GAP-D6 | `financials_shares` 无真实披露日（period_end 近似） | 财务表 PIT 精度列 | 股本 PIT 近似 | P1 | 否 | 标注局限 |
| GAP-D7 | `instruments` 单一 as_of 快照（无历史名录） | `instruments.parquet` 13 列 | 名单 PIT 只能靠 `universe_pit` | P1 | 否 | 维持（universe_pit 有 203 快照） |
| GAP-D8 | `moneyflow` 可用但**用户已裁定属伪 alpha（不继续尝试）** | 2026-10-14 用户判定 | 不可用 | — | 否 | 黑名单，不测 |
| GAP-D9 | `top_list` 可用未落库（96 行/日） | 实测 | 龙虎榜未落库 | P2 | 否 | 已测无增量 |
| GAP-D10 | `limit_list_d` **无权限** | 实测报无权限 | 涨跌停明细缺失 | P1 | 否 | **不申请** |
| GAP-D11 | 分钟线 **无权限（Pro+）**，minute 库 0 分区 | `POST /api/kline/sync_minute` 403 | 分钟级路线阻塞 | P1 | 否 | **不申请** |
| GAP-D12 | `pro.dividend` 限频（每小时 1 次） | 本地推导 pre_close 跳变比 | 复权推导 | P2 | 否 | 维持 |
| GAP-D13 | 北向资金 **源已停** | Tushare 停该数据 | 北向不可做 | P2 | 否 | 无 |
| GAP-D14 | `kline_daily_raw` 最新分区停在 **2026-12-14**（4115 分区），而 `kline_daily` 到 **2026-12-30**（4127 分区）—— 落后 12 个交易日 | 实测（R96） | 源站原样层不是最新 | P2 | 否 | **已修（R97）**：`scripts/r97b_backfill_raw.py` 用现有 Tushare 凭据回补 12 个交易日（2026-12-15..12-30），raw 12-30 close 与 kline_daily 逐位一致（max diff 0.0）；根因=`set_raw_sink` 无调用点（raw 层为一次性快照）|
| GAP-D15 | `data/adj_factor/all.parquet` 只到 **2026-12-14**（4116 个日期 vs kline_daily 4127） | R97 实测 + R98 根因：12-15 后的 74 行 `date` 列为 null（`_align_adj_factor_frame` 丢列） | 除权因子层读 `date` 的消费者漏行 | P2 | 否 | **已修（R98）**：`scripts/r98_fix_adj_date.py` 回填 `date`←`trade_date`（旧行 100% 满足），date null 74→0；freshness 7/9→**8/9**；**根因在上游 `kline_sync._align_adj_factor_frame` 丢 date/adj_factor 列，未改 backend，需上游修** |
| GAP-D16 | adj_factor 新行 `adj_factor`（源站累积因子）列 74 个 null（R98 回填 date 后仍 null） | `all.parquet` null_count | 累积因子列不完整 | P2 | 否 | 未臆造；待上游修 |
| GAP-T7 | `uf_gith_resmom_6m` / `uf_idio20` 两列 **所有年份 non-null 率 0.0**（2023–2026 实测），但有公式 | `factor_values` 实测 + 定义 description（嵌套窗口静默全 null） | 面板含 2 个全空列 | P1 | 否 | **已修（R99）**：`scripts/r99_fill_null_factors.py` 按公式原样 polars 计算回填 17 年（跨年暖机），2025 非空 idio20 192,456 / resmom 183,660；eval_v1 重跑后 idio20 IC −0.0876/−0.0657/−0.0929、resmom +0.0090/−0.0255/−0.0165 |
| GAP-D17 | 上游缺陷会持续复现：日常管道重跑后新同步的除权事件行 `date` 又为 null（R98 回填被覆盖，12-30 4 行 + 12-31 2 行） | `all.parquet` date null_count 6→0（R99 再补） | 每天新行都要再补 | P1 | 否 | 需上游修 `kline_sync._align_adj_factor_frame`（丢 date/adj_factor 列） **2-B 裁定（2026-12-31）**：不改 TSP 后端；保持手动跑 `r98_fix_adj_date.py`，同时记为**已知局限**（上游 bug 应由 TSP 上游修）。
| GAP-D18 | 2026-12-31 16:31 盘后管道后 **16:33** `factor_values/2026.parquet` 从 552 列被重建成 546 列（缺 uf_val_ep/bp/sp/dy + uf_fin_ocf_ratio/uf_fin_accrual_inv），且 R99 回填的 2 列又变全空 | verify R16B 契约 FAIL（cols=546 expected=552）；backend 日志 16:33 无写入记录，触发者未定位 | 研究侧加列被清 | P1 | 否 | **已恢复（R101）**：`scripts/r101_restore_2026_cols.py` 补齐 6 列 + 2 列回填 → 552 列；verify 211/0；**需持久化方案**（登记进 TSP 因子注册或 post-rebuild 钩子） **触发者排查（R102）**：已排除 —— 盘后管道阶段列表无 factor_values 重建阶段；backend 代码里 `rebuild_latest_year` 仅自引用（无调用点）；无 factor_values 写入的 API；`scheduled_daily` 是 ETF 同步；backend 日志 16:33 无记录。**仍未知** **1-A 已试（R103）**：6 列登记进 `data/user_data/custom_factors/` 后手动触发 `rebuild_latest_year()` → 仍 546 列（`materialize_scoring_columns` 对无输入列的因子静默跳过，TSP 引擎没有 pe_ttm/ps_ttm/dv_ratio/net_operating_cash_flow/revenue/net_income/total_assets）→ 按用户规则转 **B**：`scripts/r103_post_rebuild.sh`（r101 恢复 + 契约校验 + 列数确认）。 **复发（R136）**：2026 `factor_values` 又掉回 **546 列**（缺 uf_fin_accrual_inv/uf_fin_ocf_ratio/uf_val_bp/uf_val_dy/uf_val_ep）→ verify R16B 契约 FAIL → 跑 `scripts/r109_post_pipeline_fix.sh`（幂等）→ **552 列恢复、契约 PASS、freshness 9/9** → verify **211/0**。**触发者仍未定位**（第 2 次复发）→ 需持久化方案。 |
| GAP-E7 | `verify_panel_freshness.py` check 5 阈值过期：`len(uf) > 500` 而实际 440 列（`all_null` 已 []） | 检查输出 uf=440 | 检查永远 FAIL | P2 | 否 | 未改（避免改判据制造通过），如实报告  **已修（R108）**：阈值绑定 registry（uf_ 且 in_panel 条数 == 面板 uf_ 列数，440=440），不再硬编码 500 → freshness **9/9**。
| **GAP-D19** | **现有字段的直接单因子已探索完；转入公式组合空间**（P0，用户裁定后改写）：`FAILED_PATHS.md` 汇总 R78–R121 命中 10× **0**（历史 120 候选 + 9 轮研究，最高 OOS Calmar 1.42 V2a 不显著）；用户 2026-12-30 裁定**不采购新数据** → 转入 **§5.5 公式组合空间**（`PREREG_FORMULA_EXPLORATION.md`）。**当前可证实上限仍由 R86 推导给出**，不写「已证明不可达」 | `FAILED_PATHS.md`；`PREREG_FORMULA_EXPLORATION.md` | 「数据源枯竭」不再是阻塞项——公式组合空间是新方向（受 §5.5 假阳性硬约束：复杂度上限、查重、多重比较校正、holdout、接受硬上限 ≤2/周 ≤10/年） | P0 | 否 | 执行 §5.5 公式组合探索（R128 起） **K① 已定（R138）**：用户裁定「不能放开」→ 分钟级 / 行业 PIT 列 / 跨市场 / 另类数据四条边界全部不可选；只剩 N（公式组合路径）待定。 |
| **GAP-D20** | **`allow_paths` 债务**（P1）：R118 I② 为合入演练把 `frontend/src/pages/settings/AI.tsx`、`AI.test.tsx` 加入 `scripts/context_contract_config.json` 的「tier names」规则 allow_paths（上游「套餐」措辞）| `scripts/context_contract_config.json`；演练日志 `/tmp/r116_drill_backend2.log`（3 failed → allow_paths 后 1 failed） | contract 检查不再对这两文件报 C5 违规；allow_paths **只增不减** | P1 | 否 | **清理计划**：① 上游把文案改成「能否提供该数据/功能」后，**删掉**这两条 allow_paths 并重跑 `test_context_contract.py`；② 在此之前保留并在每轮报告披露（债务显式化）。**不擅自改 TSP 前端**（B②） |

## B. 翻译层缺口

| 编号 | 描述 | 证据 | 影响 | 优先级 | 需决策 | 建议 |
|---|---|---|---|---:|---|---|
| GAP-T1 | `kline_daily_enriched`(15 列) / `kline_daily_raw`(11 列) 未进面板 | `step1_stats.json` | 候选因子未翻译 | P2 | 否 | **已核实关闭（R96）**：enriched 的 15 列**全部已在面板**（0 列未翻译）；raw 的 11 列里 6 列未进面板 = `trade_date`/`ts_code`（源站列名，已映射为 date/symbol）+ `vol`（源站手，已换算 volume 股）+ `pre_close`/`change`/`pct_chg`（派生列：实测 `pct_chg` 与 `close/pre_close−1` 最大差 5e-5，无独立信息）→ **不新增因子** |
| GAP-T2 | 财务五表现有 11/9/16/16/4 列 → 只有 7 个进面板 | `FACTOR_PANORAMA_COVERAGE.md` | 基本面覆盖少 | P1 | 否 | 逐因子过三段 IC 门槛 |
| GAP-T3 | 暖机只有 1 年，长回看因子首段缺 | `PIT_AUDIT_R16B.md` | 首段 IC 不稳 | P1 | 否 | 记录 |
| GAP-T4 | 6 条 `uf_*` alias 物理列仍在面板（数值等价） | `r85_alias_audit.json` | 冗余列 | P2 | **D4** | A 保持 / B 另立预注册移除 |
| GAP-T5 | `uf_val_*` 4 因子只有 2019+ 有源 | R80 + r35_daily_basic 覆盖 | 2010–2018 NaN | P1 | 否 | 记录 |
| GAP-T6 | 行业字段不在面板 → 行业中性化不可做 | `r42_sw_l1` | 行业类研究受限 | P2 | 否 | 记录 |

## C. PIT 缺口

| 编号 | 描述 | 证据 | 影响 | 优先级 | 需决策 | 建议 |
|---|---|---|---|---:|---|---|
| GAP-P1 | `financials_shares` PIT 精度 = `period_end` 近似 | field_definitions `pit_precision` | 股本对齐偏差 | P1 | 否 | 维持 |
| GAP-P2 | `instruments` 无历史（单一快照） | 13 列 as_of | 历史名单不可用 | P1 | 否 | 用 `universe_pit` |
| GAP-P3 | `namechange` 时间轴是外部落库（`data/research/st_history.parquet`）非 TSP 主表 | 8202 行 / 5092 标的 | ST 掩码依赖外部文件 | P2 | 否 | 维持 |
| GAP-P4 | 1 年暖机导致「暖机内因子的 PIT 成立性」未单独审计 | PIT_AUDIT_R16B | 边界 | P2 | 否 | 记录 |

## D. 面板缺口

| 编号 | 描述 | 证据 | 影响 | 优先级 | 需决策 | 建议 |
|---|---|---|---|---:|---|---|---|
| GAP-B1 | 面板 550 列 vs 定义 766 → 216 定义不在面板列 | `step1_stats` / registry | 定义与列不一一对应 | P1 | 否 | 已在 R16 记录（alias + 未入面板） |
| GAP-B2 | 6 条 alias 物理列仍在（同 GAP-T4） | `r85_alias_audit.json` | 冗余 | P2 | **D4** | 同上 |
| GAP-B3 | `factor_values_mid` 101 列（中间量） | 17 年 | 中间量口径 | P2 | 否 | 记录 |
| GAP-B4 | `ext_data` 只有 4 张活跃表（dyn_ic_score / ext_gn_ths / ext_hy_ths / ext_auction_scan） | step1_stats | 扩展表少 | P2 | 否 | 记录 |
| GAP-B5 | 面板只有 2019–2026 有 `uf_val_*`（同 GAP-T5） | — | — | P1 | 否 | 记录 |

## E. 证据缺口

| 编号 | 描述 | 证据 | 影响 | 优先级 | 需决策 | 建议 |
|---|---|---|---|---:|---|---|
| GAP-E1 | **`bin/verify` 证据在 HEAD `569ad25b` 重跑，当前 HEAD `213fa623` → 不一致** | `out/r76_gate.json` head 字段 | 门禁快照不是当前 HEAD | **P0** | **D5** | **已复核（2026-12-31）**：在 HEAD `621dabc6` 重跑 `bin/verify` → **211 PASS / 0 FAIL / 0 SKIPED（rc=0）**；`hermes_bridge` pytest → **1664 passed / 4 skipped**。与旧证据 `569ad25b`（211/0/0）**一致**；中间 HEAD `213fa623` 一次运行曾 209/2 FAIL（自伤：新增 md 未挂 wiki 索引 + ruff 11 错），补齐索引与 ruff 后已绿。证据 `out/r90_verify_621dabc6.json`、`out/r90_pytest_621dabc6.json`。backend 全量 **未跑**（D5 只授权 verify+pytest）。默认口径仍 **29/3**、`HB_BACKEND_TESTS=1` 仍 **31/1**。 |
| GAP-E2 | skipped 4 条**未逐条列原因**（2 条 mcp 日期漂移 / 1 条 ext 归档分区 / 1 条 flaky） | pytest 输出 | 无法逐条判定 | P1 | 否 | **已补（R95）**：4 条已逐条列名 —— `test_integration_mcp.py:227` / `:253`（实盘信号随日期漂移）、`test_r13_invariants.py:172`（缺 ext 分区）、`test_r54_core_regression.py:95`（基线未声明偶发集）；本轮未新增 skipped |
| GAP-E3 | 判据 ㉘ 在线误报率**已跨 9 轮未处理** | `out/r83_acceptance.json` | 唯一 PASS_WITH_GAPS | P1 | **D2** | A 等窗口 / B 定可测口径 / C 标局限 → 2026-12-31 已选 **B**（`ONLINE_FALSE_POSITIVE_CRITERIA.md`） **3-A 裁定（2026-12-31）**：维持 PASS_WITH_GAPS，等自然样本到 30 条再判（已跨 10 轮未处理）。
| GAP-E4 | HTML 摘要**缺 R86 扩展路径、skipped 原因、uf_val_size 撤列、R79/R84 自更正、字段字典、eval_v1、PR/HEAD** | 见 STEP0_DELTA_NOTES.md | 阅读版不完整 | P1 | 否 | 以 md 为准 |
| GAP-E5 | `bin/verify` 当前 HEAD 未重跑（本轮禁止） | — | 见 GAP-E1 | P0 | **D5** | 同 E1 |
| GAP-E6 | 13 alias 面板列未清（同 GAP-T4） | — | — | P2 | **D4** | 同 T4 |

> **一键修复**：盘后管道跑完后执行 `bash hermes_bridge/scripts/r109_post_pipeline_fix.sh`（合并 r97b / r98 / r101 / r97 + 契约 + freshness，幂等）

## F. 需决策汇总（不替你选）

| 编号 | 决策 | 选项 |
|---|---|---|
| **D1** | 10× 阶段怎么走 | A 接受「已试路径未达标」收口 / B 现有源再开方向 / C 降频等新数据 |
| **D2** | ㉘ 在线误报率 | A 等观察窗口 / B 我定可测口径 / C 标为已知局限 |
| **D3** | PR #1（OPEN，head 213fa623） | A 保持 OPEN / B 合并 / C 关闭重开 |
| **D4** | 6 条 uf_* alias 物理列 | A 保持 / B 另立预注册移除（改 schema） |
| **D5** | 默认口径是否跑 backend 全量 | A 保持 / B 接进默认（verify 慢 ~15 分钟） |
| **D6** | 工厂手动工具 | A 是 / B 归档删脚本 |

**P0 只有一条**：GAP-E1（verify 证据 HEAD 不一致）。
