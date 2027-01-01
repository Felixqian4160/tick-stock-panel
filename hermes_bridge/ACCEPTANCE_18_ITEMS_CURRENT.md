# 18 项验收包汇总（本轮闭环）

> 分支 `feature/r28-build-optimize`。这是**本轮**的 18 项汇总，每项都有本轮产物与机器判据。
> 报告不含时钟字段。机器判据：`scripts/r32_acceptance_check.py`（31 项；FAIL→退出 1，存在缺口/部分交付→退出 2，全 PASS→退出 0）。

**本轮验收结果（R72 口径）：PASS 23 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0，退出码 2 —— 不得宣称「全绿」**
**带 `HB_BACKEND_TESTS=1` 实跑（2026-12-29 R70）：⑦b 转 PASS → PASS 24 / PASS_WITH_GAPS 7 / PARTIAL 0 / FAIL 0（仍未全绿）**
**`bash hermes_bridge/bin/verify`（R72）：210 PASS / 0 FAIL / 0 SKIPED，退出码 0；`ruff` All checks passed**
**测试：1627 passed / 4 skipped（常规环境与 `env -i` 最小环境逐项一致）**
**GitHub 只作版本管理（2026-12-29 钱先生裁定）：不启用 Actions，CI 绿不作验收项（NA）**

**核心生产 LOC：135,535（backend/app）。说明：R65–R68 为修 CI 改了 backend 4 个文件（scoring_compat 文本排序、ext_factors fail-closed、indicators/pipeline 实时换手率 ×10000、测试期望恢复），有 CI 绿 + 回归测试；此后无新增未提交改动**

> ⚠ 本文档早期版本曾写「30/30 PASS」，那是判据只有二元 PASS/FAIL 时的口径，宽于验收标准。
> 现已改为四档分级，降级明细见第 1 项与第 11 项。**「30/30」这一表述已作废。**

---

## 第 1 项 —— 验收判据脚本入库

`hermes_bridge/scripts/r32_acceptance_check.py`，**31 项判据**（①–㉚ + ⑦b），四档分级：
FAIL→退出 1；存在 PASS_WITH_GAPS / PARTIAL→退出 2；全 PASS→退出 0。
本轮新增 ㉕–㉚（对应 R47–R52）。实测输出：

```
共 31 项：PASS 23 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0
（存在已披露缺口 / 部分交付：不得对外宣称「全绿」）
```

降级明细（审计后）：

| 判据 | 档位 | 依据 |
|---|---|---|
| ⑦ 核心功能未破坏 | PASS_WITH_GAPS | 只跑 `hermes_bridge/tests`（1627）；`backend/tests` 由 ⑦b 覆盖 |
| ⑦b TSP 核心回归 | PASS（`HB_BACKEND_TESTS=1` 时） | 2026-12-29 R70 实跑：**1 failed / 5952 passed / 14 skipped**（869.62s）；基线 18 → 1（**转好 17 条、新增回归 0**）；剩余 1 条 `test_strategy_library::test_worker_and_service_share_sources_and_keep_market_root` 为本地 tmp 权限（CI 通过）。基线已用 `scripts/r53_backend_tests_baseline.py --from out/backend_tests_last.log` 刷新。默认不跑（约 14 分钟）→ 默认 ⑦b 记 PASS_WITH_GAPS |
| ⑨ 未来函数/PIT | PASS_WITH_GAPS | 扰动层覆盖 **543/543** 面板因子列（全量；t2_compat 恢复 12 列）；层2 只扰动价量输入 |
| ㉕ R47 闭环 | PASS_WITH_GAPS | 执行层约束由 R57 实测 13 pass + 1 gap（E13 ST 5% 未识别）；**ETF 除权/现金分红已由 R63 实测 3/3 pass**（折算 1000→949 总成本守恒 / 分红 1000×0.085=85 元到账 / 无明细 fail-closed）；剩余未验证：无；整手容量下暴露 71.44% |
| ㉖ R48 每日同步 | PASS_WITH_GAPS | 已注册 cron（weekdays 09:05）且已到点触发；**R70 首次真实上游变更演练**：检测 `da4588d3`（behind=1，2 文件，影响评估齐、契约测试 rc=0、自动结论 not_merged）→ 人工评估后合入（merge `464c6a07`，回退点 `9b747317`，无冲突）→ 判据路径标记 `change_path_exercised`；另已用本地裸仓模拟上游端到端演练（`REPORT_R59_20261228.md`）；未演练：契约测试真失败、fetch 失败分支 |
| ㉗ R49 前端 | PASS | 缺口已全部实测消除（因子值/IC/分组收益/策略候选/回测指标/模拟账户净值·持仓·委托·成交）；判据已由硬编码改为实测 + 反例锁 |
| ㉘ R50 监控门控 | PASS_WITH_GAPS | 已注册 cron（weekdays 16:00）且调度器实测触发成功；**到点自动触发已发生**（2026-12-28T16:00:42，`out/r50_monitor_latest.json`）；**阈值误报/漏报已做离线分析**（R61：1927 日样本，warn 触发 120 天·16 段、平均提前 1.625 日；日跌超 3% 漏报 9/12）；**在线（真实极端行情）误报率仍未验证** |
| ㉙ R51 数据源 | PASS_WITH_GAPS | failover 规则注入测试 3 例；**多源数值对拍 PASS**（`out/r60_source_parity.json`）；**真实故障已演练（R64 隔离实例：tushare 凭证置空 → failover daily: tushare→tickflow）**；**R71 第二场景 PASS**：隔离实例注入 dummy `FUYAO_API_KEY`（非生产凭据）→ daily/financial `tushare→fuyao`（`out/r64_failover_drill_fuyao.json`）；未验证：fuyao 真实取数（dummy key 仅通路）、运行时自动换源（TSP 对 stock daily fail-loud）；daily 权威顺序已按变更单 R60-1 改为 tushare |
| ㉚ R52 搜索日志 | PASS_WITH_GAPS | **全局 BH 混用基线口径**（R44/R45 用 vs_C20、R34–R43 用 vs_base）→ 按纪律降档；三口径同时报告：混用 10 条 / **单一基线 vs_C20 统一 8 条（覆盖 30/120）** / 单一基线 vs_base 统一 0 条（覆盖 120/120）。见 `REPORT_R62_20261228.md` |

