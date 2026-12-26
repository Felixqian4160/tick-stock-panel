---
title: 各轮实验台账
sources: [ITERATIONS.md, ITERATIONS_R22.md, REPORT.md, REPORT_R7.md, REPORT_R8.md, REPORT_R10.md, REPORT_R12.md, R12_ALL.md, REPORT_R13.md, REPORT_R14.md, REPORT_R15.md, REPORT_R16.md, REPORT_R16_SUMMARY.md, REPORT_R17_SUMMARY.md, REPORT_R19_SUMMARY.md, REPORT_R20_SUMMARY.md, REPORT_R29_CANDIDATES.md, REPORT_R30_EXPAND.md, REPORT_R32_VERIFICATION.md, REPORT_R31_R32_SUMMARY.md, ACCEPTANCE_PACKAGE_R33.md, ACCEPTANCE_PACKAGE_R35.md, ACCEPTANCE_PACKAGE_R36.md, REPORT_ROUND3_20261217_CONSOLIDATED.md, REPORT_ROUND4_20261218_CONSOLIDATED.md, SUMMARY_REPORT_20261216.md, SUMMARY_REPORT_20261217.md, SUMMARY_REPORT_20261218.md, R28_PROGRESS.md]
tags: [experiments, iterations, reports]
date: 2026-12-26
---

# 各轮实验台账

## Key Ideas

- R7–R8：审计 + 适用性实测 + TSP 闸门通道。
- R12–R16：扩大回测范围、TradingView 资产集成、因子词典与字段字典统一化。
- R17–R22：遗留闭合、六层体检、PIT 口径重做、自动更新链路、纯因子暴露分解。
- R28：基线固化 + 残留清理 + 字典单位修正 + redundancy 持久化。
- R29：13 条候选策略 + BH-FDR / Deflated Sharpe 多重比较校正 —— **没有一条相对基线 10×**。
- R30：回测扩大到 2010-2026，并挖出一个 P0 前视 bug（详见 [[pitfalls]]）。
- R31–R32：因子重构清单 / 字段映射表 / 输出 schema 冻结；762 因子 × 3 窗口评估数据集；字典合并 eval_v1；阻塞字段人工确认清单。八项验收逐条对账见 REPORT_R32_VERIFICATION.md，未达标项（LOC / 速度 10× / 收益 10×）也在其中如实列出。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`ITERATIONS.md`](../ITERATIONS.md)
- [`ITERATIONS_R22.md`](../ITERATIONS_R22.md)
- [`REPORT.md`](../REPORT.md)
- [`REPORT_R7.md`](../REPORT_R7.md)
- [`REPORT_R8.md`](../REPORT_R8.md)
- [`REPORT_R10.md`](../REPORT_R10.md)
- [`REPORT_R12.md`](../REPORT_R12.md)
- [`R12_ALL.md`](../R12_ALL.md)
- [`REPORT_R13.md`](../REPORT_R13.md)
- [`REPORT_R14.md`](../REPORT_R14.md)
- [`REPORT_R15.md`](../REPORT_R15.md)
- [`REPORT_R16.md`](../REPORT_R16.md)
- [`REPORT_R16_SUMMARY.md`](../REPORT_R16_SUMMARY.md)
- [`REPORT_R17_SUMMARY.md`](../REPORT_R17_SUMMARY.md)
- [`REPORT_R19_SUMMARY.md`](../REPORT_R19_SUMMARY.md)
- [`REPORT_R20_SUMMARY.md`](../REPORT_R20_SUMMARY.md)
- [`REPORT_R29_CANDIDATES.md`](../REPORT_R29_CANDIDATES.md)
- [`REPORT_R30_EXPAND.md`](../REPORT_R30_EXPAND.md)
- [`REPORT_R32_VERIFICATION.md`](../REPORT_R32_VERIFICATION.md)
- [`REPORT_R31_R32_SUMMARY.md`](../REPORT_R31_R32_SUMMARY.md)
- [`ACCEPTANCE_PACKAGE_R33.md`](../ACCEPTANCE_PACKAGE_R33.md)
- [`ACCEPTANCE_PACKAGE_R35.md`](../ACCEPTANCE_PACKAGE_R35.md)
- [`ACCEPTANCE_PACKAGE_R36.md`](../ACCEPTANCE_PACKAGE_R36.md)
- [`REPORT_ROUND3_20261217_CONSOLIDATED.md`](../REPORT_ROUND3_20261217_CONSOLIDATED.md)
- [`REPORT_ROUND4_20261218_CONSOLIDATED.md`](../REPORT_ROUND4_20261218_CONSOLIDATED.md)
- [`SUMMARY_REPORT_20261216.md`](../SUMMARY_REPORT_20261216.md)
- [`SUMMARY_REPORT_20261217.md`](../SUMMARY_REPORT_20261217.md)
- [`SUMMARY_REPORT_20261218.md`](../SUMMARY_REPORT_20261218.md)
- [`R28_PROGRESS.md`](../R28_PROGRESS.md)

### 相关主题

- [[strategy]]
- [[audits]]
- [[pitfalls]]

- 返回 [[_index]]
