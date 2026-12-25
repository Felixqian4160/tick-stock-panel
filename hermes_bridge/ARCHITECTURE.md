# TSP 架构文档

> 生成时间：2026-12-25 · 版本 v0.5.3 · git HEAD `56a0b785` · 分支 `main`
> 项目根：`/media/felix/f/quant/tsp/tick-stock-panel`

## 1. 分层与模块图

四层：**前端 → HTTP API → 领域服务 → 计算/存储**。进程只有一个：FastAPI 单进程（`backend/app/main.py`），
调度器 apscheduler 跑在同一事件循环里（`backend/app/jobs/daily_pipeline.py`），回测另起 worker 子进程。

```mermaid
graph TD
    FE["frontend/ (React SPA)<br/>打包产物 → frontend_static.py"]
    MCP["mcp-server/ (MCP 工具面)"]

    subgraph API["HTTP 层 backend/app/api/ (43 个路由模块, 493 条路由)"]
        RT["routes.py: /health, /api/capabilities"]
        API_BT["backtest.py → /api/backtest"]
        API_K["kline.py → /api/kline"]
        API_F["factors.py → /api/factors"]
        API_S["strategy.py / strategy_pool.py → /api/strategies, /api/strategy-pool"]
        API_P["pipeline.py → /api/pipeline"]
        API_D["data.py / ext_data.py / financials.py / indices.py"]
    end

    BOOT["bootstrap/routers.py<br/>统一 include_router"]
    EXT["extensions/ + custom/<br/>动态注册扩展路由"]

    subgraph SVC["服务层 backend/app/services/ (80+ 模块)"]
        S_PIPE["indicators/pipeline.py<br/>run_pipeline 盘后管道"]
        S_FV["factor_values_build.py<br/>rebuild_all_years"]
        S_SYNC["instrument_sync / index_sync / financial_sync / ext_data"]
        S_JOB["jobs/daily_pipeline.py<br/>apscheduler 任务定义"]
    end

    subgraph CALC["计算层"]
        F["factors/ (registry, dsl, store, readiness, ext_factors, materialize_cache)"]
        ST["strategy/ + strategy_library.py (858 个 custom 策略)"]
        BT["backtest/ (engine, strategy, matrix, worker, position_policies, scoring_compat)"]
        IND["indicators/ (enriched 生成, 除权, 视图刷新)"]
    end

    subgraph DATA["数据层 data/"]
        D1["parquet/ + data/factor_values/*.parquet (17 年 × 546 列)"]
        D2["data/ext_data (4 表) / data/financials (5 表) / data/instruments"]
        D3["data/user_data/custom_factors (534 json)<br/>custom_signals (21 json) / position_policies (6 py)"]
        D4["data/strategies/custom (858 py)"]
    end

    FE --> BOOT
    MCP --> BOOT
    BOOT --> API
    BOOT --> EXT
    API --> SVC
    API --> CALC
    SVC --> CALC
    CALC --> DATA
    S_JOB -.定时触发.-> S_PIPE
    S_PIPE --> IND
    S_PIPE --> S_SYNC
```

层次约束（实际代码遵守的）：

| 层 | 目录 | 禁止 |
|---|---|---|
| HTTP | `backend/app/api/` | 不直接读 parquet；只调 services / 领域函数 |
| 服务 | `backend/app/services/` | 不做 HTTP 语义（不抛 HTTPException） |
| 计算 | `factors/`, `strategy/`, `backtest/`, `indicators/` | 不感知路由；polars DataFrame 进 / 出 |
| 存储 | `parquet.py`, `repository/` | 不 import 上层 |

`backend/app/custom/` 与 `backend/app/plugins/`、`backend/app/extensions/` 是可插拔扩展：
通过 `BackendExtensionRegistrar.include_router` 注入路由（`extensions/registry.py:41`），
因此**路由总数不等于 `api/` 目录下 `APIRouter` 数量**，审计路由要以运行时 `/api/capabilities` 或
`bootstrap/routers.py` 为准。

## 2. 数据流与调度

### 2.1 落盘布局

