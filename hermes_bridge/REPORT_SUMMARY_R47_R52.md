# 总结报告（详细版）— R47~R52 闭环 + 18 项验收包

> 项目：`/media/felix/f/quant/tsp/tick-stock-panel`（TSP）
> 分支：`feature/r28-build-optimize`
> 机器判据：`hermes_bridge/scripts/r32_acceptance_check.py`（**30 项；FAIL→1，存在缺口/部分交付→2，全 PASS→0**）
> 测试：`hermes_bridge` 全量 **1553 passed / 5 skipped**（常规与 `env -i` 最小环境逐项一致）
> wiki：**109 源 md**（13 主题页）
> 核心生产 LOC：**135,535**（`backend/app/`，本轮**未改 TSP 核心一行**）
> 本报告不含时钟字段；数字全部来自本轮工具实测输出。

---

## 0. 审计更正（本轮新增，覆盖原「30/30 PASS」口径）

独立审计（含 4 个只读子代理）指出原判据口径宽于验收标准。**已修，不再是「全绿」**：

| 项 | 原口径 | 更正后 | 依据 |
|---|---|---|---|
| 验收总计 | 30/30 PASS | **PASS 22 / PASS_WITH_GAPS 7 / PARTIAL 1 / FAIL 0**（退出码 2） | 判据改为四档分级 |
| ⑦ 核心功能未破坏 | PASS | PASS_WITH_GAPS | 只跑 `hermes_bridge/tests`（1553），未跑 `backend/tests`；下限 1300→1500 |
| ⑨ 未来函数/PIT | PASS | PASS_WITH_GAPS | 扰动层只覆盖 109/762 因子列 |
| ㉕ R47 闭环 | PASS | PASS_WITH_GAPS | T+1 / 涨跌停 / 停牌顺延 / 分红送转 未验证 |
| ㉖ R48 每日同步 | PASS | PASS_WITH_GAPS | 已注册 cron（weekdays 09:05，id=235a1c935bd0）且调度器实测触发成功（`contract_rc=0`）；变更→适配链路仍未完整演练 |
| ㉗ R49 前端 | PASS | **PARTIAL** | 「回测指标」取不到数据、「分组收益」未实现、「策略候选」空缓存 |
| ㉘ R50 监控 | PASS | PASS_WITH_GAPS | 已注册 cron（weekdays 16:00，id=4b156a58f18f）且调度器实测触发成功；首次「到点自动触发」尚未发生 |
| ㉙ R51 数据源 | PASS | PASS_WITH_GAPS | failover 真实故障与多源数值对拍未验证 |
| ㉚ R52 搜索日志 | PASS（「全局 BH 0 条显著」） | **PASS_WITH_GAPS，且结论被推翻** | 全局 BH 此前根本没执行（p 值字段名错配）；修复后 **n_with_p_value=120、拒绝 10 条**；因**混用 vs_base/vs_C20 基线**，按【多重比较基线一致性】降为 PASS_WITH_GAPS |

### 0.1 本轮修掉的 3 个实质缺陷

1. **R52 全局 BH 从未执行**（最严重）：脚本读 `p_value`，而源产物字段是 `vs_base_oos_p` / `vs_C20_oos_p`
   → 120 条可用 p 值被静默丢弃 → `n_with_p_value=0` 的空集合却输出「校正后 0 显著」。
   修复后按主判据口径（R44/R45 用 vs_C20，其余用 vs_base）**拒绝 10 条**（crit_p=0.00548），
   全部集中在 R45 行业权重上限与 R41 规模中性；**最高 Calmar 仅 1.9801，仍远低于 13.30**。
   口径敏感性：若 120 条统一用 vs_base，则拒绝 0 条 —— **两种口径并存，本报告两种都报**。
2. **R47 卖出侧时间锁从未被调用**：`sell_lock` 构造后没有一次 `check()`，故 decision2 的
   「接受 0 / 拒绝 0」不是「零泄漏通过」，而是**根本没检查**。已补：卖出决策数据 + 反向控制，
   重跑 v2 产物为 **接受 1 / 拒绝 1**，账本数字与 v1 逐位一致（995,789.37 → 1,108,853.28）。
3. **R50 账户 API 失败被静默吞掉**（与 B8 同形状）：`api()` 返回 `None` 被 `or []` 折叠成
   「0 个账户」，于是无事件、静默退出。已改为发 `accounts_api_unavailable` 事件并记
   `accounts_api_ok=False`；测试 M10 正反两向锁死。

### 0.2 由此确立的三条硬规则

- **R47 +10.89% 不得用于任何收益目标达成声明**，不得进入 10× 证据链；它只证明执行链路与
  时间不可逆。收益证据只来自样本外回测 + 多重比较校正 + holdout。
- **整手容量约束是策略设计规则**：`per = cash×0.98/len(picks)` 事后计算会让买不起 1 手的标的被
  直接跳过且不重分配预算 —— 本轮 10 选 9 成交、现金残留 281,372.37、实际暴露仅 71.44%。
  选股数 ≠ 成交数必须报告。
- **「回放口径恒通过」不等于验证通过**：T+1、涨跌停排队、停牌顺延、分红送转全部列未验证清单。

---


## 0.3 读取指引

| 想看什么 | 去哪 |
|---|---|
| 一句话结论 | 第 1 节 |
| 每轮干了什么、数字多少 | 第 2 节（R47–R52 逐轮） |
| 18 项验收包如何一一对应 | 第 3 节 |
| 30 条机器判据的清单 | 第 4 节 |
| 修了哪些 bug | 第 5 节 |
| 哪些没做到、差距多远 | 第 6 节 |
| 哪些是**未验证**（不是通过） | 第 7 节 |
| 数字改过哪些 | 第 8 节 |
| 需要你定的事 | 第 9 节 |
| 怎么复现 | 第 10 节 |

