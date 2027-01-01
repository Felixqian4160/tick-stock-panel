---
title: TSP / hermes_bridge 知识库索引
date: 2027-01-01
tags: [index, wiki]
---

# 知识库索引

hermes_bridge 下 66 个平铺 md 的主题索引。**源文件不动**，本 wiki 只做引用层。

## 主题页

| 主题 | 一行说明 | 源文件数 |
|---|---|---:|
| [[architecture]] | 集成桥定位、数据分层、字段契约真源、自动更新链路 | 4 |
| [[data-field-dictionary]] | 19 表 806 字段的单位/复权/PIT/映射状态 | 5 |
| [[factor-dictionary]] | 762 条因子元数据（uf 434 / tv 218 / base 110） | 1 |
| [[factor-recon]] | 因子重构清单 + 冻结的输出 schema 与 IC 口径 | 4 |
| [[strategy]] | 当前策略构造、扩展回测结论、适用性边界 | 5 |
| [[invariants-and-caliber]] | 单位契约、不变量、样本外预注册 | 21 |
| [[experiments]] | R7–R30 各轮实验台账与结论 | 149 |
| [[audits]] | R7–R28 独立审计记录 | 16 |
| [[pitfalls]] | 已踩坑清单 + 对应回归测试（含 P0 前视 bug） | 1 |
| [[cleanup-and-version]] | 残留清理清单、归档方式、版本与基线 tag | 3 |
| [[stop-and-plan]] | 预注册的停止条件命中记录 + 计划书 v1/v2 | 4 |
| [[delegation]] | 模型委派与验收记录 | 2 |

## 五类（goal §5.5 口径）

| 类别 | 主题页 | 源 md 数 |
|---|---|---:|
| 教训 | pitfalls | 1 |
| 失败案例 | experiments, stop-and-plan | 153 |
| 有效因子与数据源 | factor-dictionary, factor-recon | 5 |
| 数据源特性 | architecture, data-field-dictionary | 9 |
| 决策记录 | strategy, invariants-and-caliber, audits, cleanup-and-version, delegation | 47 |

## 当前状态（权威文件优先级）

1. **结论**：`RESULT.md`（最新）> `STRATEGY.md`（定稿策略）> 各轮 REPORT
2. **架构**：`ARCHITECTURE.md`
3. **字典**：`DATA_FIELD_DICTIONARY.md` + `TSP_FIELD_MAPPING.md` + `FACTOR_DICTIONARY.md`
4. **重构清单**：`FACTOR_RECON_LIST.md`（冻结）+ `OUTPUT_SCHEMA_V1.json`
5. **坑**：`PITFALL_CHECKLIST.md`（先查这里再动手）

> 优先级含义：冲突时以上面的为准；下面的是过程记录，保留但不推翻上面的。

## 覆盖检查

- 源 md 总数：**211**
- 已被页面引用：**211**
- 未引用（孤儿）：**0**

## 维护规则

1. 一主题一页；页太长就拆
2. 交叉引用一律用双方括号语法（见各页 References → 相关主题）
3. 每条结论必须能追到源文件（frontmatter `sources:`）
4. 只更新不替换：旧结论标 `已作废` 并写明被什么取代，不删
5. 新增 md 后重跑 `scripts/wiki_build.py`，孤儿清单会告诉你漏挂