| 路径 | 内容 | 写入者 |
|---|---|---|
| `data/parquet/` | 日K/分钟K 主面板（含复权列） | `kline.py` sync、`indicators/pipeline.py` |
| `data/factor_values/*.parquet` | 因子值宽表，17 年 × 546 列 | `services/factor_values_build.py` |
| `data/ext_data/` | 4 张外部表：`dyn_ic_score` / `ext_gn_ths` / `ext_hy_ths` / `ext_auction_scan` | `services/ext_data*.py` |
| `data/financials/` | 5 张财务表 | `services/financial_sync.py` |
| `data/instruments/` | 标的维表（代码/名称/板块/上市日） | `services/instrument_sync.py` |
| `data/user_data/custom_factors/*.json` | 因子定义 534 个 | `api/factors.py` |
| `data/user_data/custom_signals/*.json` | 信号 21 个 | `api/signals.py` |
| `data/user_data/position_policies/up_*.py` | 仓位策略 6 个 | `api/position_policies.py` |
| `data/strategies/custom/*.py` | 策略源码 858 个 | `api/strategy.py` code/save |

### 2.2 盘后管道阶段（`services/indicators/pipeline.py`）

```
init → sync_instruments → resolve_universe → sync_daily → sync_adj
     → sync_index → compute_regime → compute_mainline → paper_settle
     → refresh_views → done
```

阶段语义与失败语义：

- `sync_instruments`：全量覆盖维表，失败则后续 `resolve_universe` 用旧维表并降级（不中断）。
- `resolve_universe`：按板块/流动性确定当日可选池，结果写 `data/instruments/universe_*`。
- `sync_daily` / `sync_adj` / `sync_index`：增量拉取；单标的失败记为 skipped 并汇总，不抛。
- `compute_regime` / `compute_mainline`：情绪周期与主线板块，供回测 `regime_alignment` 与页面 `/api/regime` 使用。
- `paper_settle`：模拟盘日终结算（`custom/paper_execution/`）。
- `refresh_views`：重建 DuckDB/polars 视图；**不改 parquet 内容**。
- `done`：写 `data/pipeline_state.json`（job 状态由 `/api/pipeline/jobs/{job_id}` 读取）。

**该管道不含 `enriched` 重建、`yearly` 汇总、`factor_values` 重建。** 这三件事必须手动触发：

```bash
curl -X POST localhost:3018/api/kline/rebuild_enriched
python -c "from app.services.factor_values_build import rebuild_all_years; rebuild_all_years()"
```

### 2.3 调度表（`jobs/daily_pipeline.py`，apscheduler，进程内）

| 时间（北京） | 任务 | 备注 |
|---|---|---|
| 周一至周五 09:10 | `sync_instruments` 维表同步 | 开盘前，全量覆盖 |
| 周一至周五 15:35（用户偏好可调） | `run_pipeline` 盘后管道 | 15:30 固定价终止 + 供应商定稿缓冲 |

「今天」一律取**北京日期**（`market_time.py`），因为主机时区可能是美西，本地 15:35 仍是北京昨天。
`add_job` 必须传具名函数，不能用 lambda 包裹（否则 APScheduler 当同步函数丢进线程池，见
`daily_pipeline.py:1387` 注释）。

## 3. 外部 HTTP 接口契约

统一约定：所有业务路由挂 `/api`，JSON 进出；参数校验失败 `422`（FastAPI 默认），业务失败
`4xx/5xx` + `{"detail": "..."}`；**未知 `/api/*` 路径返回 JSON 404，不返回 SPA HTML**
（前端 404 兜底只匹配非 `/api` 前缀）。破坏性写操作（`code/save`、`bundle/apply`、`ai/save`）挂
`_MANAGE` 权限依赖，无 token 时 `401/403`。

### 3.1 基础与能力

| 方法 | 路径 | 关键入参 | 返回 / 失败语义 |
|---|---|---|---|
| GET | `/health` | — | `{status, version, mode, memory:{rss_bytes, system_*, cgroup_*}}`；`mode` 三态 `none/free/api_key` |
| GET | `/api/capabilities` | — | 能力探测（tickflow tier、可用数据源） |

`/health` 的 `rss_bytes` 嵌在 `memory` 子对象里，不在顶层——外部看门狗别按顶层字段取。

### 3.2 K 线与数据（`api/kline.py` → `/api/kline`）