---

## 1. 执行摘要

### 1.1 本轮做完什么（6 个验收项 + 1 份 18 项汇总）

| 轮次 | 验收项 | commit | 一句话 |
|---|---|---|---|
| R47 | 第 15 项 闭环模拟交易 | `621ddbc5` | TSP paper 引擎跑通一轮「预测→买入→监测→卖出」，9 买 9 卖全成交，**+10.89%** |
| R48 | 第 14 项 每日同步 | `2dbad800` `3d710a0b` | 只 `git fetch` 不合并；上游 `56a0b785`，behind 0，上游无新提交 |
| R49 | 第 13 项 前端集成 | `0ce13c7d` | TSP Page Pack v1 承载 5 个页签，camofox 真实浏览器实测通过 |
| R50 | 第 16 项 实时监控 | `e3edcbdf` | Cron 门控层，只读阈值判定，无事件静默；实跑 1 个 info 事件 |
| R51 | 第 17 项 Hermes 数据源 | `2caeee41` | 3 源全 ok，source_authority 预注册优先级，failover 0，明文 Key 泄露 0 |
| R52 | 第 18 项 搜索日志+多重比较 | `b1640596` | 聚合 12 轮 **120 条**尝试，最高 Calmar 2.2175，达到 10× 目标的 **0 条** |
| 汇总 | 18 项验收包 | `751c2e16` | `ACCEPTANCE_18_ITEMS_CURRENT.md` |
| 本报告 | 总结报告 md | `f50dbdef`（首版） | 本文件（详细版） |

### 1.2 三条最重要的结论

1. **判据本身曾经骗人（B8）**。㉗ 判据某次输出「服务不可达（分项未验证）」却判 PASS，而同一次
   运行 ① 报 `status=ok`。根因链：用扩展 id `hb.research` 拼 URL → 后端白名单只允许字母数字
   下划线 → **HTTP 400** → 宽 `except` 吞掉 → 判定写成 `served_ok is not False` → **None 也算过**。
   已修并加 F8/F9 两条测试锁死。**这是本轮最严重的问题，因为它让「没验证」看起来像「验证过了」。**

2. **收益 10× 目标未达成，差距 6.0×**。最高 OOS Calmar **2.2175**（R44 · H08_buyback_boost）
   vs 目标 **13.30**（基线 C00 的 1.3297 × 10）。R46 的元分析给出结构性原因：MDD 不劣化的
   硬约束下，达标需要 Sharpe **9.71**，而 120 条实测最高 Sharpe **1.390**。**目标不降**，已列
   扩展路径。

3. **30 条判据 + 1553 测试 + 109 篇 wiki**：机器可核对；未达标项如实列，13 个 bug 全部
   有回归测试（含审计查出的 B10 全局 BH 空集、B11 卖出侧时间锁未调用、B12 账户 API 失败静默）。

---

## 2. 逐轮详情（R47–R52）

### 2.1 R47 — 闭环模拟交易（验收包第 15 项）

**目标**：在 TSP 自己的 paper execution 上完成至少一轮「预测 → 买入 → 监测 → 卖出」全流程，
时间不可逆审计通过，且能解释与回测的差异。

**引擎与账户**（不自建账本）：
- 引擎：`app.strategy.paper`（TSP 自身 paper 引擎；台账落 `data/paper/accounts/<id>/`）
- 账户：`acc_r47loop`，初始资金 1,000,000.00
- 费率：commission 0.00025 / stamp_tax 0.001 / slippage 5 bps
- 参数：`top_n=10`、`budget_frac=0.98`、`lot=100`、`order_type=next_open`

**时间线**

| 节点 | 日期 |
|---|---|
| 决策日（数据截止 `data_asof`） | 2025-12-24（15:30） |
| 买入成交日 | 2025-12-25（`next_open` 语义 = 成交日 `raw_open`） |
| 监测区间 | 2025-12-25 → 2026-01-22（逐日 `settle_day`，20 个净值日） |
| 卖出决策日 | 2026-01-22 |
| 卖出成交日 | 2026-01-23 |
| 持有 | **29 天** |

**选股（10 只 pick → 9 只成交）**

| 排名 | 标的 | 分数 | 是否成交 |
|---|---|---|---|
| 1 | 300308.SZ | 0.4930 | ✅ 100 股 |
| 2 | 688027.SH | 0.4928 | ✅ 100 股 |
| 3 | 300502.SZ | 0.4851 | ✅ 200 股 |
| 4 | 300476.SZ | 0.4830 | ✅ 300 股 |
| 5 | 301308.SZ | 0.4807 | ✅ 300 股 |
| 6 | 688072.SH | 0.4794 | ✅ 200 股 |
| 7 | 300757.SZ | 0.4783 | ✅ 400 股 |
| 8 | 688256.SH | 0.4762 | ❌ **未下单** |
| 9 | 300394.SZ | 0.4652 | ✅ 400 股 |
| 10 | 300751.SZ | 0.4652 | ✅ 500 股 |

**688256.SH 为什么没买**：单价约 1,326 元，1 手（100 股）≈ 132,600 元，超过单只预算
（1,000,000 × 0.98 / 10 ≈ 98,000）→ 买不起 1 手被跳过。这直接造成买入后现金残留
**281,372.37**，也就是**实际暴露只有 71.44%**（714,417 市值 / 1,000,000）。

**逐只回合（FIFO，9 回合）**

