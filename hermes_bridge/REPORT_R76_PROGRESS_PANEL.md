# R76 — 进度可视化面板（hb.progress，TSP Page Pack v1，只读）

目标：在 **TSP 前端本身** 承载只读进度面板，展示 Hermes 对 TSP 的操作与当前进度；
不另起独立前端/后端，不改 TSP 核心。

**与 `hb_research` 的关系**：**并列** —— 两个独立 Page Pack，各占侧栏一个菜单项
（`/hb-research` 研究线数据、`/hb-progress` 进度面板）；不合并、不取代。
`hb_research` 承载因子值/IC/候选/回测/模拟账户明细；`hb_progress` 只做进度、判据、证据、待办。

## 交付
| 件 | 说明 |
|---|---|
| `ext_pages/hb_progress.js` | 单文件 ES 模块（11.0KB，零依赖），`hb.progress` / apiVersion 1 / path `/hb-progress` / 侧栏「进度面板」 |
| `scripts/r76_publish_progress.py` | 只读发布器：把 out/*.json + registry + git log + cron jobs 汇总成快照表 `hb_progress`（110 行 / 8 段 / 8 列） |
| `scripts/r76_install_panel.py` | 通过 TSP 既有 `/api/ext-pages/{upload,manifest,enabled,bundle.js}` 安装并校验 sha（幂等） |
| `scripts/r76_gate_snapshot.py` | 跑 `bin/verify` + pytest 落 `out/r76_gate.json`（门禁数字来自实测，不手写） |
| `scripts/r32_acceptance_check.py` | 新增 `--json-out`（逐项结果 JSON → 快照）；㉗ 增「进度面板(8视图)=ok」子项，面板缺失记 data_gaps → c27 转 PARTIAL |
| `tests/test_r76_progress_panel.py` | 8 条回归：契约 / 8 视图 / node --check / 只读 / 分发 sha / 行级一致 / gap 展开与 source / 可追溯与过期探测 |

## 8 视图（全部来自快照表 section，不重算）
总览（一句话结论/32 项判据/阻塞缺口/bin/verify/hermes_bridge 测试/当前轮次/HEAD/上游同步/待人工）
判据与验收（32 项四档直显 + **缺口直接展开** + PASS 列表）｜操作链（cron jobs / 心跳 / 时间锁接受-拒绝 / 委派说明）
轮次时间线（git log 30 条，含 commit/日期/复现命令）｜目标与证据（基线/10× 目标/帕累托 top5/搜索日志/全局 BH/已否证路线/扩展路径）
闭环模拟（账户/时间线/净值/选股成交/使用边界）｜数据与因子（因子定义 762/评估数据集/数据源台账/每日同步/失败分支演练）
待办与决策（非 PASS 项展开 / 下一步 / 面板只读边界）

## 实测
- 快照表 `hb_progress`：110 行，`/api/ext-data/hb_progress/rows` total=110 与 `out/r76_progress_rows.json` 逐位一致
- 面板在 TSP 前端 `/hb-progress` 实测渲染：侧栏出现「进度面板」，标题 + 8 页签 + 总览卡片正常，`snapshot rows=110`
- `bin/verify` **210 PASS / 0 FAIL / 0 SKIPED**（exit 0）；`hermes_bridge` pytest **1637 passed / 6 skipped**；ruff All checks passed
- 32 项判据 **PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**（㉗ 明细含「进度面板(8视图)=ok」）
- 新增 ext 表后按既有规则重跑字典链 `scripts/rebuild_dict_chain.sh`（否则 test_r16b_field_dictionary 失败）；重跑后 1637 passed / 6 skipped
- 数字自更正（R76e）：早先记录 1638 / 1639 passed（4 skipped）；本轮实测 **1637 passed / 6 skipped** —— 差异是 2 条因 R27 清理归档数据缺失而 skip（`test_inv_31_ext_partition_format` 缺 `data/ext_data/hb_r7_score_i19fix`、`test_sw_l1_manifest_discloses_pit_limitation` 缺 `data/research/r42_sw_l1/_manifest.json`），**无 failed**；已把本仓库所有出现处统一为 1637/6

## 只读与可追溯
- 面板无 `fetch(` / `method:`（只走宿主 `ctx.api.extDataRows('hb_progress')`）；只有「刷新」按钮，无自动轮询
- 每行带 `source`（数据源路径/命令/口径）；缺口不折叠；四档直显；面板不重算判据、不改目标、不写 TSP 状态
- 面板 bug 不影响主系统停止条件；面板验收记入验收包第 13 项子项（㉗）

## 复现
```
cd hermes_bridge
../backend/.venv/bin/python scripts/r76_install_panel.py
../backend/.venv/bin/python scripts/r76_publish_progress.py
../backend/.venv/bin/python scripts/r32_acceptance_check.py --json-out out/r76_acceptance.json
../backend/.venv/bin/python scripts/r76_gate_snapshot.py
```

## R76c 追加（2026-12-29）
- 面板：卡片加「原始 JSON」展开（点开可见该行原始 JSON）；「复制来源」按钮；todo 行「标已阅」（localStorage，仅本会话可见）；
  顶部显示快照时间；切换页签时轻量探测（limit=1）快照时间变化 → 提示「有新产物，点刷新；面板缓存过期」，不自动轮询。
- `r76_gate_snapshot.py`：pytest 失败测试逐条登记（`failed_tests` 列表，不得只给总数）。
- 判据新增 **第 32 项「条款覆盖登记」**（`c31_coverage_registry`，读 `COVERAGE_REGISTRY.md`，要求含用户裁定/替代门禁/PR 合并门禁/bin/verify/CI NA）。
  结果：**32 项 → PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**。
- 快照表 hb_progress：111 行（criterion 32 行）；pytest **1637 passed / 6 skipped**（R76e 更正）。
- 回归测试：`test_G8_traceable_ops_and_staleness_hint`（原始 JSON / 复制来源 / 标已阅 / 快照时间 / 面板缓存过期 / limit=1 探测）。

## R76d 实测（8 视图渲染，浏览器）
`browser_console` 在 TSP 前端逐个点击 8 个页签后读 `document.body.innerText.length`：
总览 1835 · 判据与验收 5586 · 操作链 1974 · 轮次时间线 6098 · 目标与证据 2203 · 闭环模拟 1210 · 数据与因子 1139 · 待办与决策 3404
→ **8/8 页签有内容，无空视图**。记录：`out/r76_panel_tabs.json`。
页面显示：快照时间 2026-12-29 16:08:02 · rows=111 · 32 项判据 PASS 24 / PASS_WITH_GAPS 8；卡片含「复制来源」与「原始 JSON」。
