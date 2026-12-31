# STEP0_3_SUMMARY — 只读盘点汇总（R90 Step0–3）

> 本轮只做只读盘点与文档产出；**未做** Step 4–6：未做新实验、未重跑门禁、未改代码/schema、未删 alias、未合并/关闭 PR。
> 数据不能采购、只能现有数据源、现有 Tushare 凭据与落库内容。

## 1. 本步结论（≤5 条）

1. **数据源层**：单一真相源 `registry/field_definitions.json` 覆盖 **24 表 / 1409 字段**（本轮实测表统计：factor_values 17 文件 3,221,999 行 550 列；kline_daily 4127 分区 14,773,475 行；financials 五表 267,679–357,256 行；adj_factor 15,013,922 行）。
2. **Tushare 能力**：现有凭据可用且已落库 = daily / daily_basic / namechange / fund_daily / index_daily / index_weight / index_classify+member_all / 财务五表 / trade_cal / stock_basic；**无权限 = limit_list_d、分钟线（Pro+）**；**源已停 = 北向**；**黑名单 = moneyflow（用户裁定属伪 alpha）**；已证伪 = express/forecast/stk_holdernumber。
3. **翻译层**：766 定义 / 550 面板列 / 753 effective / **13 alias（6 条 uf_* 物理列仍在面板，保持不动）** / eval_v1 **2298 = 766×3**；`uf_val_size` 已撤列；`uf_val_ep/bp/sp/dy` 三窗口 IC 全正。
4. **缺口登记**：5 类共 **36 条**（数据源 13 / 翻译 6 / PIT 4 / 面板 5 / 证据 8）。**P0 仅 1 条**：verify 证据 HEAD `569ad25b` ≠ 当前 HEAD `213fa623`（GAP-E1）。
5. **HTML vs md 差异**：HTML 摘要少 13 项（R86 扩展路径、skipped 原因、uf_val_size 撤列、R79/R84 自更正、IC/IR 细节、字段字典、eval_v1、fund_daily/namechange、PR/HEAD、backend failed 测试名、alias 审计口径、辅助轮次、D 选项细节）；**以 md 底稿为准**。

## 2. 新增文件清单（7 个，不覆盖原报告）

| 文件 | 内容 |
|---|---|
| `STEP0_DELTA_NOTES.md` | HTML 摘要 vs md 底稿差异（13 项缺失 + 6 个待澄清点） |
| `DATA_SOURCE_INVENTORY.md` | 24 表资产清单（文件数/行数/列数/路径/去重键/PIT 精度）+ 单位复权契约 + 质量断言 |
| `TUSHARE_CAPABILITY_MATRIX.md` | 16 个接口逐项矩阵（权限/频率/主键/覆盖/字段/PIT/质量断言/GAP/建议） |
| `TSP_TRANSLATION_CONTRACT.md` | 源字段→TSP 语义映射规则 + 766/550/753/13/2298 + 13 alias 逐条 + 翻译层契约 + 6 条翻译层缺口 |
| `FIELD_MAPPING.csv` | **1409 行**字段级映射（14 列，含 status / gap_id） |
| `GAP_REGISTER.md` | 5 类 36 条缺口（证据/影响/优先级/是否需决策/建议） |
| `STEP0_3_SUMMARY.md` | 本文件 |

辅助：`scripts/r90_inventory_gen.py`（生成器，只读）、`out/step1_stats.json`

## 3. 关键缺口

| 编号 | 缺口 | 优先级 | 需决策 |
|---|---|---:|---|
| GAP-E1 | verify 证据 HEAD 569ad25b ≠ 当前 HEAD 213fa623 | **P0** | **D5** |
| GAP-D11 | 分钟线无权限（Pro+）→ 分钟级路线阻塞 | P1 | 否 |
| GAP-D1 | daily_basic 仅 2019–2026 → uf_val_* 早年 NaN | P1 | 否 |
| GAP-D10 | limit_list_d 无权限 | P1 | 否 |
| GAP-T4 | 6 条 uf_* alias 物理列仍在面板 | P2 | **D4** |
| GAP-E3 | ㉘ 在线误报率已跨 8 轮未处理 | P1 | **D2** |

## 4. 需要你决定的 D 编号

**D1 / D2 / D3 / D4 / D5 / D6**（详见 `GAP_REGISTER.md` §F 与 `REPORT_SUMMARY_R77_R89.md` §7；本轮**不替你选**）。

## 5. 下一步建议（最多 2 条）

1. 先看 `GAP_REGISTER.md` 的 **P0 一条**（GAP-E1，verify 证据 HEAD 不一致）决定 D5。
2. 其余缺口多为「数据源覆盖/无权限/黑名单」，无需动作；只有 D2（㉘）与 D4（alias 物理列）需要你表态。