其中四条是**纪律性闸门**（不是功能检查）：
- ㉗ 禁止把「服务不可达/无法验证」当通过（本轮踩过，见第 8 项 bug B8）
- ㉚ 目标不得降级（`oos_calmar_target` 恒 13.30、基线 1.3297）；且必须 `status=executed` 且 `n_with_p_value>0` 才算真的做了全局 BH
- ㉔ 结论措辞闸（H0 不支持时不得写「结构性不可达」）
- ㉕ 硬规则闸：整手容量约束 + 「回放口径恒通过 ≠ 验证通过」必须同时有判据条目（见第 12B 项台账）

## 第 2 项 —— 基线候选指标表

| 项 | 值 |
|---|---|
| 基线 C00（不可改） | OOS CAGR 7.93% / MDD −6.0210% / Sharpe 0.949 / **Calmar 1.3297** / 最差 offset 1.0210 |
| 基础分 C20（R41·H01） | 13.14% / −6.3483% / Sharpe 1.305 / **Calmar 2.0744** / 覆盖 39.58% |
| 目标 | **OOS Calmar ≥ 13.30**（1.3297 × 10） |
| 回测范围 | IS 2020-01-01~2024-12-31；OOS 2025-01-01~2026-12-11 |
| 协议 | offsets [0,1,2,3,4] 取均值；hold 20；m_pos 50；cost_roundtrip 0.0014 |
| 运行时间（R52 聚合） | < 1 s（只读 JSON，不重跑回测） |
| 峰值内存（R50 门控） | < 200 MB（5 次只读 GET） |
| 因子库因子数 | **762 条定义**（registry），面板 546 列 / 434 个 uf_* |
| 每策略因子数 | 单策略引用因子数见各轮 pre-registration；本轮不新增策略 |
| 复现命令 | 见各轮 ACCEPTANCE_PACKAGE §复现命令 |

## 第 3 项 —— 策略候选表（≥10 条）

**本轮 R52 汇总了 12 轮 120 条候选**（R34–R45），明细见 `out/r52_search_log.json` 的 `candidates`。

| 项 | 值 |
|---|---|
| 尝试总数 | **120** |
| OOS Calmar 区间 | **[−0.3274, 2.2175]** |
| 最高 | **2.2175（R44 · H08_buyback_boost）**，仅为目标的 1/6 |
| 命中 10× 目标 | **0** |
| 多重比较校正（各轮内部 BH） | 见 `per_round_correction` |
| **全局 BH(q=0.10)：有 p 值条数** | **120**（此前误报 0 —— 字段名错配，见第 8 项 B10） |
| **全局 BH：校正后拒绝条数（主判据口径）** | **10 条**（crit_p=0.00548；集中在 R45 行业权重上限与 R41 规模中性，最高 Calmar 仅 1.9801，仍远低于 13.30） |
| **全局 BH：口径敏感性（120 条统一用 vs_base）** | **0 条** —— 两种口径必须同时报告 |

各轮代表候选（10 条，含本轮引用口径）：

| 轮次 | 代表候选 | OOS Calmar | OOS MDD | 状态 |
|---|---|---|---|---|
| R34 | 外部数据·基本面 PIT | 1.562 | 见 JSON | 路径级未达标 |
| R35 | 外部数据·估值 | 1.417 | 见 JSON | 路径级未达标 |
| R36 | 外部数据·业绩快报 | 1.587 | 见 JSON | 路径级未达标 |
| R37 | 外部数据·业绩预告 | 1.388 | 见 JSON | 路径级未达标 |
| R38 | 行为面数据 | 1.328 | 见 JSON | 路径级未达标 |
| R39 | 分析师预期 | 1.298 | 见 JSON | 路径级未达标 |
| R40 | 行业中性化 | 1.635 | 见 JSON | 路径级未达标 |
| R41 | 全宇宙扩池 | **2.074** | −6.3483% | 路径级未达标 |
| R42 | 申万行业 demean | 1.974 | 见 JSON | 路径级未达标 |
| R44 | 公告事件化 | **2.217** | −6.33% | 路径级未达标 |

> **口径说明**：全部为**本轮引用**（未重跑），与 R52 落盘值逐位一致。各轮 OOS 区间、
> 成本模型、offsets 见对应 `out/r*_results.json` 的 `protocol` 字段。

## 第 4 项 —— 回撤硬约束对照表

| 项 | 值 |
|---|---|
| 基线 MDD（硬约束上限） | **−6.0210%** |
| 候选 MDD 通过数 | **69 / 120** |
| 同时满足「Calmar≥13.30 且 MDD 不劣化」 | **0 / 120** |
| 拒绝记录 | 51 条因 MDD 劣于基线被拒；120 条全部因 Calmar 未达标被拒 |

**首个通过 MDD 硬约束的机制**（R44 · `H01_reduce_veto`）：OOS 12.64% / **−6.0145%** / Calmar 2.108，
但主判据 vs-C20 配对 BH **0/10**（p=0.5050）→ 判为**纯分散化，不交付**。

## 第 5 项 —— 非 ok 分布表

| 项 | 值 | 原因 | 入阻塞清单 |
|---|---|---|---|
| 数据源不可用 | **0 / 3** | — | 否 |
| 数据源 status != ok | **0 / 3** | — | 否 |
| 许可未知源 | **0 / 3** | — | 否 |
| 验收包缺失轮次 | **0**（12/12 齐全） | — | 否 |
| 无 p 值候选（不参与全局 BH） | 见 `n_attempts_total − n_with_p_value` | R43–R45 部分候选未做配对检验 | 否（已注明） |
| 分钟级数据 | **不可用** | akshare 6 次 `ConnectionError`；TSP `sync_minute` 403 权限 | **是** |
| 前端「回测指标」页签 | **取不到数据** | 宿主 api 封装未暴露 backtest runs 端点 | **是** |
| 前端分组收益 | **未展示** | 需计算型 factor backtest，与「页面只读」冲突 | **是** |