| 方法 | 路径 | 关键入参 | 失败语义 |
|---|---|---|---|
| GET | `/daily` | `symbol`, `start`, `end`, `adjust` | 标的不存在 → 404 `detail`；区间无数据 → 200 + 空数组 |
| GET | `/daily/latest` | `symbols` | 缺维表记录 → 跳过该标的 |
| POST | `/daily-batch` | `symbols[]`, `start`, `end` | 批量，单标的失败不影响整体 |
| POST | `/minute-batch` | `symbols[]`, `date`, `period` | 分钟数据缺失 → 该标的返回空 |
| GET | `/minute-range` / `/minute` | `symbol`, `start`, `end` | 同上 |
| POST | `/sync` | `symbols?`, `start?`, `end?` | 长任务，返回 job；同步失败写 skipped 列表 |
| POST | `/refresh_views` | — | 只重建视图，不动 parquet |
| POST | `/rebuild_enriched` | `symbols?` | **重算 enriched 15 列**；耗时数分钟，失败返 500 + 首个失败批次 |
| POST | `/extend_history` | `symbols[]`, `start` | 扩历史；重复扩会覆盖同分区 |
| POST | `/repair_daily` / `/repair_minute_gaps` | `symbols[]` | 修补空洞，幂等 |

### 3.3 回测（`api/backtest.py` → `/api/backtest`）

| 方法 | 路径 | 关键入参 | 失败语义 |
|---|---|---|---|
| GET | `/status` | — | worker 存活、当前 job、RSS 水位 |
| POST | `/run` | 通用参数体 | 同步短回测 |
| GET | `/factor/columns` | — | 可用因子列清单（含 ext_* / signal_*） |
| POST | `/factor/run` / `/factor/batch` | `factors[]`, `start`, `end`, `universe` | 因子不存在 → 400 列出缺失 id |
| POST | `/strategy/run` | `strategy_id`, `params`, `start`, `end`, `cash` | **字段依赖缺失 → 500 `回测字段依赖未生成`**（见 §8-2） |
| GET | `/strategy/stream` | 同 run（SSE） | 流式进度；客户端断开不取消任务 |
| POST | `/strategy/cancel` | `run_id` | 任务不存在 → 404 |
| GET | `/optimize-robust/stream`, `/walkforward/stream` | 参数网格 | SSE；`/cancel` 配对取消 |
| GET | `/strategy/runs/{run_id}/evidence` | `run_id` | 无证据 → 404 |

### 3.4 策略（`api/strategy.py` → `/api/strategies`）

`GET ""` 列表、`GET /{id}` 详情、`GET /{id}/source` 源码、`POST /code/validate` 静态校验、
`POST /code/save`（`_MANAGE`）落盘到 `data/strategies/custom/`、`POST /build` + `/build/stream` 生成、
`POST /bundle/apply`（`_MANAGE`）导入策略包、`POST /{id}/publish` 发布、`POST /run` / `/run-all` 单跑/全跑。
`code/save` 校验失败返回 400 + 编译错误列表，**不写盘**。

### 3.5 因子、信号、仓位策略

- `/api/factors`：`GET ""` 列表（含依赖/预热）、`POST ""` 新建定义、`POST /validate` 校验 DSL、
  `DELETE /{fid}` 注销；重复 id 且版本未升 → 400（fail-closed）。
- `/api/custom-signals`：信号 CRUD；删除被策略引用的信号不会级联清理策略（会在回测时报缺列）。
- `/api/backtest/position-policies`：`GET ""`、`GET /{name}`、`POST /validate`；仓位策略是 Python 文件，
  校验走 AST 白名单。

### 3.6 管道与运维

| 方法 | 路径 | 关键入参 | 失败语义 |
|---|---|---|---|
| POST | `/api/pipeline/run` | `stages?`, `symbols?` | 返回 `job_id`；并发运行被拒 409 |
| POST | `/api/pipeline/adj-factor/run` | — | 仅重算除权因子 |
| GET | `/api/pipeline/jobs/{job_id}` | — | 阶段进度；job 不存在 404 |
| POST | `/api/pipeline/jobs/{job_id}/cancel` | — | 取消；已结束 409 |
| GET | `/api/pipeline/jobs` | `limit` | 最近 job 列表 |

