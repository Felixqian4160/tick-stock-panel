---
title: 策略与当前结论
sources: [STRATEGY.md, RESULT.md, APPLICABILITY.md, REPORT_FINAL_SUMMARY.md, SIGNAL_BACKTEST_REPORT.md]
tags: [strategy, result, oos]
date: 2026-12-31
---

# 策略与当前结论

## Key Ideas

- 构造：ICW 复合分（trailing 平均 |IC| 加权，K=25 / L=120 / lag=21）+ 最小市值 150 只宇宙 + 排名进出 + 三档暴露闸门。
- 扩到 2010-2026（4122 日 × 1862 标的）后**没有 alpha**：434 原始定义因子 CAGR −3.08% / MDD −71.71%；210 同源窗口变体 −2.94% / −69.49%。
- 同一分数嵌入扩展轴（2019-2026 子区间）仍有 +2.82% / MDD −14.05%，说明**轴扩展本身不破坏策略，差异来自因子池**。
- 基准对照：全池等权 3.59% / −61.36%；纯小市值 150 只 2.83% / −64.69%。策略跑输同尺寸随机篮子 = 选股环节没有 alpha。
- 适用性边界写在 APPLICABILITY.md：滚动 3 年窗口 15 个里只有 2–3 个正收益。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`STRATEGY.md`](../STRATEGY.md)
- [`RESULT.md`](../RESULT.md)
- [`APPLICABILITY.md`](../APPLICABILITY.md)
- [`REPORT_FINAL_SUMMARY.md`](../REPORT_FINAL_SUMMARY.md)
- [`SIGNAL_BACKTEST_REPORT.md`](../SIGNAL_BACKTEST_REPORT.md)

### 相关主题

- [[experiments]]
- [[audits]]
- [[pitfalls]]
- [[invariants-and-caliber]]

- 返回 [[_index]]
