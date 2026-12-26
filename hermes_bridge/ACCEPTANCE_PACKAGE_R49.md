# ACCEPTANCE_PACKAGE_R49 —— TSP 前端集成（验收包第 13 项）

> 分支 `feature/r28-build-optimize`。本轮新增验收包第 **13 项**（TSP 前端可用性检查）。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

`tests/test_r49_page_pack.py` **9 passed**，锁定 7 条不变量：

| 不变量 | 内容 |
|---|---|
| F1 | 产物契约：id 命名空间化且合法、apiVersion=1、path 静态非根、export default、含 mount |
| F2 | 禁止 `import '@/lib/...'`（产物构建中不可解析） |
| F3 | **单位语义**：`/api/paper/stats` 的 `win_rate`/`max_drawdown` 已是百分数，不得再 ×100；`/api/factors/trial` 的 `ic_win_rate` 是 0-1 小数，必须 ×100 |
| F4 | 后端分发的 `bundle.js` sha256 必须等于上传文件 |
| F5 | 已启用 + label/path 已回填 + 无宿主试载错误 |
| F6 | `navigation[].routeId` 必须能在 `routes[]` 中找到 |
| F7 | 产物必须是可解析的 ESM（`node --check`） |

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 承载方式 | **TSP Page Pack v1**（`/api/ext-pages`），不另建 UI、不改 TSP 核心框架 |
| 包 id / 路由 | `hb.research` / `/hb-research` |
| 产物 | `hermes_bridge/ext_pages/hb_research.js`，**21,382 B**（上限 5 MB） |
| 构建方式 | **零依赖零构建**：原生 DOM 单文件 ES 模块，不用 React，无 node_modules |
| sha256 | `f954df5ad54c707af0bbc6d853e55d1a5cb268b604bc889b1c9c246732a41f81`（分发逐位一致） |
| 运行时间 | 安装 + 启用 + 浏览器验证 < 30 s |
| 核心 LOC | 135,535（backend/app，**本轮未改 TSP 核心一行**） |

## 3. 策略候选表

本轮为前端承载，不产生策略候选。页面「策略候选」页签只读宿主 screener 缓存。

## 4. 回撤硬约束对照表

本轮不涉及回测，不适用。

## 5. 非 ok 分布表

| 项 | 结果 |
|---|---|
| 上传失败 | 0 |
| 宿主试载错误（`error` 字段） | 空（无错误） |
| ESM 语法错误 | 0（`node --check` 通过） |
| 浏览器控制台报错 | 未采集（camofox 后端不支持 console 捕获，**列入未验证**） |

## 6. 非有限 IC 因子清单

不涉及（页面只读展示，不计算 IC）。

## 7. 权威口径声明

- **前端权威 = TSP 自身 Page Pack 机制**（`docs/page-sdk.md` v1 契约），适配层全部在本项目目录内。
- 数据权威 = 宿主 Open API（`ctx.api`），页面**不发起任何计算型操作**，只读。
- 不建独立 UI、不建独立交易引擎。

## 8. bug → 测试映射表（本轮新增 3 个已确认 bug）

| bug | 现象 | 根因 | 测试 |
|---|---|---|---|
| **B4 重复声明** | 写文件时 lint 报 `SyntaxError: Identifier 'kvBox' has already been declared` | 我在 Tab 2 后重复定义了 `kvBox` | `test_F7_bundle_parses_as_esm` |
| **B5 胜率显示 5556.0%** | 页面显示胜率 5556.0%，实际 55.56% | `/api/paper/stats` 的 `win_rate=55.56` 已是百分数，我过了 ×100 的 `fmtPct` | `test_F3_paper_stats_units_are_percent` / `test_F3_live_api_units_match_source` |
| **B6 最大回撤显示 260.00%** | 页面显示 260.00%，实际 2.60% | 同上，`max_drawdown=2.6` 是**正数幅值且已是百分数** | `test_F3_paper_stats_units_are_percent` |

复现：`TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r49_page_pack.py -q`

## 9. 数据正确性指标（浏览器实测，非声明）

用 camofox 真实浏览器打开 `/hb-research`，读取 `main.innerText` 逐值核对：

