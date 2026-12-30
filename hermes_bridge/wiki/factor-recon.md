---
title: 因子重构与输出 schema
sources: [FACTOR_RECON_LIST.md, OUTPUT_SCHEMA_V1.json, OUTPUT_SCHEMA_V1.0.json, RECON_FREEZE.json]
tags: [factor-recon, schema, ic]
date: 2026-12-31
---

# 因子重构与输出 schema

## Key Ideas

- 《因子重构清单》冻结 762 条，逐条给出：原公式、输入字段、参数、窗口、频率、股票池、缺失处理、去极值/标准化/中性化、输出字段、验收口径。
- 口径统一声明：不做去极值、不做标准化、**不做行业中性**（instruments 无行业字段，这是数据缺失，不是已验证无效）。
- 《输出 schema》`tsp.factor_eval.v1` 冻结：覆盖度 / IC / Rank IC / 5 分组年化 / 组间单调性 / 换手代理 / 最高相关因子 / 样本外表现 / 计算日志。
- IC 定义先定义再计算：fwd = close[t+20]/close[t]−1；IC = 两侧横截面 rank 后的 Pearson（等价 Spearman）；每日最少 30 只股票。
- 冻结指纹写在 RECON_FREEZE.json（sha256 + 计数）；清单外新增需变更单。
- 评估数据已按冻结口径跑全量：**762 条字典因子 × 3 窗口 = 2286 行**，`out/factor_eval_v1.parquet`，139 s / 峰值 RSS 5.3 GB。其中 543 个面板因子三窗口全部可算，654 条未入面板、`quote_ts` 是时间戳不可当因子。
- 输出口径的版本纪律：改口径必须升 version 并存双份 —— v1.0 里「按实际日收益计价」这句从未实现，1.1 改成实际的「平均 20 日收益 → (1+m)^(252/20)−1，重叠窗口用 NW(lag=20)」，原文留在 OUTPUT_SCHEMA_V1.0.json。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`FACTOR_RECON_LIST.md`](../FACTOR_RECON_LIST.md)
- [`OUTPUT_SCHEMA_V1.json`](../OUTPUT_SCHEMA_V1.json)
- [`OUTPUT_SCHEMA_V1.0.json`](../OUTPUT_SCHEMA_V1.0.json)
- [`RECON_FREEZE.json`](../RECON_FREEZE.json)

### 相关主题

- [[factor-dictionary]]
- [[data-field-dictionary]]
- [[pitfalls]]

- 返回 [[_index]]