其余分组（同构契约，不逐条列）：`/api/data`、`/api/ext-data`（4 张 ext 表 CRUD + 刷新）、
`/api/financials`、`/api/index`、`/api/regime`、`/api/paper`、`/api/screener`、`/api/watchlist`、
`/api/alerts`、`/api/monitor-rules`、`/api/overview`、`/api/stock-analysis`、`/api/intraday`、
`/api/engine-jobs`、`/api/settings`、`/api/auth`、`/api/upgrade-guard`、`/api/task-registry`、
`/api/lots`、`/api/rps`、`/api/sector-rotation`、`/api/chart-indicators`、`/api/events`、
`/api/abnormal`、`/api/market-recap`、`/api/ext-pages`、`/api/analysis-menus`、`/api/definitions`、
`/api/strategy-pool`、`/api/backtest/lab`、`/api/backtest/mining`、`/api/backtest/guardian`、
`/api/import-center`、`/api/config-backup`、`/api/guardian`。

## 4. 因子体系

### 4.1 定义与注册

- 定义源：`data/user_data/custom_factors/*.json`（534 个），字段含 `id`、`version`、`formula`（DSL 文本）、
  `deps`、`warmup`、`kind`。
- 装载链路：`factors/store.py` 读 JSON → 构造 `FactorSpec` → `factors/registry.py:register_factor`。
  `store.py:161` 明确「定义 → spec → 注册」；**重复 id 且 version 未递增时注册表拒绝（fail-closed）**，
  所以改公式必须同时 bump `version`，否则改动静默不生效。
- 注册表是进程内单例，带 revision：`registry_cache_revision()` / `_invalidate_compiled_formulas()`；
  写盘后必须触发 reload，否则 `compile_formula_cached` 仍用旧 AST。
- `isolated_registry()` 给测试/沙箱用，避免污染全局。

注册表对外查询（回测与页面共用同一套口径）：

| 函数 | 用途 |
|---|---|
| `all_factors(kind=...)` | 有序 spec 列表（按依赖拓扑） |
| `get_factor(fid)` | 单查，缺失返 `None` |
| `factor_dependencies(fids)` | 传递闭包依赖集 |
| `factor_calculation_order(fids)` | 拓扑排序后的计算顺序 |
| `factor_warmup_bars(fids)` | 全局预热 bar 数（取 max） |
| `factor_columns_view()` | 前端列清单（含 ext/signal 来源标注） |
| `missing_factor_ids(fids)` | 差集，回测前置校验用 |
| `virtual_dependencies()` / `scoring_warmups()` | 虚拟列依赖、评分预热 |
| `_ensure_ext_factors()` | 把 ext 表派生因子惰性注入注册表 |

### 4.2 DSL 与编译

- 算子层 `factors/dsl.py`：`compile_formula(text)` 把 JSON AST 编译成 `pl.Expr`；
  `CompiledFormula` 携带 `expr`、`needs_chart`、`needs_panel`、`warmup`。
- 编译分两段：`_semantic_walk` 做类型/参数校验（返回 `DslError` 列表，不抛），
  `_compile_call` 做算子分派；`_rolling_apply` 实现 rolling 族（`ts_mean`/`ts_std`/`corr` 等）。
- 缓存：`compile_formula_cached(text)` 以 `(formula, registry_revision)` 为键，
  revision 变了自动失效——**这是「改了因子定义没生效」最常见的排查点**。
- `factors/py_expr.py`：Python 表达式后端（自定义代码因子），与 DSL 共享语义校验。
- `factors/materialize_cache.py`：物化结果缓存；`factors/readiness.py:factor_readiness`
  用 `(mtime, size)` 分区签名判断字段是否就绪，签名不符即视为未就绪。

### 4.3 前视守卫（E215）

`factors/py_expr.py:142` 抛 `DslError("E215", ...)`：表达式里出现**负向 shift / 未来窗口 /
跨截面未来信息**时拒绝编译。这是硬守卫，不是警告——任何「回测效果好得离谱」的因子先查是否绕过 E215
（例如把未来信息塞进 ext 表列，再由 `_ensure_ext_factors` 注入，守卫看不到）。

### 4.4 查重

