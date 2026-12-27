# R56 — 上游 v0.5.4 变更评估与隔离适配（**未合入**）

## 一、检测（r48_daily_sync.py，2026-12-28）

```
分支 feature/r28-build-optimize @ 8f5326b9 | fetch_ok=True
上游 origin/main @ 7cfa5226 | ahead 74 / behind 5
影响模块： {'前端': 29, '后端测试': 22, '后端其它': 12, '其它': 8,
           'API 契约': 4, '文档': 4, '策略引擎': 3}
契约测试 rc=0 ；breaking_candidates = []
结论：not_merged —— 上游领先 5 个 commit / 82 个文件变更 → 按纪律不自动合并
```

上游 5 个提交：`b519d7fe` edit readme · `b1515950` Improve auction charts and data
sync feedback · `72b1530c` Fix quotes, alerts, and intraday charts ·
`0019dd2d` Prepare v0.5.4 release · `7cfa5226` Refresh Windows package metadata。

## 二、影响评估（merge-base 56a0b785 → origin/main）

backend/app 19 个文件 +237/−198。主要：`quote_service.py` 153 · `indicators/pipeline.py` 55
· `strategy/monitor.py` 40 · `api/kline.py` 28 · `api/settings.py` 23 ·
`regime_builder.py` 21 · `capability_set.py` 20 · `fuyao/provider.py` 17 · `cache_mixin.py` 12。

**关键判断**：`backtest/strategy.py`、`factors/dsl.py` **没动** → 我们的
`scoring_compat` monkeypatch 调用点、DSL 算子修复都不受影响。
双方都改的只有 3 个文件：`api/backtest.py`、`indicators/pipeline.py`、`strategy/engine.py`。

⚠ **别被 `git diff HEAD..origin/main` 骗**：它会把 `scoring_compat.py`、`field_contract.py`、
`factor_values_build.py`、`plugins/tushare/provider.py` 显示成「被删除」——
那是相对方向的假象。用 `git cat-file -e 56a0b785:<file>` 证实这 4 个文件在 merge-base 里
**不存在**（是我们本地新增、已提交的），上游没有删它们。

## 三、冲突（唯一一处，语义冲突）

`backend/app/indicators/pipeline.py` 的 `_compute_limit_signals_today` 换手率：

| 侧 | 公式 | 守卫 |
|---|---|---|
| 本地 HEAD | `volume * 100.0 / float_shares` | `float_shares > 0` |
| 上游 v0.5.4 | `volume * 10000.0 / float_shares` | `is_finite() & > 0` |

**解决**：取上游的 `is_finite` 守卫 + 保留本地 `*100`（`volume` 契约是「股」，
`float_shares` 也已换算成股；`*10000` 是万分比旧公式）。其余文件全部自动合并。

## 四、隔离适配（worktree，不动主工作区）

- 工作区 `.worktrees/merge_v054`，分支 `trial/v054-merge`，merge commit `531f8678`
  （两个父：`8f5326b9` + `7cfa5226`）。
- 验证：
  - `hermes_bridge/tests`：**1567 passed / 6 skipped / 0 failed**
    （比主分支多 1 个 skip：`test_r54` 在 worktree 里找不到 `backend/.venv`，环境差异）
  - backend 定向 10 个文件（regime_builder / realtime_turnover_rate / realtime_mode /
    quote_service_boot_check / kline_sync_sdk_deadline / daily_pipeline_minute_gate /
    chart_indicators / high_turnover_strategy / backtest_stream_date_guard /
    backtest_warmup）：**120 passed / 6 skipped**
  - 本地契约未丢：`scoring_compat` 导入 2 处、`attach_extensions` 10 处、`ts_rank`、
    `ts_argmax`、`field_contract`、`factor_values_build`、`api/backtest` 的 `start_date` 守卫
- 机器证据：`out/r56_v054_merge.json`，由 `scripts/r56_upstream_merge.py` 核对
  （trial 分支 2 父且含 origin/main、无冲突标记、保留 `*100` 且不再有 `*10000`）→ `ok=true`。
  判据 ㉖ 已读它：**隔离适配 已演练**，但**合入/回退 待人工** → 仍 `PASS_WITH_GAPS`。

## 五、合入 / 回退

```bash
# 合入（由人决定；本脚本从不执行）
cd /media/felix/f/quant/tsp/tick-stock-panel
git merge trial/v054-merge          # 或 cherry-pick 531f8678
# 回退点
git reset --hard 8f5326b9
# 清理试验工作区
git worktree remove .worktrees/merge_v054 && git branch -D trial/v054-merge
```

## 六、覆盖局限（未验证，不得写成通过）

- **合入未做**：主分支仍是 `8f5326b9`（v0.5.3 + 本地补丁），㉖ 仍 PASS_WITH_GAPS。
- 合并后 **backend 全量没跑**（只在 worktree 跑了定向 10 文件 120 条）；14 分钟那套
  需要合入后再跑一次才能说「无新增失败」。
- worktree 里的 `data/`、`hermes_bridge/out/`、`hermes_bridge/.venv` 是**符号链接**到主树，
  不是干净副本 —— 测试读到了生产数据（只读），但这也意味着环境不是独立的。
- v0.5.4 改了 quotes / monitor / auction 的运行期行为，**未在生产验证**。
- 冲突解决只做了「公式二选一」，未写专门测试锁死 `_compute_limit_signals_today` 的
  `*100` 语义（既有 turnover 单测在合并后仍通过，但未覆盖该 today 路径的数值断言）。