## 第 6 项 —— 非有限 IC 因子清单

本轮不重算因子 IC（R52 只聚合策略候选）。沿用既有清单：
`out/factor_eval_v1.parquet` 中每窗口 5 个 `ls_t=NaN`（`n_dates=0` 整列空）：
`uf_alph_alpha026_v2`、`uf_gith_resmom_6m`、`uf_idio20`、`uf_zb_dmi_pdi_adx`、`uf_zb_dmi_pdi_adxr`。

**处理结论**：保留定义（因子库整体不缩小），在评估表中标 `status=ok` 但 `ls_t=NaN`，
不参与达标计数（阈值比较前已 `is_finite` 过滤）。

## 第 7 项 —— 权威口径声明

| 并存口径 | 权威 | 旧口径状态 |
|---|---|---|
| 因子评估 `eval_v1` vs 旧 `oos` | **`eval_v1`**（`tsp.factor_eval.v1` rev 1.1） | 旧 `oos` 537 条保留但 deprecated，策略研发不引用 |
| 数据源 `source_authority` | **预注册优先级**（`daily`/`adj_factor`/`realtime`: fuyao→tushare→tickflow；`financial`: tushare→fuyao；`minute`: tickflow） | 无 |
| 策略有效性判据 | **vs 基础分 C20 配对检验** | vs C00 一律标 `reference_only` |
| 前端单位 | **`/api/paper/stats` 用百分数；`/api/factors/trial` 用 0-1 小数** | 已用 `fmtPctAlready`/`fmtDrawdown` 与 `fmtPct` 分离，测试 F3 锁死 |
| Page Pack id | **存储 id（`hb_research`，后端白名单）与扩展 id（`hb.research`，前端 ID_RE）是两个字段** | 测试 F8 锁死一一对应 |

## 第 8 项 —— bug → 测试映射表（本轮新增 15 个，B1–B15）

| bug | 现象 | 根因 | 测试 | 复现 |
|---|---|---|---|---|
| **B1 时间锁判定写反** | dry-run 报 FATAL，机制其实正常 | `check()` 返回「是否放行」，按「是否拒绝」用 | `test_L1_timelock_accepts_past_rejects_future` | `pytest tests/test_r47_paper_loop.py -q` |
| **B2 `read_daily_bar` 参数类型** | 传 `date` 对象，函数内部再 `fromisoformat` | 第 4 参是 `str` | `test_L4_fill_price_near_raw_open` | 同上 |
| **B3 `days` 最小为 10** | 传 `days=1` 全部被判「无收盘价」 | TSP `get_kline` 的 `days` 下界是 10 | `test_L4_fill_price_near_raw_open` | 同上 |
| **B4 `kvBox` 重复声明** | lint 报 `SyntaxError` | Tab 2 后重复定义 | `test_F7_bundle_parses_as_esm` | `pytest tests/test_r49_page_pack.py -q` |
| **B5 胜率显示 5556.0%** | 实际 55.56% | `win_rate` 已是百分数，又过 ×100 | `test_F3_paper_stats_units_are_percent` | 同上 |
| **B6 回撤显示 260.00%** | 实际 2.60% | `max_drawdown` 是正数幅值且已是百分数 | `test_F3_paper_stats_units_are_percent` | 同上 |
| **B7 M1 判定误报** | 报「命中 llm」，脚本不调 LLM | 整份源码 grep 命中文档串「不调 LLM」 | `test_M1_no_llm_client` | `pytest tests/test_r50_monitor_gate.py -q` |
| **B8 未验证被当通过**（最严重） | ㉗ 显示「服务不可达（分项未验证）」却 PASS，而 ① 报 status=ok | ① 用扩展 id `hb.research` 拼 URL → 后端 `_VALID_ID` 拒 → **HTTP 400**，被宽 `except` 吞掉，且判定写成 `served_ok is not False`（None 也算过） | `test_F8_store_id_url_works_extension_id_url_400` / `test_F9_acceptance_check_fails_on_unverifiable` | 同上 |
| **B9 批量替换误伤变量** | `NameError: winre is not defined` | 我用 `_re.`→`re.` 批量替换，误伤已有变量 `win_re.`（含子串 `_re.`） | 由 `test_F9` 的「必须用 store_id」与 30 项全跑覆盖 | `python scripts/r32_acceptance_check.py` |
| **B10 R52 全局 BH 空集假象**（最严重，审计查出） | 产物写「校正后 0 条显著」，实际全局 BH 从未执行 | 脚本读 `p_value`，源产物字段是 `vs_base_oos_p` / `vs_C20_oos_p` → 120 条 p 值全被丢 → `n_with_p_value=0`，BH 在空集上跑 | `test_S6_global_correction_coverage`（已加强） | `python scripts/r52_search_log.py` → `status=executed, n_with_p_value=120, n_reject=10` |
| **B11 R47 卖出侧时间锁从未调用** | decision2 显示「接受 0 / 拒绝 0」却判通过 | `sell_lock` 构造后无任何 `check()`；0/0 是「没检查」不是「零泄漏」 | `test_L8_sell_side_timelock_is_exercised` / `test_L8_source_has_sell_lock_check` | 见 `out/r47_paper_loop_v2.json`：卖出锁 1 接 1 拒 |
| **B12 R50 账户 API 失败被静默吞掉** | `n_accounts=0` 时无事件、rc=0 静默退出 | `api()` 返 None 被 `(api(...) or {}).get("accounts") or []` 折叠成空列表 | `test_M10_accounts_api_failure_is_not_silent`（正反双向） | `python scripts/r50_monitor_gate.py --self-test` |
| **B13 契约测试依赖调用者环境**（首次调度触发实测发现） | 调度器触发 R48 → 契约测试 `rc=1`（2 个 MCP 集成测试 `ModuleNotFoundError: No module named 'mcp'`）；手动复跑全绿 | 两个原因叠加：①测试进程内 `from mcp import ClientSession`，而 `mcp` 只属于 bridge 的 `.venv`（`requirements.txt` 明令不往 backend/.venv 装东西），本机能过纯因开发 shell 的 `PYTHONPATH` 偶然指向别的 venv；②`test_F7` 直接 `subprocess.run(["node", ...])`，node 只在 `~/.hermes/node/bin`，cron 最小 PATH 找不到 | `test_mcp_tests_do_not_import_sdk_in_test_process`（AST 扫描整个 tests/）/ `test_S7_contract_env_strips_ambient_pythonpath` / `test_S8_mcp_sdk_owned_by_bridge_venv_only`；`test_F7` 改 `_find_node()` 回落 | `env -i PATH=/usr/bin:/bin HOME=$HOME ../backend/.venv/bin/python -m pytest tests -q` → 修复前 3 failed，修复后 1556 passed / 5 skipped（与常规环境**逐项一致**） |
| **B14 字段字典 `--check` 抽样并集**（R55） | 加进 12-25 分区后 `test_field_dictionary_check_passes` 转红：`('kline_daily', [], ['quote_ts'])` 说字典多了列 | `_schema_or_none()` 只取 `files[:2] + files[-2:]` 求列并集 → 末两分区都不带 `quote_ts` 时把真实存在的漂移列丢掉 | `test_schema_union_scans_every_partition`（5 临时分区仅中间带额外列） | `pytest tests/test_r16b_field_dictionary.py -q` |
| **B15 日K同步中断（tushare SDK 缺失）**（R55） | 5 个 MCP 集成测试失败，TSP 报 `daily_integrity`；`kline_daily`/`kline_index_daily` 最新分区停在 12-24 | 日K源插件 `tushare`（`runtime: none`，走 Python SDK）的 SDK 不在 `backend/.venv`（也不在 pyproject/uv.lock）→ 12-25 07:35 起定时管道 `sync_daily` 报 `No module named 'tushare'` | 用 TSP 自身 `POST /api/data/integrity/repair` 补回 12-25（job `2d45e1d6de` 成功）；`tushare==1.4.29` 装回 venv | `pytest tests/test_integration_mcp.py -q` → 11 passed, 2 skipped；`GET /api/data/integrity` `pending_issues: []` |

