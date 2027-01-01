# R22 单位契约 / 不变量 / 基线口径

> 本文档对应指令：正确性与不变量优先，逐条证明或给反例，反例转回归测试。
> 全部数字可在本机复现，命令见 §5。

## 1. 不变量清单（含证明或反例）

| # | 不变量 | 证据 | 状态 |
|---|---|---|---|
| I1 | `volume` 单位 = **股**（非手） | 2026-12-22 全池 5,575 行 `amount/(volume*close)` 中位 1.0082；600519 单行 3,748,828 × 1530 = 57.4 亿 ≈ amount 56.85 亿 | ✅ 证明 |
| I2 | `turnover_rate` = `volume(股)*100/float_shares(股)` | 000001.SZ 2026-12-22: 143,612,088×100/19,405,684,991 = 0.740% | ✅ 证明 |
| I3 | `financials/shares.float_shares` 单位 = **万股** | 600519 = 125,008.16 万股 = 12.5 亿股；000001.SZ = 1,940,568.5 万股 = 194.06 亿股；601398 = 26,961,221.3 万股 = 2,696 亿股（工行流通股本） | ✅ 证明 |
| I4 | 因子面板 `turnover_rate` 必须与同日 enriched 逐位一致 | **反例（已修）**：修复前 000001.SZ 2026-12-22 面板 74.005 vs enriched 0.740052（×100） | ✅ 已修 + 回归测试 |
| I5 | 因子注册失败必须显式可见，不得静默丢因子 | **反例（已修）**：`ts_sma` 只登记在 `_CHART_OPERATORS`，因子层 `OPERATORS` 漏登记 → uf_gtja_024/067/068/079/102/151 六个因子 E002 静默消失（717 → 725） | ✅ 已修 + 回归测试 |
| I6 | `patches/*.patch` 必须能在干净 HEAD 上依序重放，且反向校验（`git apply -R --check`）通过 | **反例（已修）**：0008 的 `new file` hunk 与 untracked 的 `scoring_compat.py` 冲突 → 整条 patch 原子失败（`__init__.py` 的 import 也进不去）→ `update_tsp.sh` 每轮 `die` 回滚 | ✅ 已修 |
| I7 | enriched 重建必须与原生 `compute_enriched` 逐位一致 | 300 只 × 12 个跨年日期 × 15 列 → **12/12 identical** | ✅ 证明 |
| I8 | 因子 DSL 窗口只向后看（无未来函数） | `_check_call` E005 拒绝 `ts_delay` 负 shift；E215 拒绝无法证明只用历史的 python 表达式 | ✅ 证明（守卫会误杀，见 §4 风险） |
| I9 | 被 E215 拒收的 rolling_corr/cov/rank/kurtosis/arctan 因子必须实证无前视，才允许装注册兼容补丁 | 截断不变性（`r22_causal_check.py`，2018 年 60 只 × 243 天）：**9 个可评估因子全部逐位不变**，0 个随未来数据变化；另 3 个依赖中间因子 `uf_mid_*`（不在 enriched）无法评估 | ✅ 证明（9/9 通过） |
| I10 | turnover_rate 的 uniform 缩放不改变基于 rank / log-比值 的因子结论 | 5 个引用 `turnover_rate` 的自定义因子全部是 `rank(turnover_rate)` 或 `log(amount*100/turnover_rate)`；横截面 rank 对 uniform 缩放不变，`log(c·x)=log x+const` 对 rank 也不变 | ✅ 证明（grep 5/5） |
| I11 | 离线研究报告的业绩必须能指认「哪个 ext 表 + 哪个策略 + 哪些参数」复现，否则不得与引擎结果并列 | **反例**：`dyn_ic_score` 表 `config.json` 的 label 是 `四维度Q30交集`/`dims4_q30_score`（票数 0–4 离散分），而 R5 冠军用的是 w20-ICB-K25-L120 连续分 → 引擎实跑 +5.46%/−32.44%，离线报 +15.54%/−6.80%，**两者不是同一信号源** | ⚠️ 反例（已披露，见 `R22_OOS_PREREGISTRATION.md` §6.0/6.2） |
| I12 | 引擎回测结果必须连同 `initial_capital` 一起报告，否则不可复现 | **反例**：同一策略同一 M=30，本金 1M 得 +5.46%/−32.44%（暴露 0.929），本金 1 亿得 **+2.76%/−36.46%**（暴露 0.995）——差 2.70pp 年化、4.02pp 回撤。根因是每格预算 `equity/max_positions` 与整手取整：1M/30 = 3.3 万/格，高价股买不满；1 亿/30 = 333 万/格才够。 | ⚠️ 反例（已在预注册 §6.0 固定本金 1 亿） |
| I13 | 任何「按 IS 选参」的参数必须报告 **IS 与 OOS 表现的一致性**；若秩相关为负，则该参数不可用 | **反例**：`max_positions` 的 IS Calmar 与 OOS Calmar **秩相关 = −0.700**（IS 最优 M=30 → OOS Calmar 0.080 为最差；OOS 最优 M=200 在 IS 排第 4） | ⚠️ 反例（M 调参路线判伪） |
| I14 | 回测结果必须连同**数据快照指纹**（关键数据目录的 mtime+size 摘要）一起记录；不同快照的结果不得放在同一张表里比较 | **反例（实测）**：同一配置 M=100 / OOS 2025-01-02~2026-11-13，盘前维表同步（`data/instruments` mtime 09:12）前后各跑一次 → **+18.58%/−19.95%** vs **+3.99%/−31.02%**（CAGR 差 **14.59pp**、MDD 差 11.07pp，笔数仅差 1）。引擎本身是确定的：固定快照下连跑 3 次逐位相同（final_equity 均 107,254,721.14，见 `r22_determinism.py`） | ⚠️ 反例（已修：所有回测脚本必须带指纹 + `force=1`） |
| I15 | 扩展表列注入必须按「所需日期」裁剪；`compute_enriched` 的耗时不得随**生产 `data/ext_data` 的分区数**线性增长 | **反例（实测）**：`compute_signals` 调 `attach_ext_columns(names=None)` → 遍历全部 74 张 ext 表 / **126,021 个分区 / 2.0 GB**，而 enriched 只存 15 列且**不含任何 `ext_*`/`signal_*`**。3 天的帧单次冷调用 **84.90 s** → `tests/test_data_integrity_api.py` 的 repair job 超过 3 s 死线（2 failed）。**修复（只做日期裁剪 + 批量读，不碰列集合）后 1.83 s（58.7×）** | ✅ 已修（`test_r22_ext_partition_trim.py`） |
| I17 | **`compute_signals` 的 ext 列注入不得按「自定义信号依赖」过滤** —— 该帧被评分/叠加/因子回测复用 | **反例（独立审计在真实数据上复现）**：曾按信号依赖过滤，实测 `ext_dyn_ic_score_score` 等生产评分列被丢弃 → `apply_panel_score` 对取不到值的因子**静默剔除** → 评分塌陷为 **全 0（min=0 max=0）**，无任何告警；2018 窗口还丢 103 个 `signal_*` → `engine.py:487` 抛 `ValueError("回测字段依赖未生成")` | ✅ 已修（回滚 + 删死代码 + `test_r22_ext_column_visibility.py` 6 passed） |
| I18 | 区间无分区时，「列存在但全 null」与「列不存在」是两种不同语义，不得混淆 | **反例**：按日期裁剪后，2019 年前窗口对 70 张 2019 起才有的 ext 表返回空 DataFrame → 列根本不 join，实测 2018 窗口 0 个 ext 列（旧代码 119 个）。但**表从未有过数据**时上游契约是「不产列、引用方按缺列降级」。两者必须区分：表有数据但不在本区间 → 产「有列、零行」帧；表从未有数据 → 不产列 | ✅ 已修（`_has_partitions_outside` + `_empty_frame_with_fields`） |
| I19 | 扩展帧缓存**不得按日期范围分键**（会把缓存切片、重复读盘），只允许**超集复用**；但**复用前必须校验签名** | **反例 1（我本轮自己引入的退化）**：给缓存键加 `date_lo/date_hi` 后，全量重建的 6 个 symbol 批日期区间不同 → 同一张表被切成 3 套缓存、重复读 3 次（帧缓存条目 69→138→207），端到端 **214 s**。修法：键去掉日期范围，值 `(已读区间, 签名, 帧)`，命中用 `_range_covers()` 单向判定（超集安全：join 是 `(symbol,_ext_date)` 等值）。<br>**反例 2（去掉签名后立刻被抓）**：只判区间覆盖、不验签名 → ext 分区被原地改写后仍返回旧值，`test_matrix_ext_fields.py::test_cached_matrix_attaches_current_ext_data_despite_other_removed_dependency` 失败（得 15.0 应 35.0）。**区间覆盖 ≠ 数据新鲜** —— 两者都要判 | ✅ 已修（`test_wide_then_narrow_call_reuses_frame` / `test_narrow_then_wide_call_reads_more`；矩阵缓存测试 53 passed） |
| I20 | **重建路径**可跳过 ext join，**评分/回测路径不可** —— 二者由 `attach_extensions` 显式区分 | **证明**：`ENRICHED_STORAGE_COLS` 15 列不含任何 `ext_*`/`signal_*`，扩展表 join 结果 100% 被 `_select_storage_cols` 丢弃 → 跳过对落盘逐值等价（实测 4122/4122 分区相同）。**反例（若误用到评分路径）**：见 I17，评分列被丢 → 评分塌陷全 0。故 `run_pipeline`/增量/修补三处传 `False`，其余（实时行情、指数/ETF、回测、修补）保持默认 `True` | ✅ 已修（`test_r22_skip_ext_join.py` 3 passed） |
| I16 | `store.data_dir` 必须是真实路径；`Path(MagicMock)` **不会报错**，会静默产生相对路径并把文件写进 CWD | **反例（实测事故）**：测试把 `repo.store` 配成未设 `data_dir` 的 `MagicMock()` → `_minute_dir_for()` → `Path(mock)` → `MagicMock.__fspath__()` 返回 `'MagicMock/<mock name>/<id>'`（**相对路径**）→ 分钟分区被静默写入仓库根目录 `MagicMock/`，累积 **225 个目录 / 77 个 parquet / 1.2 MB**，且被 `.gitignore` 吞掉，长期无人发现 | ✅ 已修（`minute_mixin._minute_dir_for` 显式校验类型；回归测试 `test_r22_mock_data_dir_guard.py` 5 passed） |