两道：① 注册层按 `id` 去重，同 id 必须 bump `version`；② 公式层在 `store.py` 落盘前做规范化文本比对，
归一化空白/别名后相同则视为重复定义。查重不做语义等价判断（`ts_mean(x,5)` 与 `mean5(x)` 算两条）。

## 5. 策略体系

策略 = `data/strategies/custom/*.py` 里一个**扁平模块**（858 个），由 `strategy_library.py` 扫描加载，
`api/strategy.py` 负责 CRUD/校验/运行。文件不是类，是模块级常量 + `META` 字典，引擎按约定读取。

### 5.1 必需字段

| 符号 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `META` | dict | ✅ | 元信息，见下表 |
| `SCORING` | dict | ✅ | `{factor_id: weight}`，负权重即反向打分 |
| `ENTRY_SIGNALS` | list | ✅（可为空） | 入场信号 id 列表 |
| `EXIT_SIGNALS` | list | ✅（可为空） | 出场信号 id 列表 |
| `MAX_HOLD_DAYS` | int/None | ✅ | 强制换手上限 |
| `STOP_LOSS` / `TAKE_PROFIT` / `TRAILING_STOP` | float/None | ✅（可为 None） | 风控阈值 |
| `EXIT_ON_REGIME` | list | ✅（可为空） | 情绪周期退出条件 |
| `RULES` | str | 建议 | 人类可读规则，进 evidence |

`META` 关键键：`id`（必须与文件名一致）、`name`、`description`、`tags`、`asset_types`
（`stock` / `etf`）、`timeframes`（`1d` / `1m`）、`scoring`、`basic_filter`
（`price_min/max`、`amount_min`、`exclude_st`、`exclude_new_days`、`boards`）、`params`
（`[{id, default, ...}]`）、`research_only`（true 时禁止进入实盘/模拟盘）、`descending`、
`minute_entry` / `minute_exit` / `minute_position_limit`（分钟档）、`etf_orders`（ETF 专用）。

### 5.2 注册与 reload

- 目录即注册表：`strategy_dirs(data_dir)` 返回 `data/strategies/custom/` 等目录，
  文件名（去 `.py`）= `strategy_id`。
- `library_config()` / `library_root()` 决定库根；`_trusted(path)` 校验路径在库内（防目录穿越）。
- 进程内有快照：模块改动**不会自动热加载**，要调 `POST /api/strategies` 相关 reload
  （`api/strategy.py` 的列表接口带快照签名），或重启服务。
- `provider()` / `adapter(strategy)` / `required_adapter(strategy)` 把外部策略源适配成统一对象；
  `display_options(strategy)` 供前端渲染。

### 5.3 信号引用形式

- 策略不内联写条件，只引用**已注册信号**：`ENTRY_SIGNALS = ["sig_xxx", ...]`。
- 引擎把信号展开成 `csg_*` 列；保存策略前 `_missing_custom_signals(data_dir, required_features)`
  （`api/strategy.py:90`）会校验 `csg_` 前缀的 required_features 是否都有对应信号定义，
  缺一个就拒绝保存 —— 这就是「删了信号，策略存不进去/回测报缺列」的根因。
- 因子同理：`SCORING` 里的 key 必须是注册表里的 `factor_id`，否则 `missing_factor_ids` 非空、回测直接失败。
- 组合策略（`composite`）在 `META` 里引用子策略 id，`execution_backend == "composite"` 时
  `score_descending` 由 `panel_score_descending(...)` 推导，不再取 `META.descending`（`strategy.py:1874`）。

## 6. 回测体系

### 6.1 进程模型

- 入口 `backtest/engine.py`，执行核心 `backtest/strategy.py`，**跑在 `backtest/worker.py` 子进程**里。
- worker 目的：隔离 polars/numba 的内存与崩溃；主进程只做任务编排与 SSE 推送。
- RSS 上限：默认 6 GiB（`worker.py:47-67`），可用环境变量 `TICK_WORKER_RSS_LIMIT_BYTES`
  覆盖（0 = 不限制），或用设置页偏好（GiB）。本机部署偏好设为 **24 GiB**。
  超限 → `terminate` 并返回明确错误，**不拖整机进 swap**。刻意不用 `RLIMIT_AS`：
  polars/numpy 虚拟内存远大于实际 RSS，用 AS 会大量误杀。