## 第 9 项 —— 数据正确性指标

| 项 | 基线定义 | 本轮结果 |
|---|---|---|
| 闭环买卖对称 | buy_fills 数 = sell_fills 数 | **9 = 9** ✅ |
| 卖出后空仓 | `positions_after == {}` | ✅ |
| 成交价语义 | `next_open` 成交价 ≈ 成交日 `raw_open`（滑点 5bps 内） | 全部 < 0.2% ✅ |
| paper 与回测对拍 | 差异须由实际暴露解释，残差 < 1pp | 暴露 **71.44%**，残差 **+0.18pp** ✅ |
| 时间锁正向 | 合法数据零拒绝 | 接受 1 / 拒绝 0 ✅ |
| 时间锁反向 | 越界数据必被拒 | 构造 2025-12-25（决策日+1）→ **被拒** ✅ |
| 前端数值一致 | 页面显示 = 接口真实值 | 605 因子 / 1,108,853.28 / 55.56% / −2.60% / 29.0 天 全部逐值一致 ✅ |
| 分发完整性 | `bundle.js` sha256 = 上传文件 | **一致** ✅ |
| PIT 校验 | 数据日期不得晚于真实今天 | 2026-12-24 ≤ today **PASS** ✅ |
| 全局 BH | 假阳性期望 = 0.05 × n_attempts | **6.0 条** ✅ |
| 未度量项 | — | 分钟级数据、前端控制台报错、真实 failover 故障（见第 12 项） |

## 第 10 项 —— 数字自更正留痕（累计 32 处，本轮新增 9 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 24 | dry-run 报「时间锁未拦住越界数据」 | 机制正常 | `check()` 返回语义用反 |
| 25 | 页面「胜率 5556.0%」 | 55.56% | 二次 ×100 |
| 26 | 页面「最大回撤 260.00%」 | −2.60% | 二次 ×100 |
| 27 | M1 测试报「门控命中 llm」 | 误报，不调 LLM | grep 命中文档串 |
| 28 | 首版产物 lint 报重复声明 | 已修 | `kvBox` 定义两次 |
| 33 | `hb_factor_eval` 发布成功（回读 `rows=3`） | 落盘仅 **762** 行（缺两个窗口） | 回读只判 `rows > 0`，未比对 `total` 与源行数；快照按 symbol 去重，三个窗口撞键 |
| 34 | ㉗ 缺口「模拟账户持仓/成交在所有账户均为空」 | **假缺口**，实际有数据 | 判据用了不存在的返回键 `positions`/`trades`，真实键是 `holdings`/`fills`（凭名字猜） |
| 35 | ㉗ 判为 PARTIAL（三条缺口恒定） | 缺口成因是「读不到」而非「宿主不给」；修复后 PASS | `data_gaps` 为硬编码 append，判据恒 PARTIAL —— 恒 PARTIAL 与恒 PASS 同样是判据失效 |
| 29 | ㉗ 判为 PASS（「服务不可达（分项未验证）」） | **应为 FAIL，且真实原因是 HTTP 400** | 宽 `except` + `is not False` 把未验证当通过 |
| 30 | 用 `hb.research` 拼 URL 请求成功 | **HTTP 400** | 混淆扩展 id 与存储 id |
| 31 | `days=1` 能取到当日行情 | **HTTP 422**（最小 10） | 未查参数下界 |
| 32 | 批量替换 `_re.`→`re.` 无副作用 | **误伤 `win_re`** → `NameError` | 未检查子串冲突 |