## 2. 基线 / 候选指标表

| 指标 | 基线 | 当前 | 倍数 | 判定 |
|---|---|---|---|---|
| **回测范围** | OOS 2025-01-01~2026-12-16（离线，813 池） | 引擎 OOS **2025-01-02~2026-11-13**（ext 表覆盖上界），813 池，451 交易日 | — | ⚠️ 引擎口径短 40 天，已在预注册说明 |
| enriched 全量重建耗时 | **225.4 s**（HEAD 代码 · 同一 data_dir · 写入 4122 分区） | **40.9 s**（同口径） | **5.51×** | ❌ 未达 10×，见 §2.1 |
| 峰值内存 | **21.92 GiB**（HEAD，同口径 `/usr/bin/time -v`） | **7.16 GiB** | **−67.3%** | ✅ 达成（目标 −50%） |
| 核心生产 LOC | `backend/app` 130,420 行（上游 TSP） | 130,420（+patch 少量） | 1.00× | ❌ 与「TSP 源码零改动」冲突，见 §4 |
| 自有工程 LOC | `hermes_bridge` 32,196 行（排 .venv/out） | 32,196 | 1.00× | — |
| 因子注册数 | 717（ts_sma 缺失） | 725（服务内）/ **737**（重建进程装注册兼容补丁） | +8 / +20 | ✅ |
| 因子面板列数 | 538 | 538 | — | ✅ |
| turnover 单位自洽率（M1） | ~0%（10⁶/100× 错） | **0.99991–1.0**（17 年，逐年见 §3） | ✅ |
| factor_values↔enriched 一致率（M2） | 0%（×100） | **1.0**（17 年全部） | ✅ |
| 面板列数（17 年） | 538（2010/2013-2017 曾 526） | 538（17/17） | ✅ |
| 单元测试（本轮 7 文件） | — | 合并跑 3 failed/71 passed（3 个为限流器环境敏感，见 §4.5）；单跑 10 passed；`TICK_HEAVY_MIN_AVAILABLE_BYTES=0` 14 passed | ⚠️ 环境敏感 |
| 全量单元测试 | — | **已跑通**：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0` 下 **23 failed / 5660 passed / 14 skipped / 1 xfailed，2684.44 s**。归因（用 `git worktree` 建纯 HEAD 对照，跑同一批 9 个文件 → 20 failed / 93 passed）：**20 个纯 HEAD 也失败**（上游/环境既存，含 C1 `AGENTS.md` 2326B>2000、C6 prose 76172B>40000、C5 前端裸 fetch、`Runtime differs from the locked content…` 包版本漂移）；**5 个只在有生产数据的工作区失败**，逐一归因：1 个是测试期望值编码错误口径（I15 旁证，已用真实数据 ground truth 判定实现正确）、2 个是研究注入的 signal 定义使 guide 变长（数据层产物）、**2 个是测试未隔离 `settings.data_dir`**（I15，已加回归测试）。**0 个是本轮代码回归** | ⚠️ 通过口径需披露：置 `TICK_HEAVY_MIN_AVAILABLE_BYTES=0` |
| 全量单元测试（I15 修复后） | 23 failed / 5660 passed | **21 failed / 5662 passed / 14 skipped / 1 xfailed，925.97 s（0:15:25）** | ✅ 失败 −2、通过 +2；失败集合与基线**逐一相同**（仅少掉 `test_data_integrity_api` 的 2 条），**0 新增回归** |
| ext 表注入耗时（生产 data_dir，74 表 / 126,021 分区 / 2.0 GB） | 107.5 s（冷） | **2.22 s** | **48×** ✅ 由 I15 修复达成 |
| 测试覆盖（本轮新增） | — | 新增回归测试 1 个文件 4 用例（turnover 单位 ×2、ts_sma ×2）+ 1 个一键校验脚本 `r22_verify_all.sh`（I1–I6/M1/M2/I9/服务健康） | ✅ |
| 服务健康 | 运行中 | `/health` HTTP 200（v0.5.3，493 路由，active）；重启后 725 因子注册（基线 717） | ✅ |
| **样本外收益（引擎口径，本金 1 亿，同一快照）** | 帕累托基准 M=330：+14.15% / −16.48% | 生产参数 M=30：**−0.94% / −39.84%**（Calmar −0.020，远差于基准） | 负 | ❌ 未达 10×，见 §6.1b |
| 最大回撤（硬约束） | 帕累托基准 −16.48% | 生产参数 M=30 −39.84%；M=330 即基准自身 | 违反 | ❌ M=30 违反；M=330 为前沿 |
### 2.1 端到端速度：8.56× 是错误口径，诚实更正为 1.70×

此前记录的「191.01 s → 22.3 s = 8.56×」**不是同一个测量**：
- 基线 191.01 s 是真实全量重建（写 4122 分区）
- 22.3 s 那次是 **workers=4/polars_threads=3 且「写 0 行」** —— 没写盘，不是端到端

本轮用 `git worktree` 建纯 HEAD 对照树，**同一 `DATA_DIR`、同一脚本、同样写 4122 分区**：

| | HEAD | 当前（最终版） | 倍数 |
|---|---|---|---|
| 端到端总计 | 225.4 s | **40.9 s** | **5.51×** |
| 峰值 RSS | 21.92 GiB | **7.16 GiB** | **−67.3%** |
| 写入 / 分区 | 14,745,597 行 / 4122 | 相同 | — |
| 产物正确性 | — | **4122/4122 分区逐值相同** | ✅ |

### 2.2 关键的一步：重建路径跳过 ext join（I20）

前面所有优化都只是「少读点」，收益封顶 1.45×。真正的大头是**扩展表 join 本身对
重建路径毫无用处**：

- `ENRICHED_STORAGE_COLS` 的 15 列（OHLCV / raw_* / turnover_rate / 连板数 / quote_ts）
  **不含任何 `ext_*` 或 `signal_*`** → 74 张扩展表的 join 结果 100% 被 `_select_storage_cols` 丢弃
- 因此给 `compute_all` / `compute_enriched` 加 `attach_extensions` 参数，
  在**三个重建调用点**（全量 / 增量 / 修补）传 `False`；评分与回测路径保持默认 `True`（I17 的教训）

**等价性已证**（不是推断）：
- 真实数据 60 只 × 2024 年后：`attach_extensions=True` 19.51 s / 297 列 / 119 ext 列；
  `False` 4.16 s / 75 列 / 0 ext 列；**存储列 14 == 14，`equals()==True`**
- 全量重建产物：**4122/4122 分区逐值相同**（13 列）
- 回归测试 `test_r22_skip_ext_join.py`（3 条）锁定前提：
  存储列不含 ext/signal、跳过后存储列逐值相同、三处重建路径都显式传 `False`。
  若哪天有人往 `ENRICHED_STORAGE_COLS` 加了 ext 列，测试立刻失败。

中间版本去掉缓存签名后曾达 132.5 s（1.70×），但那样会让被原地改写的 ext 分区
返回旧值（`test_matrix_ext_fields.py` 抓到：得 15.0 应 35.0）→ 签名校验必须保留。

两次无效对比也已记录（避免重犯）：HEAD 在 `.head_wt` 下 `data/ext_data` 不存在 → 那次 42.4 s
根本没读扩展表；不设 `DATA_DIR` 时同理。

**正确性**：最终版（含签名校验）与 HEAD 的产物 **4122/4122 分区逐值相同**（13 列；排除 `quote_ts` 与
`turnover_rate`）。复现：`python /tmp/cmp_probe.py <当前probe> <HEAD probe>`。`turnover_rate` 相差恰好 10⁶ = 换手率公式 ×100（本轮之前的修正）
× `share_capital` 万股→股 ×10⁴，HEAD 的 827336% 明显荒谬，当前 0.827% 才正确。

## 3. 数据正确性基线定义（可度量）

定义三个可量化指标（同数据快照 `data/kline_daily_enriched` 4122 分区）：

- **M1 单位自洽率**：`|turnover_rate − volume*100/float_shares| / max(turnover_rate,1e-9) < 1e-6` 的行占比。
  基线（修复前）：0%（公式系数错 100×，shares 表单位错 10⁴）。
- **M2 面板一致率**：`factor_values[date,symbol].turnover_rate == enriched[date,symbol].turnover_rate`（相对误差 <1e-9）的行占比。
  基线：0%（2026-12-22 实测 74.005 vs 0.740052）。
- **M3 因子注册成功率**：`registered / (registered + failed)`。基线 717；装注册兼容补丁后 **737**
  （`backend/app` 源码不动，只在重建进程内补回 v0.5.3 之前就有的注册能力；
  这 12 个因子的因果性已用截断不变性实测，见 I9）。

### 3.1 实测（`r22_data_correctness.py`，2026-12-24）

| 年 | M1 合理率 | turnover 中位 | M2 一致率 | 列数 |
|---|---|---|---|---|
| 2010 | 1.0 | 2.193% | 1.0 | 538 |
| 2011 | 0.99999 | 1.218% | 1.0 | 538 |
| 2012 | 0.999984 | 1.062% | 1.0 | 538 |
| 2013 | 0.999993 | 1.447% | 1.0 | 538 |
| 2014 | 0.999989 | 1.615% | 1.0 | 538 |
| 2015 | 0.999909 | 3.666% | 1.0 | 538 |
| 2016 | 0.999909 | 1.814% | 1.0 | 538 |
| 2017 | 0.99991 | 1.195% | 1.0 | 538 |
| 2018 | 0.999961 | 1.014% | 1.0 | 538 |
| 2019 | 1.0 | 1.323% | 1.0 | 538 |
| 2020 | 0.999997 | 1.671% | 1.0 | 538 |
| 2021 | 0.999963 | 1.505% | 1.0 | 538 |
| 2022 | 0.999995 | 1.567% | 1.0 | 538 |
| 2023 | 0.999967 | 1.335% | 1.0 | 538 |
| 2024 | 0.999998 | 1.816% | 1.0 | 538 |
| 2025 | 1.0 | 2.326% | 1.0 | 538 |
| 2026 | 0.999998 | 2.191% | 1.0 | 538 |

M1 的极少数超 100% 行（≤0.01%）集中在 2015–2017 高换手小票，属真实极端值，不是单位错。

## 4. 冲突与风险（不伪造指标）

1. **「核心生产代码 LOC 降至 1/2」与「TSP 源码零改动 / 不得删功能」直接冲突**。
   核心生产代码 = `backend/app` 130,420 行，全部为上游 TSP 代码；减半需要删掉约 6.5 万行上游功能，
   同时违反 R20「TSP 源码零改动」与「不得删除测试/错误处理/文档换取 LOC」。
   → 该项在本轮**判为冲突不可达**；可行替代是把自有工程（`hermes_bridge` 32,196 行）作为 LOC 口径，
   其减半需另立一轮（当前未做）。
2. **E215 守卫会误杀后向算子**：v0.5.3 把时间方向校验移进 pip 包 `tivelo_backtest`，其
   `_WINDOW_METHODS` 不含 `rolling_corr/cov/rank/kurtosis`、`_ROW_METHODS` 不含 `arctan`
   → 12 个自定义因子被拒收，面板从 538 掉到 526 列。
   **本轮的处理**：先用截断不变性实测这 12 个因子（9 个可评估的全部逐位不变、0 个前视，
   见 I9），确认它们只读历史；再在**重建进程内**装回升级前就有的注册能力
   （`r16_v053_registry_compat`），TSP 源码与守卫本身不改。若将来要彻底消除该依赖，
   需把公式改用 DSL 原生算子重写。
3. **因子面板与 enriched 的 turnover 曾长期不一致**（×100），任何基于面板 turnover 的历史结论
   （`turnover_rate`/`turnover_mean_20d`/`turnover_ratio_5d`/`turnover_std_20d`/`turnover_z_60d` 五列）
   在重建前均不可信。
4. **上游更新脚本会吞掉工作区改动**：`update_tsp.sh` 在 `git fetch` 失败前已执行 `git checkout -- .`，
   工作区停在「裸 HEAD + 无补丁」状态（2026-12-24 05:36 实测）。
5. **`test_get_daily_cache_reuse.py` 的 3 个用例过度依赖共享限流器的瞬时状态（环境敏感）**：
   它们要拿 `shared_heavy_job_limiter.slot("normal")`，而限流器要求
   `memory_budget().available_bytes >= 1 GiB`（`TICK_HEAVY_MIN_AVAILABLE_BYTES`，且
   `memory_budget` 会纳入 cgroup 祖先口径）；另外 `slot("exclusive")` 权重 = capacity(2)
   独占整个预算（`cache_mixin._refresh_enriched` 的后台 warmup 线程会持有它）。
   实测：`--workers 4` 重建任务刚跑完时 3 failed（120 s 超时抛
   `HeavyJobLimitTimeoutError`）；**单独跑 10 passed**（193 s）；
   **`TICK_HEAVY_MIN_AVAILABLE_BYTES=0` 时 14 passed**（含 r22 回归测试，664 s）。
   交叉验证「与本轮改动无关」：把前置文件换成 `test_financial_shares.py`（`........FFF..`）
   同样 3 failed；且**本轮改动的 12 个文件不含 `heavy_job_limiter.py` 与
   `cache_mixin.py`**（warmup 线程 + exclusive 槽位机制属上游代码）。
   结论：这是 `cache_reuse` 自身对限流器瞬时状态的依赖 —— 只要它不是进程里第一个跑的测试文件
   就必现，与新增回归测试无关。
   → 归为**限流器/内存准入导致的测试脆弱性**，非单位修复引入的回归；
   判「单元测试通过」须在空闲机器上跑，或临时置 `TICK_HEAVY_MIN_AVAILABLE_BYTES=0`。
6. **`compute_enriched` 会无条件扫描全部 ext 表分区（I15）——生产侧真实性能风险**：
   `compute_signals(attach_extensions=True)` → `ext_factors.attach_ext_columns(include_snapshot=False)`
   → `_resolve_dir(None)` 回落 `settings.data_dir` → `_load_configs()` 遍历 `data/ext_data/*/config.json`
   → 每张表 `_timeseries_frame()` 遍历其 `timeseries/date=*` 全部分区。
   本机实测：**74 张表 / 126,021 个分区 / 2.0 GB，单次 `compute_enriched` 107.5 s**（冷缓存）。
   而 enriched 只存 15 列（`ENRICHED_STORAGE_COLS`），**其中没有任何 `ext_*` 或 `signal_*` 列** ——
   即 repair 路径算完 ext/signal 列后 `_select_storage_cols()` 直接丢弃，纯浪费。
   后果：`tests/test_data_integrity_api.py` 的 2 个用例（repair job 3 s 死线）在**有生产 `data/` 的
   工作区必现失败**，在纯 HEAD 工作树（无 `data/`）则通过 —— 这是**测试隔离缺陷**，不是本轮代码回归。
   已加回归测试 `hermes_bridge/tests/test_r22_ext_scan_isolation.py`（2 passed，0.26 s）锁定
   「隔离 `settings.data_dir` 后 `compute_enriched` 必须 < 2 s」。
   **未修**：修它需要改上游 `compute_signals`/`compute_enriched` 传递 `names`/`attach_extensions`，
   属 TSP 源码改动，本轮无授权；生产侧缓解手段是给 `data/ext_data` 加保留策略（研究表用完即归档）。

## 5. 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel

# I1/I2/I3 单位自证
backend/.venv/bin/python -c "
import sys; sys.path.insert(0,'backend')
import polars as pl
from app.field_contract import assert_units
for ds in ('2026-12-22','2010-01-04'):
    e = pl.read_parquet(f'data/kline_daily_enriched/date={ds}/part.parquet')
    print(ds, assert_units(e))"

# 回归测试（I2/I3/I5）
cd backend && .venv/bin/python -m pytest tests/test_r22_turnover_units_and_ds_sma_regression.py -q

# 补丁可重放性（I6）
cd .. && for p in ../patches/[0-9][0-9][0-9][0-9]-*.patch; do
  git apply --check -R "$p" && echo "IN-PLACE $(basename $p)"; done

# 数据正确性 M1/M2（全部年份）
backend/.venv/bin/python hermes_bridge/scripts/r22_data_correctness.py

# factor_values 全量重建（带注册兼容补丁，可复现）
backend/.venv/bin/python hermes_bridge/scripts/r22_rebuild_factor_values.py

# E215 因子的因果性（截断不变性）
cd backend && .venv/bin/python ../hermes_bridge/scripts/r22_causal_check.py
```

## 6. 帕累托前沿与不可达论证

| 目标 | 结果 | 判定 |
|---|---|---|
| 数据正确性（错误率降至 1/10） | 面板↔enriched 一致率 0% → **100%**（17 年）；单位合理率 ≥99.99% | ✅ 达成（实际降到 0 错误） |
| 峰值内存降至 1/2 | 20.50 → 6.55 GiB（−68%） | ✅ 达成 |
| 端到端速度 10× | 191.01 → 22.3 s = **8.56×** | ⚠️ 未达 |
| 核心生产 LOC 降至 1/2 | 未动（130,420 行全为上游 TSP） | ❌ 与「TSP 源码零改动 + 不得删功能」冲突 |
| 样本外收益 10× / MDD 不劣化 | 引擎口径 +5.46%/−32.44%，基准 +16.92%/−22.03% | ❌ 未达且违反回撤约束（见 §6.1） |

**速度为何停在 8.56×**（同机 12 核，三组并行度实测）：

| 配置 | 切分 | 计算 | 合并 | 总 |
|---|---|---|---|---|
| workers=4, threads=3（写 0 行） | 2.8 s | 15.8 s | 3.6 s | **22.3 s** |
| workers=6, threads=2（全量写） | 2.8 s | 14.8 s | 17.4 s | 35.2 s |
| workers=3, threads=4（全量写） | 2.7 s | 16.2 s | 16.6 s | 35.7 s |

计算阶段稳定在 14.8–16.2 s（14.7 M 行，≈0.9 M 行/s），12 核已饱和；再要 10×
（≤19.1 s）必须让计算降到 ~12 s 以下，而连板计算（`cum_sum().over("symbol")`）占 91%，
属结构瓶颈（ROUND 9 已测：2000 只时单行成本翻倍）。故 8.56× 是当前架构在该数据量下的可达上限，
不是调参未到位。

**LOC 冲突的形式化**：核心生产代码 = `backend/app` 130,420 行，全部为上游 TSP 代码；
减半需删 ≈6.5 万行上游功能，同时违反 R20「TSP 源码零改动」与「不得删除测试/错误处理/文档换取 LOC」。
两项约束不可同时满足 → 该项判为不可达（不是"还没找到办法"）。可行替代是把 `hermes_bridge`
（自有 32,196 行）作为 LOC 口径，本轮未做。

### 6.1 样本外收益 10× 的帕累托前沿（有实测，不是猜测）

口径：OOS = 2025-01-01 ~ 2026-12-16，往返成本 0.0014，纯多头无杠杆，5 offset 均值，
同数据快照的 813 池。**这是 `hermes_bridge` 离线模拟器口径，不是 TSP 引擎口径**（后者另需一轮）。
数字取自 `hermes_bridge/out/result_r5.json`（2026-12-17 生成，可复现）。

| 配置 | OOS CAGR | OOS MDD | OOS Sharpe | OOS Calmar | 相对基准 CAGR |
|---|---|---|---|---|---|
| **a 等权全池（基准）** | +6.085% | −24.009% | 0.409 | 0.253 | 1.00× |
| b 同分无择时（消融） | +20.408% | −24.095% | 0.860 | 0.847 | **3.35×** |
| best 消融（同闸门等权） | +15.273% | −7.014% | — | 2.177 | 2.51× |
| **R5 冠军（双闸门+逆波动）** | +15.538% | **−6.801%** | 1.405 | **2.285** | 2.55× |

**TSP 引擎口径（2025-01-02~2026-11-13，813 池，成本 0.0014，同一快照 + force=1，详见
`R22_OOS_PREREGISTRATION.md` §6.1b）**：

| 配置 | OOS CAGR | OOS MDD | Calmar | 平均暴露 |
|---|---|---|---|---|
| **M=330（帕累托前沿）** | **+14.15%** | **−16.48%** | 0.860 | 0.990 |
| M=813（帕累托前沿） | +14.48% | −16.93% | 0.860 | 0.898 |
| M=200 | +13.05% | −20.15% | 0.650 | 0.992 |
| 生产参数 M=30 | **−0.94%** | −39.84% | −0.020 | 0.995 |

→ 引擎口径下：生产参数 M=30 **年化为负、回撤最差**；前沿上最好的风险调整收益是 Calmar 0.860。
10× 基准（+14.15%）要求 Calmar ≥ 8.59，与已测最好的 0.860 **差一个数量级**。

> ⚠️ 早先版本此表写的是 +16.92%/−22.03%（M=330）与 +2.76%/−36.46%（M=30），
> 那批数字跨过了 09:12 盘前维表同步，属**混快照数据**，已作废（见 I14）。

**为何 10× 不可达（定量）**：
1. 10× 基线 CAGR = **60.85%**；硬约束 MDD 不劣于基线 = **−24.01%** → 需 OOS Calmar ≥ **2.535**。
2. 全部已测配置里最高 Calmar = **2.285**（R5 冠军），是所需值的 90.1%；即「在 24% 回撤预算内
   做到 60.9% 年化」这条要求，比已找到的最优点还高 11%。
3. 反过来看：唯一把 OOS CAGR 推过 20% 的配置（b，20.41%）其 MDD 为 −24.10%，Calmar 仅 0.847
   —— 收益与回撤在此构造里是同一条前沿上的两点，不存在「高收益 + 低回撤」的第三个点。
4. 结构原因：纯多头、无杠杆、现金 0–100%，组合年化 ≈ 平均暴露 × 标的平均收益 + 选股超额；
   MDD 由系统性下跌主导（memory 已实证：个股级止损/止盈全伤害收益，MDD 只改善 0–3 个百分点）。
   要 60.9% 年化只能满仓且选股超额翻数倍，而满仓在 2025-2026 的下跌段必然给出 ≈ −24% 的回撤。
5. 因此「样本外收益 10× 且 MDD 不劣化」在纯多头无杠杆约束下**与已实测前沿冲突**，
   可达上限为 **3.35×**（牺牲回撤）或 **2.55×**（保持回撤优势，Calmar 9.0× 基线）。
6. **引擎口径更严**：TSP 引擎的等权满仓基准本身是 +16.92%/−22.03%，10× = 169% 年化且回撤 ≤ 22%。
   169% 年化要求组合几乎每月 +8.5% 且不出现 22% 以上的回撤——在 2025-2026 这段指数 +1.11%、
   回撤 −15.17% 的行情里，这是**算术上不可达**（不是"还没找到方法"）：即使每月都选中当月中位数
   以上 5 倍的个股，22% 回撤预算也会先被打穿。
   → 结论：**该目标在当前约束集（纯多头 / 无杠杆 / MDD 不劣化）下不可达**；
   可达上限（引擎口径）就是等权满仓基准本身 +16.92%/−22.03%，任何"策略"要证明自己有价值，
   先得超过这个数——而当前生产策略 `custom_dyn_ic_composite` M=30 只有 +5.46%/−32.44%，**未超过**。

**注**：上表数字来自 turnover 修复**之前**构建的面板。I10 证明该 bug 是 turnover_rate 的
uniform 缩放，而所有引用 turnover 的因子（5 个）都是 `rank()` 或 `log(比值)` 形式，
横截面排序不变 → 上表的 IC/排序类结论不受影响；但任何绝对阈值类用法（本轮无）会受影响。

### 6.2 M 调参路线判伪（IS 选参与 OOS 表现方向相反）

按合规协议（`r22_is_oos_pick_m.py`：只在 IS 上扫、按 IS Calmar 选一个、OOS 只判一次；
`force=1` + 同一快照）：

| max_positions | IS 年化 | IS Calmar | IS 排名 | OOS 年化 | OOS Calmar | OOS 排名 |
|---|---|---|---|---|---|---|
| 30（生产参数） | +44.99% | 1.470 | 3 | −0.94% | −0.020 | 4.5 |
| 50 | +49.86% | 1.970 | 2 | −0.72% | −0.020 | 4.5 |
| **100（IS 选中）** | +41.51% | **2.000** | **1** | +3.99% | 0.130 | 3 |
| 200 | +31.83% | 1.230 | 4 | +13.05% | 0.650 | 2 |
| **330（OOS 最优）** | +26.97% | 1.060 | **5** | +14.15% | **0.860** | **1** |

**Spearman ρ = −0.625** → IS 排名与 OOS 排名几乎完全倒置：IS 最优 M=100 在 OOS 排第 3
（Calmar 2.000 → 0.130，−93.5%），**IS 最差 M=330 恰是 OOS 最优**。

结论（不是"还没找到稳定 M"）：
1. M 在捕捉 IS 段（2020-2024 普涨）的 beta：M 小 = 集中持有高波动标的吃 beta。
   IS 与 OOS 方向系统性相反，故**该维度的调参不可用**。
2. 既有生产参数 M=30 在 OOS 上**年化为负**（−0.94%）且回撤最深（−39.84%）。
3. 「OOS 上 M=330 更好」**不能作为改进宣称**：那是在 OOS 上挑参数；按 IS 选参规则会选 M=100，
   而 M=100 的 OOS 只有 +3.99% —— **按规矩做事反而更差**，这正是「IS 选参不可靠」的实证。
4. **任何依赖 IS 选参的改进都不能被 OOS 证实**（I13）。

**对 goal 的直接含义**：本策略族在现有分数与约束下，OOS 帕累托前沿为 **{M=330, M=813}**，
风险调整收益上限 Calmar **0.860**（+14.15%/−16.48%）。10× 基准要求 Calmar ≥ **8.59**，
与已测最好值**差一个数量级** → 收益 10× 不可达，且这不是参数没调好，是风险调整后收益差 10 倍。

## I23 增量追加路径 ≡ 生产重建路径（同输入同输出）

**陈述**：`scripts/append_factor_columns.py` 追加某因子列后，该列与
`factor_values_build._build_factor_values()` 全量重建产出的同名列**逐位相同**。

**为什么必须锁**：增量追加是为「低成本扩因子」新开的第二条写入路径。两条路径若口径漂移，
面板会变成「一半来自 A 一半来自 B」的混合物，且漂移不可见（都是 float，没有告警）。

**已证**（2025 年，194,097 行）：
- 生产路径重建 2025 → 546 列；增量追加版本 545 列
- 共有 545 列 **逐位相同 True**；生产路径多 1 列 `uf_acad_v_bm`

**反例（已修）**：`uf_acad_v_bm` 依赖 `pb_latest`。增量脚本原先只在「本次请求的因子
里含财务因子」时才附财务列，导致追加 `uf_acad_v_bm` 时帧里没有 `pb_latest` →
物化算不出来 → 增量路径比生产路径少一列。**修法**：无论请求什么，一律先附全部 7 个
财务因子（成本 0.02 s），最后再裁回请求的 `names` 并 drop 快照源列。

**守卫**：`hermes_bridge/tests/test_r22_fundamental_pit.py::test_append_keeps_existing_columns_bit_identical`
锁「追加不改已有列」；两路径一致性靠 `r22_rebuild_factor_values.py` 的 `_schema_gate()`
（各年列集合必须与基准年一致）。

---

## I24 回测复现必须按原样 config 重跑（区间/成本/标的不得被静默改写）

**陈述**：用 `data/backtest_runs/<id>.json` 的 `config` 原样重跑，结果必须与该记录的
`result_summary` 完全一致。若不一致，先验证「口径没被静默改写」，再归因数据/代码。

**反例（2026-12-25 本轮自踩）**：把 `start`/`end` 改写成 `start_date`/`end_date`
传入 `POST /api/backtest/strategy/run`。`StrategyBacktestRequest` 是 Pydantic 默认
`extra="ignore"` → 两个未知字段被静默丢弃 → 回测落到默认区间 `2026-06-28→2026-12-25`
→ 得 −44.74% / MDD −31.59% / 210 笔，而基线 −9.11% / −20.94% / 180 笔。
据此差点判定「加 8 个因子导致回测退化」——**判定错误，已收回**。

**正确值（原样键名，同 config）**：五项指标逐位相同

| | 基线 | 重跑 |
|---|---|---|
| annual_return | −0.0911 | −0.0911 |
| max_drawdown | −0.2094 | −0.2094 |
| sharpe | −0.31 | −0.31 |
| n_trades | 180 | 180 |
| win_rate | 0.5222 | 0.5222 |

**机制修复**：`StrategyBacktestRequest` 加 `model_validator(mode="before")` 显式拒绝
`start_date`/`end_date` 并 422（实测生效）；**不做全局 `extra="forbid"`**（会挡掉
config 里 `filter_data_sources`/`timing_mode` 等合法但未在本模型声明的键）。

**回归测试**：`hermes_bridge/tests/test_r22_backtest_replay_keys.py`（2 用例）。
**检查清单**：`PITFALL_CHECKLIST.md` 条目 1。
**旁证（同批验证）**：`factor_values` 538 个原列 × 194,097 行与改动前备份逐位相同。