- 采样线程 `_RSS_CHECK_INTERVAL_S = 2.0` 秒一次，记录整任务与可重置阶段的峰值。

### 6.2 matrix 缓存

`backtest/matrix.py` 把「标的 × 日期 × 字段」的宽矩阵物化到磁盘，避免每次回测重算因子与 join。

| 组件 | 作用 |
|---|---|
| `MatrixCacheProfile` | 缓存键画像（字段集、universe、复权口径） |
| `_matrix_disk_cache_path` / `_matrix_axis_cache_path` | 磁盘布局（分块 + 轴索引） |
| `_find_covering_matrix_cache` | 只接受**超集**复用：请求字段 ⊆ 缓存字段才命中 |
| `_load_market_data_matrix_cache` | 载入并校验分区签名 |
| `_prune_matrix_disk_cache` | 按 LRU/容量清理 |
| `_MatrixDiskCacheLease` | 租约，防并发写同一路径 |
| `MatrixPrewarmCancelledError` | 预热可取消 |

**签名校验是硬要求**：超集复用前必须比对分区签名，签名不符一律视为未命中重新构建。

### 6.3 仓位与成本

- 仓位：`backtest/position_policies.py` + `data/user_data/position_policies/up_*.py`（6 个）。
  策略文件用 `META` + `compute(...)` 源码两段式（`render_policy_file` / `parse_policy_file`），
  校验走 `validate_policy_code`：结构检查（`_structural_issues`）+ 安全白名单（`_safety_issues`），
  执行时用随机模块名 `position_policy_{id}_{token}` 隔离。
- 成本参数（`strategy.py:675-702`）：`commission_pct`、`stamp_tax_pct`（ETF 场景置 0）、
  `slippage_bps` 默认 **5 bps**。成本口径变更会直接改变所有历史回测可比性，属基线级改动。
- 其他模块：`entry_filtering` / `entry_inputs`（入场撮合）、`minute_trigger` / `minute_replay` /
  `native_minute`（分钟档）、`regime_alignment`（情绪周期对齐）、`walkforward` /
  `robust_optimizer`（滚动与稳健优化）、`stats_v2`（指标）、`evidence`（证据留存）、
  `guardian` / `guards`（风控前置）。

## 7. 版本与部署

### 7.1 版本标识

| 项 | 值 | 位置 |
|---|---|---|
| 应用版本 | `v0.5.3` | `VERSION` 文件，`app/__init__.py:__version__` |
| git HEAD | `56a0b785` | 分支 `main` |
| Python | 3.14 | 主机直装，非容器（生产）；`Dockerfile` 为可选路径 |
| 端口 | 后端 `3018`，前端 dev `3011` | `dev.sh` |
| 进程管理 | `systemctl --user` | `tsp.service`（`dev.sh` 起 backend+frontend） |

同机还有 `tsp-daily-picks.service/.timer`、`tsp-update.service/.timer` 两个旁路单元：
前者是选股推送，后者是自动更新。**更新前先确认 timer 不会在重建期间触发**。

### 7.2 依赖与锁

仓库根目录**没有** `requirements*.txt` / `pyproject.toml` / `uv.lock`（已 `ls` 核实）。
依赖声明集中在 `packaging/` 与 `Dockerfile`，运行时以主机 site-packages 为准。
这意味着「环境可复现」靠的是**机器状态而非锁文件**——换机/升级 Python 时必须重新对齐版本，
不能假设 `pip install` 能还原。上游升级流程见 `tsp-upgrade` 相关脚本与
`hermes_bridge/CLEANUP_R27.md`。

### 7.3 补丁重放

上游 `0.5.3` 之上有本地补丁，典型是 `backend/app/backtest/scoring_compat.py`（评分兼容垫片）。
升级上游后**必须重放补丁并复核签名**，否则会静默失配：

1. 拉取上游 → 2. 比对 `backend/app/backtest/strategy.py` 调用点参数名 →
3. 确认 `scoring_compat.py` 兼容层仍覆盖所有调用点 → 4. 跑一条最小回测（`POST /api/backtest/strategy/run`）验证非空体。

基线不变量（I1–I20）以 `hermes_bridge/R22_INVARIANTS_AND_BASELINES.md` 为唯一口径，
字段语义以 `hermes_bridge/DATA_FIELD_DICTIONARY.md` 为准；本文档不重述、不覆盖它们。

