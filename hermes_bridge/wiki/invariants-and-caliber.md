---
title: 不变量、口径与预注册
sources: [R22_INVARIANTS_AND_BASELINES.md, ASSUMPTIONS.md, DECISIONS.md, R22_OOS_PREREGISTRATION.md, PIT_CAUSALITY_AUDIT.md, PREREG_EXTERNAL_DATA_R34.md, PREREG_VALUATION_R35.md, PREREG_EXPRESS_R36.md, PREREG_FORECAST_R37.md, PREREG_BEHAVIORAL_R38.md, PREREG_ANALYST_R39.md, PREREG_NEUTRAL_R40.md, PREREG_FULLU_R41.md, PREREG_SW_R42.md, PREREG_EVENT_R43.md, PREREG_NOTICE_R44.md, PREREG_INDCAP_R45.md, PREREG_BOUND_R46.md, PREREG_R77D_SINGLE_BASELINE.md, PREREG_R78_STRUCTURAL.md, PREREG_R79_DUALMODE.md]
tags: [invariants, caliber, preregistration]
date: 2027-01-01
---

# 不变量、口径与预注册

## Key Ideas

- 单位契约 / 不变量 / 基线口径集中记录：任何指标改动必须先过这张表。
- 样本外预注册（R22）写明判定窗口、成本模型、通过阈值；事后不得改判据。
- 前提与冲突裁定写在 ASSUMPTIONS.md，自动决策记录写在 DECISIONS.md。
- **单 offset 数字不可信**：必须 5 offset 取均值；单相位与均值差 3–5pp 是常态。
- PIT 因果审计（PIT_CAUSALITY_AUDIT.md）：762 条因子的 `causal: True` 只是标签。实证做法是扰动 **T 之后的上游原始输入** 再用生产管线重算，比对 T 之前的值。**必须有对照组**：暖机年数不等于 `_warmup_years()`（=3）时，EMA/RSI 长记忆指标初值不同会大面积误报（实测 54/109）。对照组 0 差异 + 扰动组 0 差异才算通过。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`R22_INVARIANTS_AND_BASELINES.md`](../R22_INVARIANTS_AND_BASELINES.md)
- [`ASSUMPTIONS.md`](../ASSUMPTIONS.md)
- [`DECISIONS.md`](../DECISIONS.md)
- [`R22_OOS_PREREGISTRATION.md`](../R22_OOS_PREREGISTRATION.md)
- [`PIT_CAUSALITY_AUDIT.md`](../PIT_CAUSALITY_AUDIT.md)
- [`PREREG_EXTERNAL_DATA_R34.md`](../PREREG_EXTERNAL_DATA_R34.md)
- [`PREREG_VALUATION_R35.md`](../PREREG_VALUATION_R35.md)
- [`PREREG_EXPRESS_R36.md`](../PREREG_EXPRESS_R36.md)
- [`PREREG_FORECAST_R37.md`](../PREREG_FORECAST_R37.md)
- [`PREREG_BEHAVIORAL_R38.md`](../PREREG_BEHAVIORAL_R38.md)
- [`PREREG_ANALYST_R39.md`](../PREREG_ANALYST_R39.md)
- [`PREREG_NEUTRAL_R40.md`](../PREREG_NEUTRAL_R40.md)
- [`PREREG_FULLU_R41.md`](../PREREG_FULLU_R41.md)
- [`PREREG_SW_R42.md`](../PREREG_SW_R42.md)
- [`PREREG_EVENT_R43.md`](../PREREG_EVENT_R43.md)
- [`PREREG_NOTICE_R44.md`](../PREREG_NOTICE_R44.md)
- [`PREREG_INDCAP_R45.md`](../PREREG_INDCAP_R45.md)
- [`PREREG_BOUND_R46.md`](../PREREG_BOUND_R46.md)
- [`PREREG_R77D_SINGLE_BASELINE.md`](../PREREG_R77D_SINGLE_BASELINE.md)
- [`PREREG_R78_STRUCTURAL.md`](../PREREG_R78_STRUCTURAL.md)
- [`PREREG_R79_DUALMODE.md`](../PREREG_R79_DUALMODE.md)

### 相关主题

- [[architecture]]
- [[pitfalls]]
- [[strategy]]

- 返回 [[_index]]