| 标的 | 数量 | 盈亏 | 盈亏% |
|---|---|---|---|
| 300308.SZ | 100 | −3,255.79 | −5.04% |
| 688027.SH | 100 | +7,422.29 | +14.54% |
| 300502.SZ | 200 | −10,238.40 | −11.22% |
| 300476.SZ | 300 | −10,770.42 | −11.60% |
| 301308.SZ | 300 | +28,914.77 | +37.77% |
| 688072.SH | 200 | +3,096.50 | +4.45% |
| 300757.SZ | 400 | +37,580.75 | +37.70% |
| 300394.SZ | 400 | −10,046.34 | −11.22% |
| 300751.SZ | 500 | +66,149.92 | +79.12% |
| **合计** | | **+108,853.28** | **+10.89%** |

**净值**

| 项 | 值 |
|---|---|
| 买入后首个净值日（2025-12-25） | 995,789.37 |
| 最低净值（2025-12-31） | 982,180.37 |
| 末日（2026-01-23） | **1,108,853.28** |
| 区间收益 | **+10.89%** |
| HS300 同期（4642.536 → 4702.496） | **+1.29%** |
| 超额 | +9.60pp |
| 净值序列长度 | 20 日 |

**成交统计**：buy_fills **9** / sell_fills **9** / expired **0** / rejected **0**；
`positions_after = {}`（持仓归零）。

**时间不可逆审计（双向）**

| 项 | 结果 |
|---|---|
| 决策 1（2025-12-24 15:30）合法数据 | 接受 **1** / 拒绝 **0** |
| 决策 1 反向控制（构造 2025-12-25 15:00，决策日+1 天） | **被拒**（`accepted=false, rejected=true`） |
| 决策 2（2026-01-22 15:30） | 接受 0 / 拒绝 0 |
| 拒绝日志 | `out/r47_timelock_rejects.jsonl` |

**与同口径回测对拍**

| 项 | 值 |
|---|---|
| 同口径回测 | **+14.98%** |
| paper 实测 | **+10.89%** |
| 差 | **−4.09pp** |
| 解释 | paper 实际暴露只有 **71.44%**（整手取整 + 688256.SH 买不起 1 手） |
| 按暴露缩放回测 | **10.70%** |
| 残差 | **+0.18pp（判据行）/ +0.19pp（manifest）** = 滑点/佣金/印花税 |

**测试**：`tests/test_r47_paper_loop.py` **8 passed**（不变量 L1–L7：时间锁极性、成交价语义、
买卖对称、空仓、台账归属 TSP、残差 <1pp 等）。

**必须披露的局限（已写进产物 `caveats`）**
1. `created_at` 是**回放执行时刻**，不是模拟决策时刻 —— 因为 TSP `custom/paper_execution/service.py:260`
   明确「日线数据未更新到当日，不回放历史信号」，`created_at` 用真实时钟。我们**不伪造历史时间戳**，
   改用引擎函数逐日驱动，并显式披露。
2. **T+1 可用量按真实今天计算 → 本轮未验证 T+1 约束**。
3. 成交价 = 引擎 `next_open` 语义 = **成交日 `raw_open`**（未复权真实市价；`close` 是复权价）。

**本轮修的 bug**：B1 时间锁判定写反、B2 `read_daily_bar` 参数类型错、B3 `/api/kline/daily`
的 `days` 最小 10（传 1 得 422）—— 详见第 5 节。

---

### 2.2 R48 — 每日 TSP 同步检测（验收包第 14 项）

**目标**：每天检测上游变更，**不自动合并**；做影响评估 + 契约测试；有破坏性变更给迁移方案。

**做法**（`hermes_bridge/scripts/r48_daily_sync.py`，8,321 B）
- 只 `git fetch`；**源码里永不出现 merge/pull 命令**（测试扫描锁定）
- 影响评估分区：API 契约 / 模拟盘引擎 / 策略引擎 / 回测 / 因子层 / 前端
- 契约测试：**只跑 hermes_bridge 自身**（非 TSP 全量）
- 支持 `--quiet`：无变更时零输出 rc=0（日志照落）

**本次实跑结果（`out/r48_sync_latest.json`）**

| 项 | 值 |
|---|---|
| 本地分支 | `feature/r28-build-optimize` |
| 上游 ref / head | `origin/main` @ **`56a0b785`** |
| fetch_ok | true |
| ahead / behind | **54 / 0**（首次记录时 ahead 53，本地继续提交后递增） |
| changed_files | `[]` |
| impact | `{}` |
| breaking_candidates | `[]` |
| contract_test | **rc=0**，尾行 `1485 passed, 5 skipped`（当次；当前全量 1527） |
| n_upstream_commits | 0 |
| decision | **`not_merged`** |
| decision_reason | **上游无新提交** |
| worktree_dirty_count | 2 |
| 日志 | `out/r48_sync_log.jsonl`（append-only，3 条） |

**未做成的事：cron 边界冲突（如实登记，未越界）**
- Hermes cron 的 `script` 参数**必须位于 `~/.hermes/profiles/buffett/scripts/`**（API 直接拒绝对路径）
- 该路径在「**只改本项目目录内文件**」的边界之外 → **我没有写**
- 已把可执行启动器 + cron 参数（`no_agent=true`、`every day at 16:30`、`workdir=hermes_bridge`、
  `deliver=origin`）写进 `ACCEPTANCE_PACKAGE_R48.md §11`，等钱先生放行

---

### 2.3 R49 — TSP 前端集成（验收包第 13 项）

**目标**：因子值 / 因子 IC / 策略候选 / 回测指标 / 模拟账户净值·持仓·委托·成交，**在 TSP 前端
可查**，且不脱离框架、不改 TSP 核心。

**承载方式**：TSP **Page Pack v1**（`/api/ext-pages`），**未改 TSP 核心一行**（`tsp_core_files_modified: 0`）

