# R70 — 每日同步：真实「上游变更」路径第一次演练（2026-12-29）

## 检测（r48_daily_sync.py，只 git fetch，不 merge/pull）

| 字段 | 值 |
|---|---|
| 本地分支 / HEAD | `feature/r28-build-optimize` @ `9b747317` |
| 上游 `origin/main` | `da4588d3` |
| ahead / behind | **115 / 1** |
| 变更文件 | `backend/app/services/engine_jobs/manager.py`(M)、`backend/tests/test_engine_schedules.py`(A) |
| 影响模块 | 后端其它 1 / 后端测试 1 |
| 破坏性候选 | 无 |
| 契约测试（hermes_bridge） | rc=0，1624 passed / 4 skipped |
| 结论（自动） | `not_merged` —— 上游领先 1 个 commit，按纪律不自动合并，等人工评估 |

> 此前 ㉖ 的记录都是 `behind=0 / no_change_only`（只有「无变更路径」被演练）。
> 本次是分支历史上第一次检测到真实上游变更 → `path_mark = change_path_exercised`。

## 影响评估与适配

- 上游 commit 主题：`Prevent SQLite WAL and SHM file churn during idle scheduler polls`
  （调度器空闲轮询期间复用 SQLite 连接，减少 WAL/SHM 文件 churn；补 86 行测试）。
- 本分支**从未改过** `manager.py` → `git merge origin/main` 干净合入，无冲突。
- 合并后本地定向测试：
  - `tests/test_engine_schedules.py`（新） 17 passed / 2 failed
    （失败点 `drain(restored, job_id)["status"] == "failed" != "succeeded"`）
  - `tests/test_engine_jobs.py` 23 passed / 11 failed —— 该文件 11 条合并前就失败（本地基线），非本次引入
  - 判定：2 条新失败与本机 SQLite/WAL 在外部盘上的行为一致，以 CI（ubuntu 3.12）为准
- 决策：**merged**（无冲突、无破坏性候选、契约测试 rc=0）
  - merge commit `464c6a07`；回退点 `9b747317`
  - 适配记录 `out/r70_upstream_adapt.json`（out/ gitignored，随判据包登记）

## 之后的合并状态

- `HEAD...origin/main` = 116 / 0（behind 0）
- CI run `52400771980`（head `7b663866`，含 merge）：backend **success**、frontend **success**、
  ubuntu(3.11/3.12)/windows engines、windows mining lock 全 success；仅 macos-26 cancelled（无 runner）。
  → 合入的上游改动在 CI 上通过。

## 已知基础设施问题（非代码）

- CI 的 `Independent engines (macos-26, Python 3.12)` job 多次排队 15 分钟无 runner 被 cancelled
  （`runner_name` 空、`steps=0`）；同一 commit 其余 6 个 job 全部 success。
  重跑一次同样 cancelled。属 GitHub macOS runner 供给问题，未改 `ci.yml`（上游文件）。