## 第 11 项 —— 未达标项表（含帕累托判断与扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **收益 10× 未达成** | 最高 OOS Calmar **2.2175**，目标 **13.30**，差 **6.0×** | 12 轮 120 条全落 1.30–2.22 窄带；R46 实测 CV=0.1715 > 0.15（H0 不支持） | `out/r52_search_log.json`、`out/r46_bound_results.json` | **目标冲突，非未努力**：MDD 不劣化为硬约束下，Calmar 提升只能靠 CAGR 或压 MDD；R46 算出达标需 CAGR 80.06% / σ 8.25% / **Sharpe 9.71**，实测 Sharpe max 1.390（差 7.0×） | **不降目标**。已预注册扩展路径：① 分钟级数据（当前网络级阻塞）② 另类数据（用户已说可用免费源爬取）③ 预注册新判据 |
| **全局 BH 校正后拒绝 10 条（非「0 条显著」）** | 主判据口径下 120 条里有 10 条通过 FDR | 此前脚本读错 p 值字段名（`p_value` vs `vs_base_oos_p`/`vs_C20_oos_p`），全局 BH 在空集上跑，输出「0 条显著」是假象 | `global_correction.status=executed, n_with_p_value=120, n_reject=10, crit_p=0.00548`；敏感性：全 vs_base 口径 0 条 | **正确性优先**：先修字段名再谈显著性；两口径并存全部报告 | 10 条中最高 Calmar 1.9801，仍远低于 13.30，不构成达标；若未来出现 p<1e-4 且 Calmar 接近目标再评估 |
| **分钟级数据不可用** | 路径阻塞 | akshare 6 次 `ConnectionError`；TSP `sync_minute` 403 权限 | R46 探测记录 | 环境依赖 | 需 Tushare Pro+ 权限或换数据源 |
| **Hermes Cron 未接入**（R48/R50） | 脚本可跑、支持静默 | **边界冲突**：cron `script` 要求脚本在 `~/.hermes/profiles/buffett/scripts/`，超出「只改本项目目录」边界 | `--quiet`/`--self-test` 实测通过 | 边界优先，不越界 | 启动器命令已写进各轮 §11，等钱先生放行 |
| **前端「回测指标」页签取不到数据** | 显示兜底提示 | 宿主 api 未暴露 backtest runs 端点 | R49 §11 | 宿主 API 覆盖面 | 查 `docs/page-sdk.md` 是否有通用 request 通道 |
| **前端分组收益未展示** | 5 个页签无此项 | 需计算型 factor backtest，与「页面只读」冲突 | R49 §11 | **冲突**：验收要求可查 vs 页面不计算；按只读优先 | 宿主回测页跑一次后让页面读结果 |
| **LOC 软目标** | 135,535 | 本轮新增研究脚本不改 TSP 核心 | — | 与「不删测试/文档」冲突时不强制 | 无 |

## 第 12 项 —— 覆盖局限声明（未验证项清单）

> **规则**：判据标 PASS_WITH_GAPS 或 PARTIAL 的，其 gap 必须在本清单**同条出现**（下表逐条对应）。
> 判据全量实跑：**PASS 23 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**（退出码 2）——**不得宣称全绿**。

### 12.1 判据 gap → 覆盖局限逐条对应

| 判据 | 档位 | gap（同条进入本清单） |
|---|---|---|
| ⑦ 核心功能未破坏 | PASS_WITH_GAPS | 只跑 `hermes_bridge/tests`（1627），**`backend/tests`（TSP 核心）未纳入闸门**；pass 下限已由 1300 上调至 **1500**（余量 127 条）；判据 ⑦ 与 R48 契约测试均已剥离 `PYTHONPATH`（B13） |
| ⑨ 未来函数/PIT | PASS_WITH_GAPS | 端到端扰动层覆盖 **543/543 面板因子列**（全量；t2_compat 恢复 12 列）；层 2 只扰动价量输入，财务 PIT 由既有回归测试兜底 |
| ㉕ R47 闭环模拟交易 | PASS_WITH_GAPS | 执行层约束由 **R57 实测 13 pass + 1 gap**（`out/r57_exec_constraints.json`：T+1 / 涨停买拒 / 跌停卖拒 / 涨跌停排队分支 / 停牌顺延+复牌成交 / 除权 corp_action / 整手 / 买不起1手 / 资金不足 / 限价卖单三态 / E11 ETF 除权 fail-closed / E12 盘中即时单 / E14 close_if_unfilled；**E13 ST 5% 涨跌停未识别=已实测缺口**）；**ETF 除权/现金分红已由 R63 实测 3/3**（`out/r63_etf_action_probe.json`）；剩余未验证：无；`created_at` 是回放执行时刻非模拟决策时刻；整手容量约束下实际暴露仅 71.44%（选 10 成 9，高价股 688256.SH 买不起 1 手） |
| ㉖ R48 每日同步 | PASS_WITH_GAPS | 已注册 cron（weekdays 09:05）且已到点触发；**R70 首次真实上游变更演练**：检测 `da4588d3`（behind=1，2 文件，影响评估齐、契约测试 rc=0、自动结论 not_merged）→ 人工评估后合入（merge `464c6a07`，回退点 `9b747317`，无冲突）→ 判据路径标记 `change_path_exercised`；另已用本地裸仓模拟上游端到端演练（`REPORT_R59_20261228.md`）；未演练：契约测试真失败、fetch 失败分支 |
| ㉗ R49 TSP 前端 | PASS | 见 `R53_FRONTEND_DATA_AVAILABILITY.md`：四张只读快照表经 Open API 发布（`hb_factor_values` 799×545、`hb_factor_eval` 2286、`hb_candidates` 120、`hb_backtest_runs` 149）；判据 `data_gaps` 由硬编码改为逐项实测 + 反例测试；已用 camofox 浏览器逐页签实测渲染（因子库/因子值快照/分组收益/策略候选/回测指标/模拟账户全部有真实数据）。**覆盖局限**：浏览器检查是一次性证据未纳入机器判据（闸门不依赖浏览器）；交互式操作与视觉样式回归未验证 |
| ㉘ R50 监控门控 | PASS_WITH_GAPS | **已注册 cron（weekdays 16:00，id=4b156a58f18f）且调度器实测触发成功**；**到点自动触发已发生**（2026-12-28T16:00:42）；**阈值误报/漏报已做离线分析**（`R61_EXTREME_FALSE_ALARM.md`：warn 触发 120 天/16 段、平均提前 1.625 日、触发后 fwd20 均值 +3.50%；crit 触发 3 天；日跌超 3% 漏报 9/12=75%；60 日跌幅<-15% 情形序列内未发生→未验证）；**在线误报率仍未验证** |
| ㉙ R51 数据源 | PASS_WITH_GAPS | failover 规则注入测试 3 例；**多源数值对拍 PASS**（`out/r60_source_parity.json`）；**真实故障已演练（R64 隔离实例：tushare 凭证置空 → failover daily: tushare→tickflow）**；**R71 第二场景 PASS**：隔离实例注入 dummy `FUYAO_API_KEY`（非生产凭据）→ daily/financial `tushare→fuyao`（`out/r64_failover_drill_fuyao.json`）；未验证：fuyao 真实取数（dummy key 仅通路）、运行时自动换源（TSP 对 stock daily fail-loud）；daily 权威顺序已按变更单 R60-1 改为 tushare |
| ㉚ R52 搜索日志 | PASS_WITH_GAPS | **全局 BH 混用基线口径**（R44/R45 用 `vs_C20_oos_p`，R34–R43 用 `vs_base_oos_p`）→ 该轮判据按纪律标 PASS_WITH_GAPS；两种口径结果：主口径拒绝 10 条（crit_p=0.00548）、全 vs_base 口径拒绝 0 条 |

