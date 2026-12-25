# 检查清单 — 已踩过且永久规避的坑

> 规则：同一错误纠正 2 次后写入本文件，后续任务开工前先扫一遍。
> 每条必须写「现象 → 根因 → 规避动作」，只写能直接执行的动作。

## 1. 回测「复现」其实跑错区间（2026-12-25，差点误判成回测退化）

- **现象**：按 `data/backtest_runs/<id>.json` 的 config 重跑，结果从 −9.11% 变成 −44.74%，
  差点判定「加因子导致策略退化」。
- **根因**：把 `start`/`end` 改写成 `start_date`/`end_date`。API 的 Pydantic 模型
  默认 `extra="ignore"`，**未知字段被静默丢弃**，回测落回默认区间且不报错。
- **规避动作**：
  1. 重跑一律 `body = dict(record["config"])` **原样透传**，只额外加 `force`。
  2. 跑完**立刻读新落盘记录的 `config.start`/`config.end`**，与原记录比对；
     不一致就说明口径被改写，结果不可用于归因。
  3. 服务端已加守卫：传 `start_date`/`end_date` 直接 422。
- **回归测试**：`tests/test_r22_backtest_replay_keys.py`

## 2. 直接调私有构建函数会产出残表（2026-12-25）

- **现象**：直接调 `factor_values_build._build_factor_values()`，2025 年被覆盖成 120 列残表。
- **根因**：该函数是私有的，前置条件「因子已注册」由公共入口负责；
  跳过 `_ensure_factors_registered()` 后因子池只有 178 个。
- **规避动作**：只用 `rebuild_latest_year()` / `rebuild_all_years()` /
  `hermes_bridge/scripts/r22_rebuild_factor_values.py` 这三个入口。
  若必须调私有函数，先显式 `_ensure_factors_registered(data_dir)` 并打印
  `len(all_factors())` 与目标年应有列数比对。

## 3. 字典生成链缺一步就丢内容（2026-12-25）

- **现象**：只跑 `r16_dictionary.py --rebuild-defs` 后，`legacy_2010_2018`、
  `merged_aliases`、`redundancy` 全丢，4 个测试变红。
- **根因**：这三段由后续脚本各自追加，不是 dictionary 一步生成。
- **规避动作**：改因子池后必须按顺序全链重跑：
  ```
  r16_dictionary.py → r16_factor_legacy.py → r17_corr_merge.py
  → r16_data_audit.py → r16_field_dictionary.py
  ```
  且**不要**用 `--rebuild-defs`（会从源头重算、丢掉手工维护字段），
  改为「恢复真相源 + 精准补条目 + 全链重跑」。

## 4. 备份目录不能放进 `data/`（2026-12-25）

- **现象**：字段字典表数从 88 跳到 89。
- **根因**：备份 parquet 放在 `data/_archive/` 下，被数据审计当成新表扫进去。
- **规避动作**：大体积备份放 `<repo>/.backups/`，不放 `data/` 内。

## 5. 不要凭印象填字段字典的公式（2026-12-25）

- **现象**：给 `uf_acad_v_bm` 补字典时写了 `1/pb_latest`，真实是 `pb_latest / close`。
- **根因**：凭记忆填写，没回读 `data/user_data/custom_factors/<id>.json`。
- **规避动作**：字典里的 formula 必须从因子定义 JSON 原文拷贝，不得手写。

## 6. 临时盘是 tmpfs，大文件要放大盘（2026-12-25）

- **现象**：`cp` 到 `/tmp` 报「超出磁盘配额」。
- **根因**：`/tmp` 是 16 GB tmpfs，备份 9 GB 后余量不足。
- **规避动作**：大文件临时/备份一律走 `/media/felix/f/...` 或 `<repo>/.backups/`。

## 7. 字典链路顺序错一步，`redundancy` 就永久丢失（2026-12-25）

- **现象**：重跑 `r16_dictionary.py --rebuild-defs` 后，`factor_api.redundancy_map()` 返回 `{}`，
  `test_r17_merge.py` 两条失败；registry 762 条 `redundancy` 全为 0，而 `out/` 里仍有 292 条。
- **两层根因**：
  1. `redundancy` 由 `r16_factor_audit.py` 产出、被 `r16_dictionary.py` 读取 ——
     **审计必须排在字典之前**，我原来的链路里没有 `r16_factor_audit`。
  2. `r16_dictionary.py` 只把 `redundancy` 写进 `out/*.json`，没写回
     `registry/factor_definitions.json`；而 `factor_api` 读的是 registry。
     `--rebuild-defs` 重建 registry 时该字段被静默抹掉。
- **规避动作**：正确链路（缺一不可）：
  `r16_factor_audit → r16_dictionary → r16_factor_legacy → r17_corr_merge →
   r19_merge_tv_dups → r16_data_audit → r16_field_dictionary`；
  且 `r16_dictionary.py` 必须把 `redundancy` 持久化回 registry（已修）。

## 8. 测试不得硬编码会随面板扩张漂移的快照数字（2026-12-25）

- **现象**：面板从 538 列扩到 546 列后，`test_r17_merge` / `test_r19_checks` 里写死的
  `754 / 743 / 294 / 3880 / len(am)==11` 全部误报回归 —— 没有一行代码变坏。
- **根因**：base 因子从 102 涨到 110；|ρ| 阈值在更大面板上多合并 2 对，alias 从 11 变 13。
  另外 `r19_fixed.json` 被当成「冻结历史证据」断言，但它每次重跑都会被脚本重写。
- **规避动作**：断言**不变量**而不是数字：`effective == total - alias`、
  `before.total == after.total`、`alias_map` 与 `r19_fixed.json` 的 pairs 交叉校验、
  `redundancy` 边数 == 审计对数 ×2。历史快照数字写进 docstring 作记录。

## 9. 单位双轨：同名字段在不同表里单位不同（2026-12-25）

- **现象**：字典把 `float_shares` 一律标「股」，但 `financials_shares` 存的是**万股**。
  实测 600519.SH：`shares=125008.1601` vs `instruments=1250081601.0`，差 1e4。
- **同时确认**：`change_pct` / `amplitude` 是**比例**不是百分数
  （实测与 `close/prev_close-1`、`(high-low)/prev_close` 最大差 0.0）。
- **规避动作**：字典生成器加按表覆盖表 `TABLE_COLUMN_OVERRIDES`；
  回归测试 `hermes_bridge/tests/test_r28_unit_semantics.py`（4 条，直接对真实数据断言）。
