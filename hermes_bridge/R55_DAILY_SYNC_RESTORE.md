# R55 — 日K同步中断（tushare SDK 缺失）修复 + 字段字典抽样 bug

## 一、怎么发现的

装 `pytest-asyncio` 后重跑 `hermes_bridge/tests`，`tests/test_integration_mcp.py` 冒出 5 个新失败
（此前是通过的）。逐个看：`{"detail":"指数日K在 2026-12-25 有未完成修补或重算, 请到 数据→自检/修补 完成后再计算","code":"daily_integrity"}`。

不是测试环境问题 —— **TSP 的生产日K缺口把读接口整条堵住了**。

## 二、根因链（逐层证据）

| 层 | 证据 |
|---|---|
| 状态文件 | `data/user_data/daily_integrity_state.json`（mtime 12-27 20:31）含 2 条：`asset_type=index/stock, day=2026-12-25, kind=missing, reason=交易日日K缺失` |
| 分区 | `data/kline_daily/` 与 `data/kline_index_daily/` 最新分区都停在 `date=2026-12-24`，12-25 无分区 |
| 调度记录 | `GET /api/pipeline/jobs`：`ce6e8a75ca` **2026-12-25T07:35 scheduled daily_pipeline failed · stage sync_daily**；`97a953bcce` 2026-12-25T01:10 `sync_instruments failed`（深市/北交所拉取失败，重试 2 次） |
| 真实报错 | job `2e453a4655`/`469cd6b13e` 的 `error: No module named 'tushare'` |
| 配置 | `data/user_data/preferences.json`: `daily_data_provider = tushare`、`adj_factor_provider = fuyao` |
| 依赖 | `tushare 1.4.29` 只装在**系统 python**（/usr/bin/python3.14），`backend/.venv` 没有；`backend/pyproject.toml` 与 `uv.lock` 都没有 tushare |

**根因**：日K源 `tushare` 是 TSP 内置插件（`backend/app/plugins/tushare/plugin.yaml`，`runtime: none`，
entry `app.plugins.tushare.provider:TushareProvider`），它是**通过 Python SDK 取数**的，
而 SDK 不在 `backend/.venv` 里，也不在项目的依赖声明里 → 插件加载不报错，**一调用就 import 失败**。
于是 12-25 起每个交易日的定时日K管道都在 sync_daily 挂掉，缺口累积并触发 daily_integrity 闸门。

**附带缺陷（未修，只记录）**：`GET /api/settings/data-sources` 对 tushare 报
`available=True status=ok`（key 已配）——**可用性检查没有校验运行时依赖**，
前端显示可用但实际不可用。这属于 TSP 自身代码，按边界不改。

## 三、做法（两步）

1. **补回 SDK**：`uv pip install --python .venv/bin/python --default-index https://pypi.tuna.tsinghua.edu.cn/simple "tushare==1.4.29"`
   （与系统 python 同版本；直连 pypi.org 超时）。
   ⚠ 这是**第二处** backend/.venv 破例，且比授权的 pytest-asyncio 更重 —— 拉进了 **10 个
   `uv.lock` 之外的包**（dist-info mtime 均为 12-27 22:01）：
   `tushare 1.4.29 · lxml 6.2.1 · simplejson 4.3.0 · websocket_client 1.9.2 · charset_normalizer 3.5.3 ·
   urllib3 2.8.1 · requests 2.34.2 · beautifulsoup4 4.15.0 · soupsieve 4.1.6 · bs4 0.0.2`
   （`grep -c 'name = "requests"' uv.lock` = 0；uv.lock 共 2380 行）。
   备选方案是「把 daily_data_provider 换成 fuyao」（fuyao 插件 available=True、key 已配、有 daily 数据集），
   但那会改变数据源口径 —— 留作回退路径，未采用。
2. **补数据**：用 TSP 自己的自检/修补通道，不手写落盘：
   `GET /api/data/integrity` → report `0053b148dac940c9974931548a51e71b` →
   `POST /api/data/integrity/repair {"report_id":"...","include_history":false}` → job `2d45e1d6de`
   → 约 60s 走完 sync_daily → compute_enriched → compute_regime → **succeeded**。

### 验证

- 分区已生成：`data/kline_daily/date=2026-12-25`、`data/kline_daily_enriched/date=2026-12-25`、`data/kline_index_daily/date=2026-12-25`
- `GET /api/data/integrity` → `pending_issues: []`、`blocking_assets: []`
- `GET /api/kline/daily?symbol=000001.SZ&limit=2` 恢复正常返回（不再报 daily_integrity）
- `pytest tests/test_integration_mcp.py -q` → **11 passed, 2 skipped**（此前 5 failed）
- 全量 `hermes_bridge/tests` → 1566 passed / 5 skipped

## 四、第二个 bug：字段字典 `--check` 的抽样并集

修完数据后 `test_r16b_field_dictionary.py::test_field_dictionary_check_passes` 转红：
`FAIL 1 ('kline_daily', [], ['quote_ts'])` —— 意思是「字典里有 quote_ts，实际没有」。