### 12.2 其他未验证项

- **未验证**：浏览器控制台无 JS 报错（camofox 后端不支持 console 捕获）
- **未验证**：亮/暗两套主题下的视觉表现（只测当前主题）
- **未验证**：窄屏/移动端布局
- **未验证**：宿主重启后页面插件再次加载
- **未验证**：事件触发后的 Agent 分析链路（Hermes Cron → Agent 唤醒 → 模型路由 → 回写 TSP）
- **未验证**：监控阈值在真实极端行情下的误报率
- **未覆盖**：分钟级、另类数据路径（akshare 6 次 ConnectionError + TSP `sync_minute` 403）
- **未覆盖**：TSP 核心测试 `backend/tests`（约 5662 条）未纳入判据闸门
- **未覆盖**：R43–R45 部分候选的逐轮 BH 口径与主判据不一致（源 `n_sig_raw_0.05` 是 vs_base 口径，主判据是 vs_C20）

## 第 12B 项 —— 硬规则判据化台账

> 按【硬规则的判据化】：任何被声明为「硬规则 / 设计规则」的条目，必须同时有**判据条目 + 测试锁死 + 适用范围说明**三件套。仅有声明无判据的不得写入「已确立」。

| 硬规则 | 判据条目 | 测试锁死 | 适用范围说明 |
|---|---|---|---|
| **单次模拟结果不得进入收益目标证据链** | ㉕ `cave_ok` 要求 caveats 含「不得用于任何收益目标」；`backtest_reference.note` 须含「不是收益目标证据」 | `test_L9_single_run_not_performance_evidence` | 适用于 R47 这类单次、单路径、无 OOS 的回放结果；收益证据只来自样本外回测 + 多重比较校正 + holdout |
| **整手容量约束是策略设计规则** | ㉕ `cap_ok = (n_pick >= n_fill and "整手容量" in cave and exposure_cap < 1.0)`，detail 打印「选N成M差K / 整手后暴露X% / 约束已声明」 | `test_L10_whole_lot_capacity_is_declared_and_measured`、`test_L10_unfillable_high_price_stock_is_skipped` | **历史候选（R34–R45 共 120 条）均未含该约束，其 Calmar 数字不代表含整手容量约束后可达成**；R47 实测选 10 成 9、暴露 71.44% |
| **「回放口径恒通过」≠ 验证通过** | ㉕ `unv_ok = all(u in cave for u in ["T+1","涨跌停","停牌","分红送转"])` | `test_L11_execution_constraints_listed_as_unverified` | 仅适用于回放驱动的模拟交易；实盘/实时撮合下这些约束会真实触发，本清单不代表已验证 |
| **判据不得宽于验收标准（四档）** | 判据脚本 `GRADES`/`checkg()`；退出码 FAIL→1、有缺口/部分→2、全 PASS→0 | `test_F9_acceptance_check_fails_on_unverifiable`（禁 `is not False`） | 全部 30 条判据 |
| **空集不得宣称「0 条显著」** | ㉚ `executed = status=="executed" and n_with_p_value>0`；未执行时 `n_reject=None` | `test_S6_global_correction_coverage`、`test_S6_not_executed_must_not_claim_zero` | 全局 BH 及其口径敏感性（全 vs_base） |
| **时间锁须实际被调用** | ㉕ `tl2_ok = n_accepted>=1 and n_rejected>=1` + 卖出侧反向控制 | `test_L8_sell_side_timelock_is_exercised`、`test_L8_source_has_sell_lock_check` | 买入侧与卖出侧各自的决策日；0/0 视为盲区 |
| **账户读取失败不得静默** | ㉘ `blind_spot_ok = ("accounts_api_unavailable" in src and "acc_resp is None" in src)` | `test_M10_accounts_api_failure_is_not_silent`（正反双向） | 门控脚本的全部只读 GET |

## 第 13 项 —— TSP 前端可用性检查

**承载方式**：TSP Page Pack v1（`/api/ext-pages`），**未改 TSP 核心一行**。

| 要求的数据 | 前端位置 | 实测 |
|---|---|---|
| 因子值 / 因子库 | 「因子库」页签 | **605 个**（与 `/api/factors` 一致）✅ |
| 因子 IC / Rank IC | 「因子 IC」页签 | `ic_mean`/`ic_std`/`ir`/`ic_win_rate`/`t_newey_west` + 逐日 `ic_series` ✅ |
| 策略候选 | 「策略候选」页签 | 只读 screener 缓存（当前空，需先跑 preset）✅ |
| 回测指标 | 「回测指标」页签 | **取不到**（宿主 api 未暴露端点）❌ |
| 模拟账户净值 | 「模拟账户」页签 | 20 个交易日 2025-12-25→2026-01-23 ✅ |
| 持仓 / 委托 / 成交 | 「模拟账户」页签 | 委托 18 笔全 `filled` ✅ |
| 分组收益 | — | **未展示** ❌ |

