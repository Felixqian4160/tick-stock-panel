# R53 — TSP 前端数据可查性收口（㉗ 从 PARTIAL 到 PASS）

## 一、问题

验收项 ㉗（TSP 前端可用性）此前为 **PARTIAL**，缺口三条：

| # | 缺口表述（旧） | 实际根因（实测） |
|---|---|---|
| 1 | 回测指标取不到数据 | bundle 调 `ctx.api.backtestRuns` / `backtestHistory` —— **这两个方法在宿主 API 里根本不存在**（宿主真实提供 `backtestCandidates()`）。这是**我自己的调用错误**，不是宿主缺端点 |
| 2 | 分组收益未实现 | 数据在 `out/factor_eval_v1.parquet`（`g1_ann/g3_ann/g5_ann/group_monotonic`），但**没有任何后端端点能读它**；`/api/factors/trial` 只返回 IC 序列。页面又被禁止发起计算 |
| 3 | 策略候选空缓存 | 宿主 `screenerCachedSummary()` 存在但 store 为空；`/api/backtest/candidates` 返回 `{"items": []}` |
| 4 | 因子值不可查 | 宿主**没有**「按股票×日期读原始因子值」的端点。`/api/factors` 只给定义，`/api/backtest/factor/columns` 只给列清单 |
| 5 | 模拟账户净值/持仓/委托/成交 | 有端点，但**返回键不是直觉名**：`/trades` → `fills`、`/positions` → `holdings`。凭名字猜会造出假缺口（本轮踩到） |

另有一处**判据自身的缺陷**：`c27` 的 `data_gaps` 是**硬编码 append** 的三条字符串，
于是无论是否修好都恒判 PARTIAL。**判据恒 PARTIAL 与恒 PASS 同样是失效**。

## 二、做法（不改 TSP 核心，走官方扩展契约）

宿主 API 不提供这些读取能力，但 TSP 的扩展契约里正好有只读数据通道：
`ext_data` 快照表 + `ctx.api.extDataRows(id, {columns})`。
因此新增适配层 `scripts/r53_publish_eval_tables.py`，把**已有产物**发布成四张只读快照表。

| 表 id | 行语义 | 行数 | 来源（未重算） |
|---|---|---|---|
| `hb_factor_values` | 一行 = 一只股票 × 全部因子列 | 799 × 545 | `data/factor_values/2026.parquet` 最新交易日 |
| `hb_factor_eval` | 一行 = 因子@窗口 | 2286（762 × 3 窗口） | `out/factor_eval_v1.parquet` |
| `hb_candidates` | 一行 = 一个候选策略 | 120 | `out/r52_search_log.json` |
| `hb_backtest_runs` | 一行 = 一次回测 | 149 | `data/backtest_runs/*.json` |

安全性：`numeric_timeseries_ext_columns()` 明确排除 `mode == "snapshot"` 的表，
所以这些表**不可能**进入回测矩阵 —— 无未来函数风险。脚本只走 Open API
（`POST /api/ext-data`、`POST /{id}/upload`、`PUT /{id}`），不删不覆盖任何既有表，
不碰业务表（`dyn_ic_score` 等未动）。

## 三、实现过程中发现并修复的四个真实缺陷

### 缺陷 1：快照表按 symbol 去重 → 2286 行被静默裁成 762

`services/ext_data.py` 写盘时执行 `df.unique(subset=key, keep="last")`，
`key = ["symbol"]`（snapshot 模式无 time_field）。我把行标识写成 `factor`，
三个窗口撞键 → 只剩最后一个窗口 `holdout_2026`。

- 修复：行标识改为复合键 `factor@window`，`factor` 另存一列。
- **同时修了校验漏洞**：原回读只判 `rows > 0`，所以 762 也「通过」。现改为
  **`total` 必须等于源帧行数**，不等即抛错。

### 缺陷 2：`strategy` 列塞进整份策略对象

`data/backtest_runs/*.json` 的 `strategy` 是对象（含 scoring/params/sha256），
直接 `str()` 让单行达数 KB，`/rows` 响应一度 149 KB。

- 修复：只取 `strategy.id`（回退 `name`），截断 64 字符；响应降到 41 KB。

### 缺陷 3：单位口径二次换算

`oos_mdd` / `max_drawdown` 在扩展表里是**负的小数**（-0.0567 = -5.67%）。
bundle 的 `fmtDrawdown` 是给 `/api/paper/stats` 的「正数幅值百分数」写的
（那里 `max_drawdown=2.6` 表示 2.6%），套用后显示成 `--5.67%`。

- 修复：新增 `fmtSignedPctFrac`（`×100` 保留符号），扩展表数值一律走它。

### 缺陷 4：字典生成器漏给 ext 表补 `inputs`

`scripts/r16_field_dictionary.py` 把 `ext_data/*` 单独分支处理，漏了 A7 的
`inputs` 步骤 → ext 表里任何带全局公式的列（如 `turnover_rate`）都没有 `inputs`，
判据 `test_a7_derived_columns_have_inputs` 挂。同一分支还把快照表路径一律写成
`timeseries/date=*/part.parquet` —— 「表在哪」这条元数据直接说错。

- 修复：ext 分支补 A7 `inputs`（与主分支同口径）；路径按 `config.json` 的真实
  `mode` 写（snapshot → `part.parquet`）。
- 回归：`test_a8_ext_tables_also_declare_inputs_and_real_path`。

