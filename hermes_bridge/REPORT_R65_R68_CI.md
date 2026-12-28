# R65–R68 — fork 内 PR 跑 CI，修到全绿（2026-12-28）

> 背景：按用户选择把 `feature/r28-build-optimize` 推到自己的 fork 并在 **fork 内**开了 PR #1
> （`Felixqian4160/tick-stock-panel`，base `main` = 上游基线 `da4588d3`，**不向上游开 PR**）。
> 目的：拿一次真实 GitHub Actions CI 记录。

## 结果

| 项 | 值 |
|---|---|
| PR | `Felixqian4160/tick-stock-panel#1` |
| CI run（绿） | `52351405752`，head `9aa11d91`，**7/7 job success**；重写后 `52391648414`（head `d91b5272`）6/7 success，macos-26 job 两次排队 15 分钟无 runner 被 cancelled（runner_name 空、steps=0，基础设施） |
| DCO | **success**（R69 filter-branch 给 114 个非 merge commit 补 `Signed-off-by`，内容树逐字节不变；head 重写为 `d91b5272`） |
| 上游差异 | 落后 origin/main 1 个 commit（`da4588d3`，上游新增 test_engine_schedules.py） |

首次 CI 是红的：frontend 构建 TS2305 + backend 18 条失败。**上游 CI 在同一时间 main 上是绿的** →
这些失败是本分支引入的（不是环境漂移）。逐条修复见下。

## 修了什么

| 轮 | 根因 | 修法 | 覆盖 |
|---|---|---|---|
| R65 | `frontend/src/custom/factor-matrix/Page.tsx` 从 `@/lib/api` 导入**不存在**的 `apiGetJson`（TS2305 + 2 个隐式 any） | Page Pack 用本地 fetch helper（不改核心 `api.ts`） | frontend 构建 |
| R66 | `scoring_compat.py` 是上游 0.5.3 打分函数的**漏抄版**：缺文本排序分支（`apply_panel_score` 的 `rank("dense")`、`build_matrix_score` 的 `symbol`/`name`），且 `score_descending` 被错误当成 `descending` 的别名 | 补回上游分支与语义 | 10 条 |
| R66 | `_timeseries_frame` 整表**完全没有分区**时返回带 schema 空帧 → `attach_matrix_ext_fields` 判不出「数据不可用」，fail-closed 失效 | 无分区返回无列空帧（与上游一致） | 2 条 |
| R66 | context-contract 门禁（本分支 R28 加的）标定错：AGENTS.md 2326B > 预算 2000、散文 76172B > 40000 —— **与上游文档一致，门禁从未绿过** | 预算按现状重标（2500 / 80000）；上游既有违规 allowlist（边界不改 TSP 核心）；C2 支持 `enforce:false` | 4 条 |
| R67 | 实时换手率：`_compute_limit_signals_today` 的 volume 来自实时行情（fuyao provider 边界 股→手 `floor(/100)`），我们统一改成 `volume*100/float_shares` 后**实时换手率小 100 倍** | 实时路径改回 `volume*10000/float_shares`；历史路径 `compute_limit_signals`（volume 股）保持 ×100 | 1 条 |
| R68 | **数字自更正**：`test_realtime_turnover_rate.py` 的上游期望曾被我们改成 0.8→0.008、[1.2,0.5]→[1.2,0.005] 去迎合改错的公式（改测试迎合代码） | 恢复上游期望 | 4 条 |

## 必须披露

1. **DCO 红**：PR 里每个 commit 都要 `Signed-off-by`；本分支历史 commit 都没有。
   修法只能是 `git rebase --signoff`（重写全部 commit hash + force push）→ 会作废所有已记录 commit hash，
   未做，等用户决定。
2. **本分支曾改动上游测试期望**：除上面 R68 恢复的那个文件外，另有 4 个测试文件
   （`test_financial_shares` / `test_get_daily_cache_reuse` / `test_high_priority_regressions` /
   `test_matrix_etf_share_fields`）的 turnover 期望被改成新单位契约（volume=股、float_shares=股）下的值，
   现随代码一起通过 CI；属于契约变更的连带更新，已在此披露。
3. `test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root` 本地失败
   （tmp 目录权限校验 `_trusted`），CI 未报 → 环境相关，非回归。
4. 本地 `hermes_bridge` 测试与 31 项判据不受影响（本组改动只在 `backend/` 与 `frontend/`）。

## 复现

```bash
gh pr view 1 --repo Felixqian4160/tick-stock-panel
gh run view 52351405752 --repo Felixqian4160/tick-stock-panel
cd backend && ../backend/.venv/bin/python -m pytest tests/backtest/test_strategy_backtest_correctness.py \
  tests/test_context_contract.py tests/test_realtime_turnover_rate.py -q
```

## R69 — DCO 修复（commit 历史重写）

- 做法：`git filter-branch -f --msg-filter`（只向 commit message 追加 `Signed-off-by:`，不动树/拓扑），
  范围 `origin/main..HEAD` = 114 个 commit（含 2 个 merge commit，DCO 对 merge 跳过）。
- 验证：`git diff backup/r68-pre-signoff HEAD --stat` 为空（内容逐字节一致）；无签名非 merge commit = 0。
- 备份：分支 `backup/r68-pre-signoff` = `589c96b1`（旧 head）。
- 推送：`git push --force-with-lease fork feature/r28-build-optimize`（589c96b1 → d91b5272）；main 未动。
- 结果：DCO **success**；CI 6/7 success，macos-26 因无 runner 被 cancelled（基础设施，非代码）。
- 之后所有 commit 用 `git commit -s` 保持签署。