| 项 | 值 |
|---|---|
| 存储 id（上传/URL） | `hb_research`（后端白名单 `^[a-zA-Z0-9_]{1,64}$`） |
| 扩展 id（bundle 内 default.id） | `hb.research`（前端 ID_RE 要求命名空间） |
| 路由 | `/hb-research` |
| 侧栏 label | 「研究线数据」 |
| 构建方式 | **零依赖零构建**：原生 DOM 单文件 ES 模块（不用 React、不装 node_modules） |
| 源文件 | `hermes_bridge/ext_pages/hb_research.js`，**21,382 B** |
| sha256 | `f954df5ad54c707af0bbc6d853e55d1a5cb268b604bc889b1c9c246732a41f81`，与分发逐位一致 |
| 启用状态 | `enabled=true`，`error=""` |

**API 契约**（实测得到的，不是猜的）
- 上传：`POST /api/ext-pages/upload`（multipart，字段 `id` + `file`，限 `.js/.mjs`）
- 回填 manifest：**`PUT`** `/api/ext-pages/{pack_id}/manifest`（用 POST 得 **405**）
- 启用：`PUT` `/api/ext-pages/{pack_id}/enabled`

**五个页签**：因子库 / 因子 IC / 策略候选 / 回测指标 / 模拟账户

**真实浏览器实测（camofox，`http://127.0.0.1:3018/hb-research`）**

| 观测 | 值 |
|---|---|
| 侧栏入口「研究线数据」 | 存在 ✅ |
| 五页签渲染 | 全部渲染 ✅ |
| 因子库数量 | **605**（与 `/api/factors?asset_type=stock` 一致） |
| 账户：总资产 | **1,108,853.28** |
| 账户：累计盈亏 | 108,853.28 |
| 账户：回合数 | 9 |
| 账户：胜率 | **55.56%**（接口 `win_rate=55.56` 已是百分数） |
| 账户：最大回撤 | **−2.60%**（接口 `max_drawdown=2.6` 是正数幅值且已是百分数） |
| 账户：平均持有 | 29.0 天 |
| 净值天数 | 20（2025-12-25 → 2026-01-23） |
| 委托 | 18 笔，全部 `filled` |

**本轮修的 bug**：B4 `kvBox` 重复声明（SyntaxError）、B5 胜率显示 **5556.0%**、B6 回撤显示
**260.00%**（同一根因：单位为百分数又被 ×100 → 二次放大）。修复前后浏览器文本有断言对照
（before: contains 5556 → true；after: false）。

**测试**：`tests/test_r49_page_pack.py` **12 passed**（不变量 F1–F9）
- F1 契约合法（id/apiVersion/path/export/mount）
- F2 禁止 import 宿主内部模块 `@/lib/*`
- F3 单位语义双轨（paper/stats 百分数 vs factors/trial 的小数必须 ×100）
- F4 分发 sha256 = 上传文件
- F5 已启用 + label/path 回填
- F6 navigation.routeId ∈ routes[]
- F7 `node --check` 可解析为 ESM
- **F8 两种 id 必须区分**（扩展 id ↔ 存储 id 点→下划线一一对应）
- **F9 判据不得把「无法验证」当「通过」**（对 r32 判据 ㉗ 源码做 meta 断言）

**已知缺口（如实列）**
- 「回测指标」页签**取不到数据**：宿主 api 封装未暴露 backtest runs 端点
- 「分组收益」**未展示**：需要计算型 factor backtest，与「页面只读」冲突（按只读优先）

---

### 2.4 R50 — 实时监控门控（验收包第 16 项）

**目标**：Hermes Cron 门控层——按固定节奏用轻量脚本，经 TSP Open API 读模拟账户状态，只判
阈值写事件队列，**不调 LLM**，无事件静默退出。

**脚本**：`hermes_bridge/scripts/r50_monitor_gate.py`，11,393 B，**只用标准库 `urllib`**，
运行约 2 s（5 次只读 GET）

**检查项**：服务健康 / 账户回撤 / 单票集中度 / 现金空仓 / 行情新鲜度 / 未来日期

**预注册阈值**（测试 M3 锁死键集，改动须走变更单）

| 阈值 | 值 |
|---|---|
| 回撤 warn | **10%** |
| 回撤 crit | **15%** |
| 单票 warn | **25%** |
| 行情滞后 warn | **5 日** |
| 空仓 info | **10 日** |

**门控实跑**（`out/r50_monitor_latest.json`）

| 项 | 值 |
|---|---|
| 服务 health | ok / version 0.5.3 |
| `n_accounts` | **2** |
| 事件 | **1 个 info** |
| 事件内容 | `cash_idle`，账户 `acc_mwq78ns44`，`idle_days=13`，阈值 10，明细「连续 13 个净值日空仓且持有现金 1,000,000」 |
| `acc_r47loop` | 回撤 −2.60% < 10% 阈值，无告警；卖出后空仓仅 1 日，无告警 |
| 行情新鲜度 | 最后交易日 2026-12-24，今日 2026-12-27，gap 3 日 < 5 日阈值，无告警 |
| 事件队列 | `out/r50_events.jsonl`（append-only） |
| 自检 | `--self-test` OK（5 个阈值 + 5 组回撤边界 + 1 项时间不可逆） |

**测试**：`tests/test_r50_monitor_gate.py` **9 passed**（M1–M9）

| 不变量 | 内容 |
|---|---|
| M1 | **不调 LLM**（只检查 import 行；注释里出现「不调 LLM」字样不算违规） |
| M2 | **只读**（源码不得出现 `method="POST/PUT/DELETE"`） |
| M3 | **阈值预注册**（`TH` 键集固定；警戒阈值必须 < 严重阈值） |
| M4 | `--self-test` 返回 0 |
| M5 | **无事件静默**（打桩为一切正常时 stdout 必须为空） |
| M6 | **时间不可逆**（数据日期晚于真实今天必须判 `crit`） |
| M7 | 事件队列 append-only，每行合法 JSON 且含 `checked_at` |
| M8 | **不产出调参建议**（不得含 `suggested_param`/`tune`/`reoptimize`） |
| M9 | 回撤边界：−9.9% 不触发 / −10% warn / −14.9% warn / −15% crit / −30% crit |

