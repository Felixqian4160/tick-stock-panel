---
title: 数据字段字典
sources: [DATA_FIELD_DICTIONARY.md, TSP_FIELD_MAPPING.md, BLOCKED_FIELDS_CONFIRMATION_LIST.md, DICT_AUDIT_R28.md, DICT_GAPS_STATUS_R28.md]
tags: [dictionary, fields, pit]
date: 2027-01-01
---

# 数据字段字典

## Key Ideas

- 19 张表 / 806 字段，每字段记录单位、复权口径、PIT 可得性、空值语义、来源、版本、审计状态。
- 映射状态只有三档且不凭名字猜：verified（源字段名与 dtype/单位对得上）/ derived（由哪些 TSP 字段派生）/ blocked 或 pending（语义不明，需人工确认）。
- 实测分布：verified 72 / derived 520 / pending 18 / blocked 196；核心字段单位自证通过（kline_daily 的 amount/(volume*close) ≈ 1）。
- 已修正的单位错误：`change_pct`/`amplitude` 由「%」改为比例；`financials_shares.float_shares` 由「股」改为「万股」。
- R28 字典审计列出 16 条缺口（A1–A8 结构性、B1–B13 数据/值错误），状态见 DICT_GAPS_STATUS_R28。
- 214 条 blocked/pending 的人工确认清单见 BLOCKED_FIELDS_CONFIRMATION_LIST.md：每条附真实 parquet 的 dtype / 空值率 / 样本值 / 数值范围（213/214 取到实证），按理由归类并写明消除路径 —— **不猜字段语义**。
- 该清单已确认的既有事实：`quote_ts` 在 factor_values / kline_daily_enriched / yearly 三处 100% 全空（死列）；`financials_shares.float_shares` 量级跨度 6 个数量级，对应「单位是万股」而非脏数据。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`DATA_FIELD_DICTIONARY.md`](../DATA_FIELD_DICTIONARY.md)
- [`TSP_FIELD_MAPPING.md`](../TSP_FIELD_MAPPING.md)
- [`BLOCKED_FIELDS_CONFIRMATION_LIST.md`](../BLOCKED_FIELDS_CONFIRMATION_LIST.md)
- [`DICT_AUDIT_R28.md`](../DICT_AUDIT_R28.md)
- [`DICT_GAPS_STATUS_R28.md`](../DICT_GAPS_STATUS_R28.md)

### 相关主题

- [[architecture]]
- [[factor-dictionary]]
- [[invariants-and-caliber]]

- 返回 [[_index]]
