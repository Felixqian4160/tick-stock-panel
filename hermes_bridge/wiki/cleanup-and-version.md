---
title: 残留物清理与版本管理
sources: [CLEANUP_R22.md, CLEANUP_R27.md, CLEANUP_R32.md]
tags: [cleanup, version, git]
date: 2026-12-28
---

# 残留物清理与版本管理

## Key Ideas

- 清理必须先出清单（路径 / 类型 / 大小 / 保留或删除 / 理由），删除一律走归档或 `git rm`，可恢复。
- R27：ext_data 74 → 4 表（2.0GB → 26MB）；R22：其余残留分批归档。
- R32：只归档 14 个探针产物（53 KB，无消费者）；25 个旧分数矩阵（520 MB）**标待确认不删** —— 它们被 RESULT.md / ASSUMPTIONS.md 当作历史结论的证据引用，删了那些数字无法原样复现。清理量在冲突优先级里排最后，复现证据排最前。
- 基线打 tag（如 `baseline-r28-20261225`），每次迭代 commit 写清变更 / 证据 / 验收结果。
- 数据快照、字典、映射表、架构文档全部 git 版本化；**不得覆盖基线结果与复现证据**。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`CLEANUP_R22.md`](../CLEANUP_R22.md)
- [`CLEANUP_R27.md`](../CLEANUP_R27.md)
- [`CLEANUP_R32.md`](../CLEANUP_R32.md)

### 相关主题

- [[experiments]]
- [[architecture]]

- 返回 [[_index]]