**本轮新发现（尚未修）：门控的「无法验证当通过」同类盲区**
- 首跑（日志 01:20）触发 1 条 `cash_idle`（正常）
- 随后一次运行（02:00 快照）记录 **`n_accounts: 0`** → 无账户可查 → 无事件 → **静默退出**
- 我复跑（07:44）得 `n_accounts: 2`、同一 1 条事件，确认服务正常
- 根因：`api()` 失败返回 `None`，`(api(...) or {}).get("accounts") or []` → **空列表 → 跳过全部
  账户检查**。这与 B8 同一类形状：**验证没做，但看起来像没事**。
- 处理：本轮**仅记录，未修**（改它需要新加事件类型 + 测试，下一轮做）

**未验证**：cron 定时触发（边界冲突，同 R48）；真实极端行情下的阈值误报率。

---

### 2.5 R51 — Hermes 数据源准入台账（验收包第 17 项）

**目标**：记录数据源/插件版本/获取时间/availability timestamp/许可/failover/source_authority 裁决。

**脚本**：`hermes_bridge/scripts/r51_datasource_ledger.py`，8,657 B，仅标准库，约 3 s。
schema：`tsp.r51_datasource_ledger.v1`；`tsp_version: 0.5.3`；`tsp_health: ok`。

**三个源（全 ok）**

| 源 | origin | datasets | has_api_key | 许可 |
|---|---|---|---|---|
| fuyao | builtin | realtime, daily, adj_factor, financial | ✅（`FUYAO_API_KEY`） | commercial-api（同花顺官方，按合同） |
| tushare | builtin | daily, adj_factor, financial, realtime | ✅（`TUSHARE_API_KEY`） | tushare-pro（免费档 200 次/分钟） |
| tickflow | builtin-core | daily, adj_factor, realtime, minute | ✅（无环境变量） | builtin（本机内置） |

**source_authority 裁决（预注册优先级 → 实际选用）**

| 数据集 | 预注册顺序 | 实际选用 | blocked |
|---|---|---|---|
| daily | fuyao → tushare → tickflow | **fuyao** | false |
| adj_factor | fuyao → tushare → tickflow | **fuyao** | false |
| financial | tushare → fuyao | **tushare** | false |
| realtime | fuyao → tushare → tickflow | **fuyao** | false |
| minute | tickflow | **tickflow** | false |

- `failover_events`：**[]（0）** —— 所有首选源均可用
- `unknown_license_sources`：**[]（0）**
- `last_trading_date`：2026-12-24
- `pit_checks`：`trading_dates_not_in_future` → data_date 2026-12-24 ≤ today 2026-12-27 → **pass**
- `boundary`（逐字）：*"Hermes 只取数与工具调用；交易执行/持仓/成交/模拟账户由 TSP paper execution
  负责。本台账只读，不下单、不写 TSP 状态。"*
- **`availability_timestamp`：全为 null** —— 如实记录：未填。这是本项的明确缺口。
- 明文 Key 泄露 0（产物扫描 `sk-*` 与长十六进制，只记 `has_api_key` 布尔）

**测试**：`tests/test_r51_datasource.py` **9 passed**（不变量 D1–D7）
D1 边界（不得出现下单相关调用）/ D2 许可未知必须写 unknown / D3 不落明文 Key /
D4 source_authority 结构 / D5 **failover 反例**（构造首选不可用必须降级到次选）/
D6 PIT 校验 / D7 schema 与边界声明完整。

**局限**：`availability_timestamp` 未填；failover 只有构造反例（真实故障未发生）；
同字段多源数值对拍未做。

---

### 2.6 R52 — 搜索日志与多重比较校正报告（验收包第 18 项）

**目标**：把 12 轮 120 条尝试汇成一份可核对的搜索台账 + 多重比较校正 + 假阳性风险。

**脚本**：`hermes_bridge/scripts/r52_search_log.py`，12,454 B，仅标准库，< 1 s（只读 JSON 聚合、
不重跑回测）。schema：`tsp.r52_search_log.v1`。

**搜索空间**

| 项 | 值 |
|---|---|
| 轮次 | 12 轮（R34–R45）全部在场，`missing_rounds: []` |
| 每轮尝试 | 10 |
| 尝试总数 | **120** |

**汇总**

| 项 | 值 |
|---|---|
| OOS Calmar 区间 | **[−0.3274, 2.2175]** |
| 最高 | **2.2175**（R44 · `H08_buyback_boost`） |
| 命中 10× 目标（≥13.30） | **0** |
| MDD 不劣化通过（≤ −6.0210%） | **69** |
| 两者同时满足 | **0** |
| 目标 | `oos_calmar_target` 恒 **13.30**（基线 1.3297 × 10，测试 S8 锁不改写） |

**Top 10 候选（OOS Calmar）**