### 缺陷 5：判据硬编码缺口（最重要的一个）

`c27` 原实现：

```python
data_gaps = []
if "分组收益" not in src:
    data_gaps.append("分组收益未展示（源码 0 处出现）")
data_gaps.append("回测指标取不到数据（宿主 api 未暴露 backtest runs 端点）")
data_gaps.append("策略候选页签当前为空缓存")
```

后两条无条件追加 → 恒 PARTIAL。现改为**逐项实测**：请求真实端点、检查
`total > 0`、检查关键字段非空、检查 bundle 是否真的引用了该表，
并检查 bundle 是否仍在调用宿主不存在的方法。

为了让「实测」可被反例检验，把探测函数提到模块级
（`_ext_rows_total` / `_paper_count`），回归测试可 monkeypatch 造空表。

## 四、验证（全部为真实执行结果）

### 判据

```
共 30 项：PASS 23 / PASS_WITH_GAPS 7 / PARTIAL 0 / FAIL 0
退出码 = 2（存在已披露缺口；不得对外宣称「全绿」）
```

㉗ 明细：`数据缺口(实测)=无`

（此前：PASS 22 / PASS_WITH_GAPS 7 / PARTIAL 1 / FAIL 0）

### 前端数据可查性逐项实测

| 数据类 | 端点 / 表 | 实测 |
|---|---|---|
| 因子值 | `hb_factor_values` | 799 行 × 545 列，`data_date=2026-12-23` |
| IC / Rank IC | `hb_factor_eval.rank_ic_mean` + `/api/factors/trial` | 非空 |
| 分组收益 | `hb_factor_eval.g1_ann/g3_ann/g5_ann` | 非空，三窗口各 762 行 |
| 策略候选 | `hb_candidates` | 120 行，含 `p_vs_base` / `p_vs_c20` |
| 回测指标 | `hb_backtest_runs` | 149 行，`annual_return`/`max_drawdown` 非空 |
| 模拟账户净值 | `/api/paper/nav` | `acc_r47loop` 20 点 |
| 模拟账户持仓 | `/api/paper/positions` → `holdings` | 空（**合法**：R47 已全部卖出平仓） |
| 模拟账户委托 | `/api/paper/orders` → `orders` | 非空 |
| 模拟账户成交 | `/api/paper/trades` → `fills` | 非空 |

### 测试

```
1556 passed, 5 skipped, 20 warnings in 11.49s
```

新增回归 3 条：

- `test_F10_c27_gaps_are_measured_not_hardcoded` — 旧硬编码串必须消失，实测调用必须存在
- `test_F11_c27_downgrades_when_table_is_empty` — 反例：表读空时 ㉗ 必须降档（**证明判据真的在测量**）
- `test_a8_ext_tables_also_declare_inputs_and_real_path` — ext 表 `inputs` 与真实路径

### 前端分发

```
served sha256 = 520cd9ea820796c7f3e38bc1121eddf1d2eb218db174bdab09f12491af9d9bca
local  sha256 = 520cd9ea820796c7f3e38bc1121eddf1d2eb218db174bdab09f12491af9d9bca
size = 29659 B   enabled = true   path = /hb-research
```

### 字段字典

`PASS: 23 tables / 1396 fields match parquet schema`（新增 4 张 ext 表）

## 五、复现命令

```bash
cd hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r53_publish_eval_tables.py
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 bash scripts/rebuild_dict_chain.sh
cd ext_pages
curl -s -X POST http://127.0.0.1:3018/api/ext-pages/upload \
  -F 'id=hb_research' -F 'file=@hb_research.js;filename=hb_research.js'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/manifest \
  -H 'Content-Type: application/json' -d '{"label":"研究线数据","path":"/hb-research"}'
curl -s -X PUT http://127.0.0.1:3018/api/ext-pages/hb_research/enabled \
  -H 'Content-Type: application/json' -d '{"enabled":true}'
cd ..
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```

## 六、数字自更正留痕

| 曾报告 | 真实 | 错因 |
|---|---|---|
| `hb_factor_eval` 发布成功（回读 `rows=3`） | 落盘仅 **762** 行，缺两个窗口 | 回读只判 `rows > 0`，未比对 `total` 与源行数；快照按 symbol 去重 |
| 「模拟账户持仓在所有账户均为空」「成交在所有账户均为空」（判据报出的缺口） | **假缺口**，实际有数据 | 判据用了不存在的返回键 `positions` / `trades`，真实键是 `holdings` / `fills` |
| ㉗ PARTIAL（三条缺口） | 缺口成因全部是**读不到**而非「宿主不给」 | 旧判据把结论写死，未做实测；且 bundle 调用了宿主不存在的方法 |

## 七、覆盖局限（未验证，不得写成通过）

- 前端仅在 **API 与源码层**验证：分发 sha 一致、数据端点非空、bundle 语法通过、
  无宿主内部 import。**未做浏览器端到端渲染验证**（未截图/未驱动浏览器）。
- `hb_factor_values` 只是**最新交易日**快照，不是全历史面板；历史因子值仍无前端通道。
- `hb_backtest_runs` 是 `data/backtest_runs/*.json` 的静态快照，
  宿主机上新跑的回测**不会自动出现在表里**，需重跑发布脚本。
- 模拟账户持仓为空是合法状态，因此判据只校验「键存在」，不校验非空。
