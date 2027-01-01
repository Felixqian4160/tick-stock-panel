# R56 — 上游 v0.5.4 变更评估、隔离适配与合入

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
  （origin/main 是 HEAD 祖先、无冲突标记、保留 `*100` 且不再有 `*10000`、`VERSION=v0.5.4`）
  → `ok=true`。判据 ㉖ 已读它：**隔离适配+合入 已演练** → 仍 `PASS_WITH_GAPS`（cron 到点自动触发待首次）。

## 五、合入 / 回退（已合入）

用户 2026-12-28 批准后执行：

```
git merge trial/v054-merge --no-edit   →  merge commit f0593802
VERSION = v0.5.4
```

合入后验证：
- `hermes_bridge/tests`：**1568 passed / 5 skipped**
- backend 全量（14:04）：**31 failed / 5920 passed / 14 skipped / 1 xfailed**
  —— 与基线 `failed_ids` **逐条一致（新增 0 / 消失 0）**；passed 由 5853 → 5920 是上游新增 67 条
- backend 定向 10 文件：120 passed / 6 skipped
- `systemctl --user restart tsp.service` → `/health` 返回 **version 0.5.4 / status ok**；
  `/api/data/integrity` pending=0；`/api/kline/daily` 正常返回（末根 2026-12-25）

回退点与清理：
```bash
git reset --hard eb4007a0    # 合入前最后一个提交（R56 文档）
# 试验工作区与 trial/v054-merge 分支已删除
```

## 六、覆盖局限（未验证，不得写成通过）

- 合并后 backend 全量已跑（见上），**无新增失败**。
- worktree 隔离阶段用符号链接 `data/`/`out/`/`.venv`，环境不是独立副本（只读测试）。
- v0.5.4 的 quotes / monitor / auction 运行期行为改动**未在生产验证**（服务已起、接口通）。
- 冲突解决只做「公式二选一」，未写专门数值测试锁死 `_compute_limit_signals_today`
  的 `*100` 语义（既有 turnover 单测合并后仍通过）。
- **另外发现**：`tsp-update.service`（每日 05:35 跑 `update_tsp.sh`）连续 3 天 failed：
  `ERROR: 当前分支是 feature/r28-build-optimize，不是 main`。脚本有分支守卫，
  因此它没有动我们分支（无害）。未修（属项目外脚本 `~/quant/tsp/update_tsp.sh`）。

## 七、v0.5.3 搬包丢失的 T2 守卫补丁 → `t2_compat` 恢复（2026-12-28）

- 现象：用当前代码重建 2025 面板得 534 列，生产是 546 列，差 12 列
  （`uf_acad_p_season / uf_alph_alpha052_v2 / uf_alpha101_084 / uf_alpha_custom_kurt_filter /
  uf_gith_kurt21_returns / uf_gith_pvcorr_21 / uf_quan_buy_pressure / uf_quan_hf_pv_corr_21 /
  uf_talib_beta / uf_talib_correl / uf_talib_covar / uf_talib_linearreg_angle`）。
- 根因：v0.4.4 的本地补丁给 `packages/tivelo-backtest` 的 `py_expr.py` 加过
  `_WINDOW_METHODS += rolling_corr/rolling_cov/rolling_kurtosis/rolling_rank`、
  `_ROW_METHODS += month/.../arctan...` 和 `.dt` 命名空间例外；v0.5.3 搬进 pip 包后补丁遗失 →
  12 个因子被 E215 拒注册（注册数 1176，应为 1188）。
- 修法：新增 `backend/app/factors/t2_compat.py`（`app.factors` 包 import 时安装，幂等）：
  补回同一批**确定因果**的名字；对 `.dt` 类命名空间访问器用 AST 掩码后重跑**原守则**（不复制规则）。
- 验证：注册 1176 → **1188**（12 个全回）；重建 2025 面板 **546 列 / 194,097 行**，
  与生产逐值 **max diff 0.0**；PIT 网格 12 组全部 **543/543 列 · 0 差异**；
  `hermes_bridge/tests` **1582 passed / 5 skipped**；backend `test_factor_py_expr.py + test_factor_dsl.py` 74 passed；
  TSP 服务重启后 `/api/factors` 1188。
- 回归测试：`hermes_bridge/tests/test_r56_t2_compat.py`（5 条：12 条可编译 + 守卫不放水）。
- backend 全量回归（compat 之后，13:57）：**31 failed / 5920 passed / 14 skipped**，
  与基线 `failed_ids` 逐条一致（新增 0 / 消失 0）。