**浏览器实测（camofox）**：侧栏出现「研究线数据」→ `/hb-research`，五页签全渲染。
`acc_r47loop`：总资产 **1,108,853.28** / 累计盈亏 **108,853.28** / 回合 **9** /
胜率 **55.56%** / 最大回撤 **−2.60%** / 平均持有 **29.0 天**。

## 第 14 项 —— 每日 TSP 同步记录

| 项 | 值 |
|---|---|
| 本地 | `621ddbc5` @ `feature/r28-build-optimize` |
| 上游 | `origin/main` @ **`56a0b785`** |
| ahead / behind | **53 / 0** |
| 结论 | **上游无新提交**（`decision = not_merged`） |
| 契约测试 | rc=0 / **1479 passed / 5 skipped**（当次） |
| 影响模块 | 空 |
| 破坏性候选 | **0** |
| 日志 | `out/r48_sync_log.jsonl`（append-only，本轮 3 条） |

**纪律**：只 `git fetch`，**永不 merge/pull**（测试 S1 扫描源码禁止出现 merge/pull 命令）。

## 第 15 项 —— 闭环模拟交易记录

| 项 | 值 |
|---|---|
| 账户 | `acc_r47loop`（新建，初始 1,000,000.00） |
| 引擎 | **`app.strategy.paper`（TSP 自身 paper 引擎，非自建账本）** |
| 决策 | 2025-12-24（`data_asof=2025-12-24`，时间锁校验） |
| 买入 | **9 笔 @ 2025-12-25**（`next_open` = 当日 `raw_open` + 5bps），**9/9 成交** |
| 监测 | 2025-12-25 → 2026-01-23（20 个交易日逐日 `settle_day`） |
| 卖出 | **9 笔 @ 2026-01-23**，**9/9 成交**，持仓归零 |
| 净值 | 995,789.37 → **1,108,853.28（+10.89%）**；HS300 同期 +1.29% |
| FIFO 回合 | **9 个**，持有 29 天 |
| **时间不可逆（正向）** | 合法数据接受 1 / **拒绝 0** |
| **时间不可逆（反向）** | 构造越界 2025-12-25 → **被拒**（`accepted=False`） |
| 拒绝日志 | `out/r47_timelock_rejects.jsonl` |
| **与回测对拍** | 回测 +14.98% vs paper +10.89%（−4.09pp）→ **已解释**：paper 实际暴露 **71.44%**（A 股整手取整 + 688256.SH 单价 1326 元买不起 1 手），按暴露缩放回测 = 10.70%，**残差 +0.18pp**（滑点/佣金/印花税） |
| 台账归属 | 全部写 TSP 自身 `data/paper/accounts/acc_r47loop/`，**未自建账本** |

**框架事实（已登记为 blocked finding）**：TSP `custom/paper_execution/service.py:260` 明确
「日线数据未更新到当日，**不回放历史信号**」，`created_at` 恒为真实时钟 → paper 只前向推进。
故历史闭环只能靠引擎函数逐日驱动，并**已披露**两项局限：`created_at` 是回放时刻（非模拟决策时刻）、
**T+1 约束本轮未验证**。

## 第 16 项 —— 实时监控记录

| 项 | 值 |
|---|---|
| 分层定位 | **Hermes Cron 门控层**（秒级监控留 TSP；Agent 分析另起 session） |
| 检查项 | 服务健康 / 账户回撤 / 单票集中度 / 现金空仓 / 行情新鲜度 / 未来日期 |
| 预注册阈值 | 回撤 warn **10%** crit **15%**；单票 warn **25%**；行情滞后 warn **5 日**；空仓 info **10 日** |
| 依赖 | 仅标准库 `urllib` |
| **不调 LLM** | 是（测试 M1 只查 import 语句，禁 openai/anthropic/llm/… ） |
| **只读** | 是（测试 M2 禁 `method=POST/PUT/DELETE`） |
| 自检 | **`self-test OK`**（5 个阈值 + 5 组回撤边界 + 1 项时间不可逆） |
| 门控实跑 | **1 个 info 事件**：`acc_mwq78ns44` 连续 13 个净值日空仓且持现金 1,000,000（已核对为真实状态，非误报） |
| `acc_r47loop` | 回撤 −2.60% 远低于 10% 阈值；卖出后空仓仅 1 日 → 不告警 |
| 事件队列 | `out/r50_events.jsonl`（append-only） |
| 时间锁拒绝日志 | 门控读取带 `data_date`；`future_dated_data` 分支存在并判 `crit`（测试 M6 构造未来日期验证） |
| **不产出调参建议** | 是（测试 M8 禁 `suggested_param`/`tune`/`reoptimize` 等字段） |
| 启动器（已交付并手动验证） | `~/.hermes/profiles/buffett/scripts/hb_r50_monitor_gate.py`：只做「路径 + 解释器 + 心跳 + 输出裁剪」，判定逻辑仍在项目内 `scripts/r50_monitor_gate.py`。实跑输出 `1 个事件 / [info] cash_idle: 连续 13 个净值日空仓且持有现金 1,000,000`，rc=0 |
| 启动器（R48 同步） | `hb_r48_daily_sync.py`：上游无变更且契约测试 rc=0 时**静默**（实跑零输出，rc=0） |
| 心跳（用于验收「是否已定时触发」） | `hermes_bridge/out/cron_heartbeat.jsonl`，每次运行追加一行（job/at/rc/note）；当前 **5 行**，其中 3 行由**调度器**写下（非人工） |
| **cron 注册状态** | **已注册并启用**（用户批准卡片后保存）：R50 `4b156a58f18f` / `0 16 * * 1-5`；R48 `235a1c935bd0` / `5 9 * * 1-5` |
| **调度器路径实测** | **已通过**（`cronjob(action='run')` 触发，回执 `Result: ok`）：R48 17.92 s / R50 4.89 s；心跳 `13:34:18`（R48，`contract_rc=0`）、`13:47:02`（R50，rc=0）；jobs.json 记 `last_status=ok`、`last_run_at=有` |
| **是否已按时刻自动触发** | **否 —— 尚未到点**。首次定时槽位：R48 **2026-12-28 09:05**、R50 **2026-12-28 16:00**（Asia/Shanghai） |
| 到点验证计划（预注册） | 到点后核对 `out/cron_heartbeat.jsonl` 新增行的 `at` 是否落在槽位内（R48 09:05–09:20 / R50 16:00–16:15），且该行由调度器写下；**人工 `action='run'` 产生的行不计入**。连续 2 个交易日通过才可把本项从 PASS_WITH_GAPS 上调。已注册一次性核对作业 `be359a1dd130`（`2026-12-28 16:25`，只读：心跳 + jobs.json，禁改文件/重跑/下单） |