| 页面显示项 | 实测值 | 接口真实值 | 一致 |
|---|---|---|---|
| 因子库总数 | 605 | `/api/factors` → 605 | ✅ |
| 分组分布 | 自定义 274 · ZB 技术指标 65 · 扩展因子移植 46 · TA-Lib 窗口扩展 46 · … | 同左 | ✅ |
| 模拟账户 总资产 | 1,108,853.28 | `overview.total` = 1108853.28 | ✅ |
| 累计盈亏 | 108,853.28 | `total_pnl` = 108853.28 | ✅ |
| 回合数 | 9 | `stats.rounds` = 9 | ✅ |
| 胜率 | **55.56%** | `win_rate` = 55.56 | ✅ |
| 最大回撤 | **−2.60%** | `max_drawdown` = 2.6 | ✅ |
| 平均持有 | 29.0 天 | `avg_holding_days` = 29.0 | ✅ |
| 净值序列 | 20 个交易日 2025-12-25→2026-01-23，首日 995,789.37 → 末日 1,108,853.28 | `nav` 序列 | ✅ |
| 委托 | 18 笔，全部 `filled` | `orders` | ✅ |
| 侧栏入口 | 「研究线数据」→ `/hb-research` | `navigation` | ✅ |

修复前反例：`has5556=true`、`has260=true`；修复后均为 `false`。

## 10. 数字自更正留痕（累计 31 处，本轮新增 3 处）

| # | 曾报告 | 真实值 | 错因 |
|---|---|---|---|
| 29 | 页面显示「胜率 5556.0%」 | 55.56% | `win_rate` 已是百分数，二次 ×100 |
| 30 | 页面显示「最大回撤 260.00%」 | −2.60% | `max_drawdown` 是正数幅值且已是百分数，二次 ×100 |
| 31 | 首版产物 lint 报重复声明 | 已修复 | `kvBox` 定义两次 |

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **「回测指标」页签取不到数据** | 显示「未取到回测记录」提示 | 宿主 `api` 封装未暴露 backtest runs 端点（我试了 `backtestRuns`/`backtestHistory` 两个候选，均不存在）；页面又不允许直接 fetch 任意端点 | `test` 未覆盖此项；页面代码有 3 行兜底提示 | 不冲突：这是宿主 API 覆盖面问题，非页面缺陷 | 查 `docs/page-sdk.md` 是否有通用 `request` 通道；若有则补；若无则提交扩展方案给宿主 |
| **分组收益未在前端展示** | 5 个页签里没有「分组收益」 | `/api/factors/trial` 只返回 IC 序列，不含分组收益；分组收益需 `POST /api/backtest/factor/run`（计算型，页面明确不做计算） | 接口实测 | 冲突：**验收项要求「分组收益可查」vs 页面不发起计算**。我按「页面只读」优先，列为未达标 | 在宿主「回测」页跑一次 factor backtest，再让页面读其结果（需先确认宿主暴露该结果端点） |
| **控制台报错未采集** | — | camofox 后端不支持 console 捕获 | 工具限制 | — | 换 Playwright 或读 `window.onerror` 缓冲 |

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：浏览器控制台无 JS 报错（工具不支持采集）。
- **未验证**：深色/亮色两套主题下的视觉表现（只测了当前主题）。
- **未验证**：窄屏/移动端布局。
- **未验证**：页面在「设置 → 页面管理」里的排序/隐藏交互。
- **未验证**：宿主机重启后的再次加载（只验证了上传后刷新）。
- **未覆盖**：分组收益、Rank IC 的独立分组视图（见 §11）。
- 本轮产物为**前端承载证据**，不是 alpha 证据。

---

### 复现命令

```bash
# 安装并启用（幂等，同 id 重传即更新）
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge/ext_pages
curl -s -X POST http://127.0.0.1:3018/api/ext-pages/upload \
  -F 'id=hb_research' -F 'file=@hb_research.js;filename=hb_research.js'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/manifest \
  -H 'Content-Type: application/json' -d '{"label":"研究线数据","path":"/hb-research"}'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/enabled \
  -H 'Content-Type: application/json' -d '{"enabled":true}'

# 校验
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python -m pytest tests/test_r49_page_pack.py -q

# 浏览器：打开 http://127.0.0.1:3018/hb-research，侧栏应有「研究线数据」
```