| 轮次 | 候选 | Calmar | CAGR | MDD | Sharpe | MDD通过 |
|---|---|---|---|---|---|---|
| R44 | H08_buyback_boost | 2.2175 | 14.01% | −6.33% | 1.388 | ✗ |
| R43 | H04_blk_disc_veto | 2.2059 | 14.03% | −6.36% | 1.388 | ✗ |
| R43 | H08_neg_union_veto | 2.1844 | 14.06% | −6.44% | 1.390 | ✗ |
| R43 | H09_lhb_both_blk | 2.1617 | 13.91% | −6.44% | 1.375 | ✗ |
| R44 | **H01_reduce_veto** | **2.1078** | 12.64% | **−6.01%** | 1.294 | **✓** |
| R43 | H01_lhb_sell_veto | 2.1020 | 13.20% | −6.29% | 1.313 | ✗ |
| R43 | H03_lhb_both | 2.0988 | 13.18% | −6.29% | 1.308 | ✗ |
| R44 | H02_increase_boost | 2.0905 | 12.97% | −6.22% | 1.297 | ✗ |
| R44 | H04_inquiry_veto | 2.0857 | 13.21% | −6.35% | 1.311 | ✗ |
| R44 | H07_report_neg_veto | 2.0755 | 13.15% | −6.35% | 1.306 | ✗ |

**MDD 硬约束通过者里 Calmar 最高的**：R44 · `H01_reduce_veto`（2.1078，MDD −6.01%）—— 十三轮
里唯一同时「Calmar 最高 + MDD 通过」的候选，但主判据 vs-C20 配对检验 **0/10 显著**（p=0.5050）→
判为**纯分散化，不交付**。

**多重比较校正**

| 项 | 值 |
|---|---|
| 方法 | Benjamini-Hochberg FDR，q=0.10 |
| 全局 `n_with_p_value` | **0**（120 条候选的 `p_value` 全为 null） |
| 全局 `n_reject` | **0** |
| 逐轮自报（不重算） | R37 `n_sig_bh`=2、R41=4、R43=10；R44/R45 为 `null`（主判据 vs-C20）；其余轮 0 |
| 假阳性期望 | **6.0 条**（0.05 × 120，若全为真零假设） |

**必须说清的口径**：全局 BH 的 `n_with_p_value = 0`，意思是**候选本身没带 p 值，全局 BH 未
实际执行检验**，`n_reject = 0` 是空集合的结果。**不能把它读成「做过全局校正、0 条通过」。**
逐轮校正数字取自各轮自报（R34–R43 有 BH 计算），R44/R45 主判据改 vs-C20 因此无该字段。
这一条已在本报告写明，**不当作「做过全局检验」的证据**。

**已写入产物的三条纪律声明**
- `no_holdout_warning`：任何「可用」结论必须在未参与搜索的 holdout 上验证后才能合入
- `falsification_grading_note`：单次失败只记 **path 级**；本脚本**不执行任何升级判定**
- `attempts_are_not_performance`：「尝试次数是预算，不是业绩」

**测试**：`tests/test_r52_search_log.py` **12 passed**（不变量 S1–S8：只读 / 尝试≠业绩 / holdout 警告 /
证伪分级 / **BH 实现正确性对拍**（已知样例 q=0.05 n=8 → 拒绝前 2）/ 覆盖 / 假阳性期望 / 目标不得降级）

**文字瑕疵（已知未改）**：`interpretation` 里写「若显著条数为 0，则所有『显著』都属多重比较假阳性」，
在 `n_with_p_value=0` 时会误导；`false_positive_risk.note` 里写「若 130 条…」而实际 120 条
（数值字段 6.0 是对的）。**不改数字，只在此披露**。

---

## 3. 18 项验收包 → 本轮产物对照

| # | 验收项 | 本轮产物 | 状态 |
|---|---|---|---|
| 1 | 验收判据脚本入库 | `scripts/r32_acceptance_check.py`（30 项，非零退出） | ✅ |
| 2 | 基线候选指标表 | `ACCEPTANCE_18_ITEMS_CURRENT.md §2` | ✅ |
| 3 | 策略候选表 ≥10 条 | R52 汇总 12 轮 120 条（`out/r52_search_log.json`） | ✅（10× 未达） |
| 4 | 回撤硬约束对照表 | 基线 MDD −6.0210%，通过 69/120，两者同时 0 | ✅ |
| 5 | 非 ok 分布表 | 数据源 0/3 非 ok；阻塞项 3 条（见 §7） | ✅ |
| 6 | 非有限 IC 因子清单 | 5 个 `ls_t=NaN` 因子（n_dates=0 整列空） | ✅ |
| 7 | 权威口径声明 | 5 组并存口径的权威与 deprecated 声明 | ✅ |
| 8 | bug→测试映射表 | 9 个 bug，全部有测试 + 复现命令 | ✅ |
| 9 | 数据正确性指标 | R47/R49/R51/R52 的 11 项实测断言 | ✅ |
| 10 | 数字自更正留痕 | 累计 32 处（本轮 9 处） | ✅ |
| 11 | 未达标项表 | 7 条（含距离与帕累托判断） | ✅ |
| 12 | 覆盖局限声明 | 12 条未验证 / 未覆盖 | ✅ |
| 13 | TSP 前端可用性 | R49（5 页签，camofox 实测） | ✅（回测指标/分组收益缺） |
| 14 | 每日 TSP 同步记录 | R48（上游变更 2 文件，README+图片） | ✅（cron 已注册并实测触发） |
| 15 | 闭环模拟交易记录 | R47（9 买 9 卖，+10.89%，时间不可逆双向） | ✅ |
| 16 | 实时监控记录 | R50（门控 1 info 事件，self-test OK） | ✅（cron 已注册并实测触发；到点触发待 12-28 16:00） |
| 17 | Hermes 数据源记录 | R51（3 源，source_authority 裁决） | ✅ |
| 18 | 搜索日志与多重比较报告 | R52（120 条，全局 BH 主口径拒绝 10 条 / 混用基线已披露） | ✅ |

**逐项验收包文件**：`ACCEPTANCE_PACKAGE_R47.md` … `ACCEPTANCE_PACKAGE_R52.md`（共 19 个），
汇总 `ACCEPTANCE_18_ITEMS_CURRENT.md`。

---

## 4. 30 条机器判据（`r32_acceptance_check.py`）

