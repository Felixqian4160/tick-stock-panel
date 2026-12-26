---
title: 模型委派记录
sources: [DELEGATION_LOG_R22.md, DELEGATION_LOG_R28.md]
tags: [delegation, audit]
date: 2026-12-27
---

# 模型委派记录

## Key Ideas

- 委派必须写明：任务 ID、输入、输出、验收命令、边界、禁止项、最小上下文。
- 关键审计不得由执行同一子任务的模型自审；Flash 产出必须经验收才能合入。
- 同一错误重试 2 次仍失败 → 转更高一级模型或主代理，并记录失败原因。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`DELEGATION_LOG_R22.md`](../DELEGATION_LOG_R22.md)
- [`DELEGATION_LOG_R28.md`](../DELEGATION_LOG_R28.md)

### 相关主题

- [[audits]]
- [[experiments]]

- 返回 [[_index]]
