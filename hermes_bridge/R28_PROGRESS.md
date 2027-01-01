# R28 进展（截至 2026-12-25 12:0x）

分支 `feature/r28-build-optimize`，基线 tag `baseline-r28-20261225`，HEAD `45c7d48b`。

## 已完成

| # | 项 | 证据 |
|---|---|---|
| 1 | P0 基线固化 | `hermes_bridge/out/r28_baseline.json`；LOC backend/app 135,536 / tests 121,271 / bridge 35,157；面板 17 年 × 546 列；registry 762 条（effective 749）；策略 858 / 信号 21 |
| 2 | 服务可运行 | `/health` 200（v0.5.3）；warmup 3416.2s → **4.2s** |
| 3 | 残留物清理 | ext_data 74→4 表（2.0GB→26MB）、信号 127→21、策略 911→858；工具 `scripts/r27_archive.py`，**双向往返还原已实测** |
| 4 | 字典单位修正（P0 正确性） | `change_pct`/`amplitude` 由「%」→「比例」（实测与 `close/prev_close-1`、`(H-L)/prev_close` 最大差 0.0）；`financials_shares.float_shares` 由「股」→「万股」（600519: 125008.1601 vs instruments 1250081601.0） |
| 5 | 机制修复：redundancy 持久化 | registry 从 0 条恢复到 **292 条**；根因是只写 `out/` 不写回真相源 |
| 6 | 回归测试 | 新增 `test_r28_unit_semantics.py`（4 条，对真实数据断言）；3 条硬编码快照断言改为不变量交叉校验 |
| 7 | 版本管理 | 分支 + commit（732 文件 / 167k 行）+ 基线 tag |
| 8 | 委派审计 | 字典审计（Flash，已验收）；架构文档（首次失败，已重派） |

## 测试基线

```
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python -m pytest hermes_bridge/tests -q
1247 passed, 4 skipped, 19 warnings in 8.71s
```

## 未完成 / 阻塞

| 项 | 状态 |
|---|---|
| `hermes_bridge/ARCHITECTURE.md` | 首次子代理跑了 1109 s 未落盘（验收不通过）；已收紧为「先写骨架、≤40 次工具调用」重派，等待返回 |
| 因子/字段字典 12 项字段缺口 | 审计已出 16 条缺口（A1–A8 结构性、B1–B13 数据/值错误），未开始补 |
| ≥10 条候选策略 + 多重比较校正 | 未开始 |
| 核心生产 LOC 降 1/2 | 与「接口化 + 不删功能」冲突，按优先级只报不做 |
| 样本外收益/Calmar 10× | 已证结构性不可达（Calmar 上限 ≈2.3），见 `R22_INVARIANTS_AND_BASELINES.md` §6.1 |

## 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python -m pytest hermes_bridge/tests -q
backend/.venv/bin/python hermes_bridge/scripts/r28_baseline.py
backend/.venv/bin/python hermes_bridge/scripts/r27_archive.py inventory
curl -s http://127.0.0.1:3018/health
```
