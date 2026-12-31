# ROUND R101 — 2026 factor_values 被重建丢列（GAP-D18）+ 恢复

## 1. 现象（本轮实测）

- 16:31 盘后管道（job `207299d6ab`，succeeded）之后，**16:33** `data/factor_values/2026.parquet`
  从 **552 列 → 546 列**，缺 6 列：`uf_val_ep` `uf_val_bp` `uf_val_sp` `uf_val_dy`（R80）、
  `uf_fin_ocf_ratio` `uf_fin_accrual_inv`（R93）；同时 R99 回填的 `uf_idio20` / `uf_gith_resmom_6m` 又变回全空。
- 触发者：**未定位**（backend 日志 16:33 无任何写入记录；管道阶段列表里没有 factor_values 重建阶段；
  backend 代码里 `rebuild_latest_year` 只有自引用）。→ 记为 **GAP-D18**（未知触发者，风险）。
- 后果：`bin/verify` 的 R16B 数据契约 **FAIL**（`2026 factor_values schema mismatch: cols=546 expected=552`）→ verify 210/1。

## 2. 修复（R101）

- `scripts/r101_restore_2026_cols.py`（只针对 2026）：
  1) 价值 4 列 ← `data/research/r35_daily_basic/year=2026.parquet`（`trade_date` 是 YYYYMMDD，需转 ISO）
  2) 财务 2 列 ← 复用 r93 的 PIT 口径（announce_date 后 T+1，最新报告期）
  3) `uf_idio20` / `uf_gith_resmom_6m` ← 复用 r99 的 compute（2025 暖机）
- 结果：**552 列**，非空：ep 165,904 / bp 182,068 / sp 181,871 / dy 159,703 /
  ocf 189,760 / accrual 189,760 / idio20 191,871 / resmom 183,559。
- 备份 `.backups/r101_restore_2026/`；其它列 hash 校验不变。

## 3. 门禁

| 项 | 结果 |
|---|---|
| `data_structure_contract --check` | **PASS**（修前 FAIL） |
| `bin/verify` | **211 PASS / 0 FAIL / 0 SKIPED**（修前 210/1） |
| pytest | 1664 passed / 4 skipped |
| ruff | All checks passed |
| backend 全量（干净 env） | **1 failed / 5952 passed / 14 skipped**（本轮实测，与上轮一致） |
| eval_v1 | 重跑（2304 行）；oos stats / dict merge / dict chain / wiki 全 rc=0 |

## 4. 风险与下一步

- **GAP-D18**：日常管道（或某触发者）重建 2026 会把研究侧加列清掉 → **需要持久化方案**：
  把 6 列登记进 TSP 侧因子注册（`data/user_data/custom_factors/*.json`）或加 post-rebuild 补列钩子；
  本轮只做了一次性恢复。
- 本轮 10× **未重测**（R86 上限证据仍为最近有效上界）；工厂三循环未执行（用户裁定不接 cron）。