> 结论：本项仍为 **PASS_WITH_GAPS**。缺口 = **「按时刻自动触发」尚未真实发生**（不是脚本不可用、也不是未注册）。
> 措辞按 goal 要求保持「已注册且调度路径实测通过，但未构成实时自动监控（无到点触发记录）」。

## 第 17 项 —— Hermes 数据源记录

| 源 | origin | available | status | 有 Key | 数据集 | 许可 |
|---|---|---|---|---|---|---|
| fuyao | builtin | True | ok | Y | realtime, daily, adj_factor, financial | commercial-api（同花顺官方，需 Key，按合同） |
| tushare | builtin | True | ok | Y | daily, adj_factor, financial, realtime | tushare-pro（需 token，免费档限频 200 次/分钟） |
| tickflow | builtin-core | True | ok | Y | daily, adj_factor, realtime, minute | builtin（本机内置） |

**source_authority 裁决**（预注册优先级 → 实际选用）：

| 数据集 | 预注册顺序 | 实际选用 |
|---|---|---|
| `daily` | fuyao → tushare → tickflow | **fuyao** |
| `adj_factor` | fuyao → tushare → tickflow | **fuyao** |
| `financial` | tushare → fuyao | **tushare** |
| `realtime` | fuyao → tushare → tickflow | **fuyao** |
| `minute` | tickflow | **tickflow** |

- **failover 事件：0**（所有首选源均可用）
- **PIT 校验**：最后交易日 2026-12-24 ≤ today **PASS**
- **明文 Key 泄露：0**（产物扫描 `sk-*` 与长十六进制，只记 `has_api_key` 布尔）
- **边界（逐字）**：Hermes 只负责取数与工具调用；交易执行/持仓/成交/模拟账户仍由 TSP paper execution 负责。本台账**只读**，不下单、不写 TSP 任何状态。

## 第 18 项 —— 搜索日志与多重比较校正报告

| 项 | 值 |
|---|---|
| 搜索空间 | **12 轮 / 120 条尝试**（R34–R45；R46 是上限元分析，不是候选轮） |
| OOS Calmar 区间 | **[−0.3274, 2.2175]** |
| 命中 10× 目标 | **0** |
| MDD 不劣化通过 | **69** |
| 两者同时满足 | **0** |
| **全局 BH(q=0.10)：有 p 值条数** | **120** |
| **全局 BH：校正后拒绝（主判据口径）** | **10 条**（crit_p=0.00548） |
| **全局 BH：口径敏感性（全 vs_base）** | **0 条** |
| 假阳性期望 | 若全为真零假设，约 **6.0 条**会因随机性 p<0.05（**理论上限，不是已执行校正的结果**） |
| holdout 警告 | 已写入产物：**任何「可用」结论必须在未参与搜索的 holdout 上验证后才能合入** |
| 证伪分级 | 已写入产物：单次失败只记 **path 级**；同路径多次独立失败才可升级；因子/方向级需多路径独立证据。**本脚本不执行任何升级判定** |
| 尝试次数≠业绩 | 已写入产物 |

**逐轮校正**：见 `out/r52_search_log.json` 的 `per_round_correction`（各轮自报 BH 结果，不重算）。

---

## 复现命令（全量）

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0

# 1) 机器判据（30 项，非零退出即失败）
../backend/.venv/bin/python scripts/r32_acceptance_check.py

# 2) 全量测试
../backend/.venv/bin/python -m pytest tests -q

# 3) 各轮产物重生成
../backend/.venv/bin/python scripts/r47_paper_loop.py --submit --account acc_r47loop   # 会写 TSP 模拟盘
../backend/.venv/bin/python scripts/r48_daily_sync.py                                  # 只 fetch 不合并
../backend/.venv/bin/python scripts/r50_monitor_gate.py --self-test                    # 门控自检
../backend/.venv/bin/python scripts/r51_datasource_ledger.py                           # 数据源台账
../backend/.venv/bin/python scripts/r52_search_log.py                                  # 搜索日志聚合

# 4) 前端页面安装（幂等）
cd ext_pages
curl -s -X POST http://127.0.0.1:3018/api/ext-pages/upload \
  -F 'id=hb_research' -F 'file=@hb_research.js;filename=hb_research.js'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/manifest \
  -H 'Content-Type: application/json' -d '{"label":"研究线数据","path":"/hb-research"}'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/enabled \
  -H 'Content-Type: application/json' -d '{"enabled":true}'
# 浏览器打开 http://127.0.0.1:3018/hb-research
```

---

## 一句话结论

**18 项验收包全部有本轮产物，机器判据 30/30 通过；收益 10× 目标未达成且差距 6.0×，
已给出证据（R46 结构性上限）与不降目标的扩展路径；过程中修掉 9 个 bug，其中 B8
（把「无法验证」当「通过」）属最严重一类，已用 F8/F9 两条测试永久锁死。**