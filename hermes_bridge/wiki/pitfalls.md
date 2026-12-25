---
title: 已踩坑清单与回归测试
sources: [PITFALL_CHECKLIST.md]
tags: [pitfalls, regression, lookahead]
date: 2026-12-25
---

# 已踩坑清单与回归测试

## Key Ideas

- **P0 前视 bug（R30 确认）**：暴露闸门用当日 breadth/mom60 决定当日收益，等于先看当天收盘。扩展轴不滞后 CAGR 32.13% / Sharpe 2.276，滞后 1 日后 0.61% / 0.112。
- **短轴不显著 ≠ 没 bug**：R29 轴 1927 天闸门只变动 35 次（OOS 仅 3 次），同一 bug 只把 Calmar 从 1.318 抬到 1.507；扩展到 4122 天后被放大成 32pp。
- **暴露变动必须收费**，且只在有持仓的日子收费 —— 空仓日收费会在「分数未生成」的年份凭空造出 −0.5%/年成本噪声。
- **闸门信号必须与生产定义逐位一致**：breadth = raw 的 60 日滚动均值；mom60 = 几何、且已滞后 1 日。口径不一致时两套 breadth 相关仅 0.1947。
- **计算 fwd 必须除以 close[t]**：漏掉除法时 fwd 变成价格水平，IC 虚高到 0.995、组年化 5.7e9。
- **按日切块前必须按 date 排序**：不排序会让每块只有 1 行，全部被「<30 只股票」跳过，结果全 NaN。
- **polars 的 NaN 比较语义与 IEEE 相反**：`pl.Series([nan]).abs() > 2` 返回 True。用 polars 统计「|ls_t|>2 的因子数」把 NaN 行误计成达标（实测 18 误计成 55，全窗口口径 18→242）。阈值计数一律先 `is_finite()` 过滤，或在 numpy 里 `np.isfinite`。
- **rank 归一化分母按列算**：用总行数 n−1 时 NaN 占掉分母，覆盖率 0.5 时最大 rank 只有 0.5，`floor(rank*5)` 落不到 4 → 5 个分位组退化（ls_mean 偏 5.5e-2）。
- **fwd 的横截面秩必须在「该列 pair-valid 交集」内算**：先全局 rank 再取子集会让子集内秩间距变，Pearson 依赖间距 → IC 差 1.1e-3。
- **换手必须按 symbol 身份比，不能按数组位置**：`np.flatnonzero` 给的是当日有效子集里的下标，次日子集变了同一位置是另一只股票。
- 每条坑都必须有回归测试；新增坑先写测试再改代码。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`PITFALL_CHECKLIST.md`](../PITFALL_CHECKLIST.md)

### 相关主题

- [[strategy]]
- [[factor-recon]]
- [[invariants-and-caliber]]

- 返回 [[_index]]
