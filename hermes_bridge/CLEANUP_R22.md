# R22 残留物清理清单（2026-12-24）

> 口径：先分类 → 可审计 → 可恢复。`data/**` 与 `MagicMock/` 均为 **git-ignored**，
> 因此**不能用 `git rm` 回滚**；所有删除前一律 `tar` 归档到 `data/_archive/`。
>
> 必须保留（不可删）：数据快照、基线结果、复现证据、测试夹具、测试、文档、许可证、锁文件、版本控制历史、必要缓存。

## 一、已执行

| # | 路径 | 类型 | 大小 | 判定 | 理由 | 回滚 |
|---|---|---|---|---|---|---|
| 1 | `MagicMock/` | 测试 bug 产物 | 1.2 MB（225 目录 / 77 parquet） | **已删除** | `MagicMock.__fspath__()` 返回 `'MagicMock/<name>/<id>'` 相对路径，`Path(mock)` 不报错 → 分钟分区被静默写进仓库根。已加源码校验 + 5 条回归测试 | `tar -xzf data/_archive/cleanup_magicmock_20261224.tar.gz` |

## 二、已执行（本轮）

| # | 路径 | 类型 | 大小 | 判定 | 理由 | 回滚 |
|---|---|---|---|---|---|---|
| 2 | `data/logs/backend.log.2` `backend.log.3` | 轮转旧日志 | 12 MB | **已删除** | `RotatingFileHandler` 已自动轮转，`.2/.3` 是 12-15 与 12-22 的历史段 | `tar -xzf data/_archive/cleanup_logs_20261224.tar.gz -C data/logs` |
| 3 | `data/backtest_runs/*.json`（mtime > 7 天） | 旧回测输出 | 约 640 MB / 5,375 个 | **已删除**（实测现剩 133 个近期） | 回测 JSON 只存 config/stats（不存 equity_curve/trades），代码内无保留策略 | `tar -xzf data/_archive/cleanup_backtest_runs_old_20261224.tar.gz` |

## 三、保留（明确不动）

| # | 路径 | 大小 | 判定 | 理由 |
|---|---|---|---|---|
| 4 | `data/factor_values/` `data/factor_values_mid/` `data/yearly/` `data/kline_daily*/` `data/adj_factor/` `data/instruments/` `data/ext_data/` `data/financials/` | 约 15 GB | **保留** | 数据快照 / 生产面板，指标口径的载体 |
| 5 | `data/cache/factor_columns/` | 15 GB | **保留** | 生产代码 11 处引用 + 8 处测试引用，物化因子缓存（有文件数上限，自清理） |
| 6 | `data/backtest_filter_data/` | 4.3 GB | **保留** | 生产代码引用（content-hash 缓存），删后每次回测重算 |
| 7 | `data/_archive/` | 3.2 GB | **保留** | 这是回滚机制本身 |
| 8 | `data/research/window_panels_20261215/` | 18 GB | **待确认** | 生产/测试 0 引用，但被 12+ 研究脚本与 `hermes_bridge` 复现脚本引用 → 属**复现证据**，删了历史研究不可复现 |
| 9 | `data/research/window_variants_20261212/` | 5.8 GB | **待确认** | 同上（11+ 脚本引用）；且记忆中标注为旧 610 列口径，需重建后才能复现投票策略 |
| 10 | `data/research/factor_matrix_lb/` | 2.0 GB | **保留** | 生产代码 1 处引用 |
| 11 | `hermes_bridge/out/` | 7.3 GB | **逐项保留** | 含基线结果与复现证据（`result_r5.json`、`r22_*.json` 等）；其中 `d_panel_w20/`(2.3G)、`ref_panel_rebuilt_w20/`(1.8G)、`variants_r20_813/`(1.4G)、`d_panel_w20_813/`(844M) 是面板中间产物，**删除会使对应轮次不可复现** → 保留 |
| 12 | `hermes_bridge/` 其余（scripts/tests/registry/docs） | 约 8 MB | **保留** | 本轮交付物与回归测试 |
| 13 | `screenshots/` `gui-test-screenshots/` | 18 MB | **待确认** | 12-08 的历史截图，非证据也非代码，体积小，删收益低 |
| 14 | `evidence/` `research/` `examples/` `docs/` | 约 0.3 MB | **保留** | 证据/文档/复现示例 |
| 15 | `scripts/`（110+ 未跟踪研究脚本） | 1.7 MB | **保留** | 体积小（1.7 MB），且是历史研究的复现入口；删收益远小于复现价值 |

## 四、结论

- **可立即释放**：约 660 MB（`MagicMock/` + 旧日志 + 7 天前回测 JSON）
- **最大待确认块**：`data/research/window_panels_20261215`(18G) + `window_variants_20261212`(5.8G) = **23.8 GB**，删了会牺牲历史研究的可复现性，需你裁决
- **不清理理由**：`data/cache/factor_columns`(15G) 是生产引用缓存，删了拖慢而非破坏；`hermes_bridge/out`(7.3G) 是基线证据
