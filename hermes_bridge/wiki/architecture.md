---
title: TSP 架构与集成桥
sources: [ARCHITECTURE.md, README.md, RUNBOOK_R21.md, cron_launchers/README.md]
tags: [architecture, tsp, integration]
date: 2026-12-29
---

# TSP 架构与集成桥

## Key Ideas

- hermes_bridge 是 **只读** 集成桥：Hermes 侧做研究，TSP 侧做生产回测与选股，桥不写生产数据。
- cron 门控启动器必须部署在 `~/.hermes/profiles/buffett/scripts/`（Hermes 只按该目录解析 script），但判定逻辑留在项目内 `scripts/r4*/r5*`；权威副本在 `cron_launchers/`，`tests/test_cron_launchers.py` 做逐字节漂移检测与「启动器不得含判定逻辑」检查。
- 数据分层 L0 源站原样 → L1 标准化 → L2 富化 → L3 按年分片 + PIT 宇宙 → L4 因子值面板。
- 字段契约唯一真源是 `backend/app/field_contract.py`：volume=股、amount=元、turnover_rate=百分比、symbol=CODE.EXCH。
- 自动更新链路：15:35 主管道只跑到 enriched；yearly / factor_values 需另跑 `scripts/split_yearly.py` + `build_factor_values_one.py`，这条缺口是已知风险。
- 操作手册见 RUNBOOK_R21：策略目标落地的完整命令序列。

## Summary

本页只是索引层：**结论与证据在源文件里**，本页不复述细节，只标出「哪一份是权威、哪一份已被取代」。源文件一律保持原样，不因 wiki 而改写。

## References

### 源文件

- [`ARCHITECTURE.md`](../ARCHITECTURE.md)
- [`README.md`](../README.md)
- [`RUNBOOK_R21.md`](../RUNBOOK_R21.md)
- [`cron_launchers/README.md`](../cron_launchers/README.md)

### 相关主题

- [[data-field-dictionary]]
- [[factor-recon]]
- [[invariants-and-caliber]]

- 返回 [[_index]]
