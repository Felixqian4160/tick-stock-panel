# ROUND R96 — backend 全量实测 + GAP 核实（2026-12-31）

> HEAD `6e97db5c`（本轮）｜ 分支 `feature/r28-build-optimize` ｜ PR #1 OPEN ｜ TSP v0.5.4 ok

## 1. backend 全量（本轮补跑，关键发现）

| 跑法 | passed | failed | skipped |
|---|---:|---:|---:|
| 开发 shell（带 PYTHONPATH） | 5938 | **15** | 14 |
| **干净 env**（`env -u PYTHONPATH -u PYTHONHOME`） | **5952** | **1** | 14 |

- 干净 env 结果与历史基线一致：**1 failed / 5952 passed / 14 skipped**（14:28）。
- 唯一 failed：`tests/test_strategy_library.py::test_worker_and_service_share_sources_and_keep_market_root`（本地 tmp 权限，既有、不阻塞）。
- **多出的 14 个失败根因 = 环境变量污染**：开发 shell 的 `PYTHONPATH` 指向 Hermes 的 venv → `capture_runtime` 读到 numpy **2.5.5**，而锁/venv 是 **2.4.6** → `RUNTIME_MISMATCH`（`tivelo_backtest/runtime.py:492`）。单测验证：`env -u PYTHONPATH` 后该测试 passed（27.99s）。
- 结论：**不是回归**；教训：backend 测试必须用干净 env 跑。

## 2. 本轮 GAP 变动

| 缺口 | 变动 | 证据 |
|---|---|---|
| GAP-T1 | **已核实关闭** | enriched 15 列全部已在面板；raw 的 11 列里 6 列未进面板 = `trade_date`/`ts_code`（源站列名）+ `vol`（源站手）+ `pre_close`/`change`/`pct_chg`（派生；实测 `pct_chg` 与 `close/pre_close−1` max 差 5e-5）→ 不新增因子 |
| GAP-D14 | **新增** | `kline_daily_raw` 停在 2026-12-14（4115 分区），`kline_daily` 到 2026-12-30（4127 分区）→ 落后 12 个交易日；raw sink 只在 tushare 被调用时落盘 |

## 3. 本轮核验

- `bin/verify` **211 PASS / 0 FAIL / 0 SKIPED**（HEAD `14db1edb`，本轮未改代码，仅改 md → wiki 已重建）
- pytest 1664 passed / 4 skipped（同上）
- 判据 32 项 **29 PASS / 3 GAPS / 0 FAIL**
- 因子定义 768 / effective 755（13 alias）/ 面板 552 / eval_v1 2304
- 验收包 21 份存在；面板证据 `all_ok True`

## 4. 10× / 工厂 / 委派（本轮未重测/未执行）

- **10× 本轮未重测**：R86 上限证据仍为最近有效上界（需 CAGR 80.06% / Sharpe 9.71，实测 max 1.390，差 7.0×）。
- **工厂三循环未执行**：用户 2026-12-30 裁定不接 cron；保持手动工具。
- **委派**：未委派（本轮为核验 + 缺口登记），覆盖率 0%；模型约定 Flash=DeepSeek Flash 1214 / Pro=deepseek v4.0 pro。
- 上游：ahead 198 / behind 65（84bce699），not_merged。

## 5. 下一轮任务

1. 干净 env 是 backend 测试的标准跑法（写入检查清单）。
2. GAP-D14 若需修复：确认 raw sink 触发条件（tushare provider 是否被每日调用）。