### 7.4 重启与验证顺序

```bash
systemctl --user restart tsp.service
curl -s localhost:3018/health          # status=ok, version=v0.5.3
curl -s localhost:3018/api/capabilities
```

`/health` 的 `memory.rss_bytes` 是判断「活着但被 cgroup 节流到假死」的唯一数字依据，
重启后 RSS 应显著低于稳态值；若持续爬升，先查 matrix 缓存与 worker 子进程是否泄漏。

## 8. 已知架构风险清单

> 以下 5 条都是**已发生过或随时会复发**的真实故障模式，不是理论风险。改动相关文件前先读本节。

### R1 评分参数签名漂移 → 全部回测 500 空体

`backend/app/backtest/scoring_compat.py` 是本地补丁模块，主参数名 `descending`；
上游 `0.5.3` 的 `backend/app/backtest/strategy.py` 调用点已改叫 `score_descending`。
兼容层目前用别名兜住（`scoring_compat.py:72-86`：`score_descending` 非 None 时回写 `descending`），
但**一旦上游再加参数或改名，兼容层静默失配**，表现为所有回测返回 HTTP 500 + 空 body。
自检：升级后跑一条最小回测，检查响应非空。

### R2 引擎要求生成全部已注册 `signal_*` 列

引擎按注册表**全量**生成 `signal_*` / `csg_*` 列，不是按策略引用按需生成。
所以「只删 `data/ext_data` 的表，却留着依赖它的信号定义」会让**每个**策略都报
`回测字段依赖未生成` —— 错误信息指向策略，根因在信号/因子注册表。
相关：`backend/app/factors/registry.py:_ensure_ext_factors`、`backend/app/backtest/strategy.py`（字段就绪校验）。
处置顺序永远是：先删信号定义 → 再删 ext 表 → 最后清 matrix 缓存。

### R3 ext 帧缓存失效路径不一致

- 例行刷新（`refresh_views` / 盘后管道）**不清** ext 帧缓存，只靠分区签名判定新鲜度。
- 手动变更（`/api/ext-data` 写入、表结构变更）**必须全清**缓存。
- 复用规则：**只允许超集复用，且必须校验签名**（`backend/app/backtest/matrix.py:_find_covering_matrix_cache`）。
违反任一条 → 回测读到旧 ext 列，结果「看起来正常但全错」，最难排查的一类。

### R4 `ENRICHED_STORAGE_COLS` 只有 14–15 列，不含 ext_*/signal_*

`backend/app/indicators/pipeline.py:115` 定义 `ENRICHED_STORAGE_COLS`（15 列），
`pipeline.py:1037` 注释明确：ext 列在这条重建路径上 **100% 会被丢弃**。
推论：`rebuild_enriched` 路径可以跳过 ext join；**评分与回测路径不可以**。
任何「重建后因子值全空/回测缺列」的排查，先确认走的是哪条路径。

### R5 未知 `/api/*` 返回 JSON 404，不是 SPA HTML

前端 404 兜底只匹配非 `/api` 前缀（`backend/app/frontend_static.py`）。
好处：客户端不会把 HTML 当 JSON 解析；坏处：拼错路由时拿到的是 JSON `{"detail":"Not Found"}`，
看起来像后端 bug 而非前端路由 bug。调试时先确认路径前缀与 `api/*.py` 里的 `APIRouter(prefix=...)` 一致
（注意 `/api/strategies` 与 `/api/strategy-pool` 是两个不同模块，`/api/backtest` 下还挂着
`/mining`、`/lab`、`/guardian`、`/position-policies` 四个子前缀）。

---

## 附：相关文档

| 文档 | 用途 |
|---|---|
| `hermes_bridge/R22_INVARIANTS_AND_BASELINES.md` | 不变量 I1–I20、基线锁（唯一口径，勿改） |
| `hermes_bridge/CLEANUP_R27.md` | 清理轮次的删除清单与回滚点 |
| `hermes_bridge/DATA_FIELD_DICTIONARY.md` | 字段语义字典（唯一口径，勿改） |
| `AGENTS.md` / `操作说明书.md` | 面向人的操作说明 |