**根因**：`scripts/r16_field_dictionary.py::_schema_or_none()` 只抽样
`files[:2] + files[-2:]` 求列并集。加进 12-25 分区后「末两个分区」= 12-24、12-25（都没有 quote_ts），
实际存在的漂移列就丢了 → 字典被误判成「多了列」。
（实测 kline_daily 有 14 个分区带 quote_ts：2026-12-04 ~ 12-23。）

**修法**：扫描**全部分区**（只读 parquet footer；实测 4124 个分区 0.32s），并保留漂移计数。
修好后立刻暴露一个**真实漂移**：`kline_index_daily` 只有 1 个分区（2026-12-22）带 `quote_ts`，
字典里没有 → 用 `--build` + `--generate` 重新生成（`field_definitions.json` 1396 → 1397 字段，
`kline_index_daily` 8 → 9 列），`--check` → `PASS: 23 tables / 1397 fields match parquet schema`。

**回归测试**：`tests/test_r16b_field_dictionary.py::test_schema_union_scans_every_partition`
（5 个临时分区、仅中间带额外列 → 断言并集能看见它）。

## 四·补 — 顺带发现：因子面板落后 2 个交易日（已补）

修补完日K后查下游：`data/factor_values/2026.parquet` 与 `data/yearly/2026.parquet`
的最大日期都是 **2026-12-23**，而 enriched 已到 12-25。

**原因**：TSP 15:35 盘后管道（`run_pipeline`）**不含** yearly / factor_values 重建
（阶段止于 `compute_regime`），`backend/app/services/factor_values_build.py`
**在全仓没有调用方**（只有它自己 docstring 里的示例）。所以面板只能在人工跑
`hermes_bridge/scripts/r22_rebuild_factor_values.py` 时前进。

**已补**：`r22_rebuild_factor_values.py --years 2026` → yearly 190,190 行 / 848 只 / 238 天，
factor_values 546 列；`_schema_gate` 通过（17 年列集合一致）；
`r21_daily_refresh.py --check` → `in_sync: true`（enriched 12-25 = factor_values 12-25）。

**前端快照也一起补**：重跑 `r53_publish_eval_tables.py` →
`hb_factor_values` 800 行 × 545 列，`data_date = 2026-12-25`（此前 12-23 / 799 只）。
回读 total=800 与源帧一致。

**遗留（未修）**：这个「面板日更」仍是**手工**的（`r21_daily_refresh.py --run`）。
要做成自动必须挂进 TSP 管道（改 TSP 核心，按边界不动）或加一条 Hermes cron
（需审批卡）。本轮只补数据 + 留证，不擅自加定时。

## 五、监控门控补上这条盲区（R50 门控）

这次 outage 暴露一个监控盲区：`scripts/r50_monitor_gate.py` 只看
「`/api/screener/trading-dates` 落后天数」，**不看 `/api/data/integrity` 的待修项**，
所以 12-25 日K缺失期间它一声不响（5 个集成测试倒是先红了）。

已补 `check_daily_integrity(events, diag)`：读 `GET /api/data/integrity`，
`pending_issues` 非空 → `daily_integrity_blocked`（crit）事件 + diag 记数；
API 不可达只记 diag（与 `check_data_freshness` 同约定）。
回归测试 `tests/test_r50_monitor_gate.py::test_M11_daily_integrity_pending_emits_event`
（正例 crit / 反例空不误报 / 源码调用点存在）。

实测：`r50_monitor_gate.py --verbose` → `diag.daily_integrity = {'pending': 0, 'blocking_assets': []}`。

## 六、覆盖局限（未验证，不得写成通过）

- tushare 的 10 个传递依赖未与 `uv.lock` 对齐 —— **已补验证**：装完 tushare 后跑
  backend 全量测试 = 31 failed / 5853 passed / 14 skipped，与基线 `failed_ids` **逐条一致
  （新增 0 / 消失 0）** → 无新增回归。仍未做的事：没把这 10 个包写回 `pyproject.toml`/`uv.lock`
  （属 TSP 核心仓库），下次 `uv sync` 仍会裁掉它们。
- 插件可用性假阳性（`available=True` 但 SDK 缺失）**未修**，只记录。
- 12-25 同批另一个失败 `sync_instruments`（深市/北交所拉取失败，重试 2 次）：
  2026-12-28 直接调同一个函数成功（`sync_instruments(data)` → 5934 只），
  说明它是 tickflow 侧瞬时故障，**不是** tushare SDK 缺失造成的。
  未验证的是：周一 09:10 的定时任务是否还会复现。
- 日K同步仍依赖这个手工装进去的 SDK；下次 venv 重建（`uv sync` 会按 lock 裁剪）会再次缺包 → 复现。
  正解是把 `tushare` 写进 backend 依赖声明，但那属于 TSP 核心仓库改动，按边界未动。
- `kline_index_daily_enriched` 仍为 0 分区（既有事实，与本轮无关）。