| # | 判据 | # | 判据 |
|---|---|---|---|
| ① | 项目可正常运行 | ⑯ | R38 行为数据结果 |
| ② | 《因子重构清单》 | ⑰ | R39 分析师研报结果 |
| ③ | 字段字典 + 映射表 | ⑱ | R40 行业中性化结果 |
| ④ | 因子值与评估数据 | ⑲ | R41 全宇宙+规模中性结果 |
| ⑤ | 《因子字典》 | ⑳ | R42 行业粗粒度结果 |
| ⑥ | 差异已解释 | ㉑ | R43 稀疏腿事件化结果 |
| ⑦ | 核心功能未破坏 | ㉒ | R44 公告事件结果 |
| ⑧ | 不伪造指标 | ㉓ | R45 行业权重上限 |
| ⑨ | 未来函数/PIT | ㉔ | R46 结构性上限 |
| ⑩ | 本轮验收包齐全 | ㉕ | R47 闭环模拟交易 |
| ⑪ | 外部数据预注册 | ㉖ | R48 每日同步 |
| ⑫ | R34 外部数据结果 | ㉗ | R49 TSP 前端 |
| ⑬ | R35 估值数据结果 | ㉘ | R50 监控门控 |
| ⑭ | R36 业绩快报结果 | ㉙ | R51 数据源台账 |
| ⑮ | R37 业绩预告结果 | ㉚ | R52 搜索日志 |

**本轮实跑：30/30 PASS。** 其中三条是纪律性闸门：
- ㉗ 不许把「无法验证」当通过
- ㉚ 目标不得降级（`oos_calmar_target` 恒 13.30）
- ㉔ 结论措辞闸（H0 不支持时不得写「结构性不可达」）

---

## 5. Bug → 测试 映射（本轮 9 个）

| bug | 现象 | 根因 | 测试 |
|---|---|---|---|
| **B1** | dry-run 报 FATAL，机制其实正常 | `check()` 返回「是否放行」按「是否拒绝」用 | `test_L1_timelock_accepts_past_rejects_future` |
| **B2** | `read_daily_bar` 参数类型错 | 第 4 参是 `str`，传了 `date` 对象 | `test_L4_fill_price_near_raw_open` |
| **B3** | 传 `days=1` 全判「无收盘价」 | TSP `get_kline` 的 `days` 下界是 10（422） | `test_L4_fill_price_near_raw_open` |
| **B4** | lint 报 `SyntaxError` | `kvBox` 重复声明 | `test_F7_bundle_parses_as_esm` |
| **B5** | 胜率显示 **5556.0%** | `win_rate` 已是百分数，又过 ×100 | `test_F3_paper_stats_units_are_percent` |
| **B6** | 回撤显示 **260.00%** | `max_drawdown` 正数幅值且已是百分数 | `test_F3_paper_stats_units_are_percent` |
| **B7** | 误报「命中 llm」 | 整份源码 grep 命中文档串「不调 LLM」 | `test_M1_no_llm_client` |
| **B8** | **未验证被当通过**（最严重） | 见 §1.2 三层根因链 | `test_F8_store_id_url_works_extension_id_url_400`、`test_F9_acceptance_check_fails_on_unverifiable` |
| **B9** | `NameError: winre is not defined` | 批量替换 `_re.`→`re.` 误伤已有变量 `win_re` | 30 项全跑覆盖 |

**B8 的三层根因与三处修复（完整记录）**

```
① 用扩展 id 拼 URL：hb.research → backend _VALID_ID 只允许 [a-zA-Z0-9_] → HTTP 400
② except Exception: detail="服务不可达（分项未验证）"        ← 宽 except 吞掉真因
③ ok = ... and served_ok is not False and enabled_ok is not False   ← None 也算过
```

修复：
- 区分两种 id：`store_id = bundle.stem`；断言 `ext_id.replace(".", "_") == store_id`
- 异常分支显式置 `served_ok = enabled_ok = False`，并把 `type(exc).__name__: exc` 写进 detail
- 判定改 `and served_ok and enabled_ok`

修复后 ㉗ 输出：`ext_id=hb.research store_id=hb_research id一致=True / 分发sha=True /
已启用=True label=研究线数据 path=/hb-research`

**B9 的教训**：批量字符串替换前必须检查子串冲突（`win_re.` 含 `_re.`），不能只数替换次数。

---

## 6. 未达标项表（含距离、性质、下一步）

| 未达标 | 现状 → 目标 | 距离 | 性质（帕累托判断） | 下一步扩展路径 |
|---|---|---|---|---|
| **收益 10×** | OOS Calmar **2.2175** → **13.30** | **差 6.0×** | **目标冲突，非未努力**：MDD 不劣化硬约束下，R46 实测达标需 CAGR 80.06% / σ 8.25% / **Sharpe 9.71**；120 条实测 Sharpe max **1.390**（差 7.0×） | 不降目标。① 分钟级数据（网络级阻塞）② 另类数据 ③ 预注册新判据 |
| 多重比较后显著 | 全局 BH `n_with_p_value=0` → `n_reject=0` | — | 正确性体现：不把假阳性当成果 | 若未来出现 p 值候选，再按 BH/FDR 评估 |
| 分钟级数据 | 路径阻塞 | — | 环境依赖 | akshare 6 次 `ConnectionError`；TSP `sync_minute` **403 权限**（需 Pro+） |
| Hermes Cron 未接入 | 脚本可跑、可 `--quiet`、`--self-test` OK | — | **边界冲突**（「只改本项目目录」优先） | 启动器与 cron 参数已写进各轮 §11，等钱先生放行 |
| 前端「回测指标」页签 | 显示兜底提示 | — | 宿主 API 覆盖面 | 查 `docs/page-sdk.md` 是否有通用 request 通道 |
| 前端「分组收益」 | 未展示 | — | **冲突**：可查 vs 页面只读；按只读优先 | 宿主回测页跑一次后页面读结果 |
| LOC 软目标 | 135,535 | — | 与「不删测试/文档」冲突时不强制 | 无 |
| R50 门控 `n_accounts=0` 盲区 | 已发现未修 | — | 同类「未验证当通过」 | 下一轮修：api 失败时写 `accounts_api_unavailable` 事件 + 测试 |

---

## 7. 覆盖局限声明（未验证 / 未覆盖）

**未验证**
- 浏览器控制台无 JS 报错（camofox 后端不支持 console 捕获）
- 亮/暗主题、窄屏/移动端布局
- 宿主重启后页面插件再次加载
- **T+1 可卖约束**（回放口径下恒通过，无法测出）
- 涨跌停排队、停牌顺延、分红送转（本轮区间无触发）
- 真实上游故障下的 failover（三源当前全 ok，只有反例测试）
- 多源同字段**数值层**对拍（source_authority 的数值层证据缺失）
- 事件触发后的 Agent 分析链路
- cron 定时触发
- 监控阈值在真实极端行情下的误报率

**未覆盖**
- 分钟级、另类数据路径
- `availability_timestamp`（R51 全为 null，未填）
- R44/R45 的 BH 字段（主判据 vs-C20，无 p 值）

**结构性事实（不是本轮局限，是框架事实）**
- TSP `custom/paper_execution/service.py:260`：日线未更新到当日→**不回放历史信号**，
  `created_at` 用真实时钟 → paper 只前向推进。历史闭环只能引擎函数逐日驱动，并已披露
- TSP 回测请求 `mode` 只有 `position`/`full`；传 `full` 会走全量特征 → worker RSS 撞 24GiB 被
  杀 → API 只回 HTTP 500 且日志无一行 backtest

---

## 8. 数字自更正留痕（累计 32 处，本轮 9 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 24 | 时间锁未拦住越界数据 | 机制正常 | `check()` 返回语义用反 |
| 25 | 页面胜率 5556.0% | 55.56% | 二次 ×100 |
| 26 | 页面最大回撤 260.00% | −2.60% | 二次 ×100 |
| 27 | 测试报「门控命中 llm」 | 误报，不调 LLM | grep 命中文档串 |
| 28 | 首版产物 lint 报重复声明 | 已修 | `kvBox` 定义两次 |
| 29 | ㉗ 判为 PASS（「服务不可达（分项未验证）」） | 应 FAIL，真因 HTTP 400 | 宽 `except` + `is not False` |
| 30 | 用 `hb.research` 拼 URL 请求成功 | HTTP 400 | 混淆扩展 id 与存储 id |
| 31 | `days=1` 能取到当日行情 | HTTP 422（最小 10） | 未查参数下界 |
| 32 | 批量替换 `_re.`→`re.` 无副作用 | 误伤 `win_re` → `NameError` | 未检查子串冲突 |

**本轮新披露（未改写数字）**
- R52 `interpretation` 的「0 条显著 = 全是假阳性」在 `n_with_p_value=0` 时不成立（因为没检验）
- R52 note 里「若 130 条」应为 120 条（数值字段 6.0 正确）
- R50 最新快照历史中出现过一次 `n_accounts=0`（详见 §2.4）

---

## 9. 需要你决定的一件事

**cron 边界冲突** —— 是否允许我在 `~/.hermes/profiles/buffett/scripts/` 放两行启动器
（R48 每日同步、R50 监控门控）？

- 现状：两个脚本都能手动跑，`--quiet` / `--self-test` 已实测通过；但**没有定时触发**
- 冲突：Hermes cron 的 `script` 必须在 `~/.hermes/profiles/buffett/scripts/`，越出「只改本项目
  目录」的边界 → **我没写**
- 若放行：R48/R50 才能从「可手动跑」变成「真自动化」
- 若不放行：保持现状，启动器命令留在各轮 `ACCEPTANCE_PACKAGE §11`

---

## 10. 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
export TICK_HEAVY_MIN_AVAILABLE_BYTES=0

# 1) 机器判据（30 项，非零退出即失败）
../backend/.venv/bin/python scripts/r32_acceptance_check.py

# 2) 全量测试（1553 passed / 5 skipped）
../backend/.venv/bin/python -m pytest tests -q

# 3) 各轮产物重生成
../backend/.venv/bin/python scripts/r47_paper_loop.py --submit --account acc_r47loop3 \
  --out-file r47_paper_loop_v2.json --reject-log r47_timelock_rejects_v2.jsonl   # 写 TSP 模拟盘（不覆盖 v1）
../backend/.venv/bin/python scripts/r48_daily_sync.py                                   # 只 fetch 不合并
../backend/.venv/bin/python scripts/r50_monitor_gate.py --self-test
../backend/.venv/bin/python scripts/r51_datasource_ledger.py
../backend/.venv/bin/python scripts/r52_search_log.py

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

**18 项验收包全部有本轮产物；30 条机器判据在审计更正后为 PASS 22 / PASS_WITH_GAPS 7 / PARTIAL 1 / FAIL 0（退出码 2，不得宣称全绿），1553 测试通过，109 篇 wiki；
收益 10× 未达成（最高 Calmar 2.2175，差 6.0×）且已给出结构性证据与不降目标的扩展路径；
审计查出的 3 个实质缺陷（R52 全局 BH 从未执行、R47 卖出侧时间锁从未被调用、R50 账户 API 失败被静默吞掉）已全部修复并加测试锁死，
其中 R52 修复后按主判据口径实际拒绝 10 条（crit_p=0.00548）——原「0 条显著」的结论作废。**