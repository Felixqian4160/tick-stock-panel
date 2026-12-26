# ACCEPTANCE_PACKAGE_R48 —— 每日 TSP 同步检测（验收包第 14 项）

> 分支 `feature/r28-build-optimize`。本轮新增验收包第 **14 项**（每日 TSP 同步记录）。
> 报告不含时钟字段。

---

## 1. 验收判据脚本

- `scripts/r48_daily_sync.py`：**只检测、不自动合并**。执行 `git fetch origin --prune` →
  计算 `HEAD...origin/main` 的 ahead/behind → 按路径前缀做影响评估 →
  扫描破坏性候选（BREAKING/deprecat/rename/remove/schema/migrat）→
  跑本项目自身契约测试 → 落盘 `out/r48_sync_log.jsonl`（跨日累积）+ `out/r48_sync_latest.json`。
- **不执行** `git merge` / `git pull`。决策字段固定为 `not_merged`，理由写明。

## 2. 基线 / 候选指标表

| 项 | 值 |
|---|---|
| 仓库 | `/media/felix/f/quant/tsp/tick-stock-panel` |
| 本地分支 | `feature/r28-build-optimize` |
| 本地 HEAD | `621ddbc5` |
| 上游 ref | `origin/main` @ `56a0b785` |
| ahead / behind | **53 / 0** |
| 工作区未提交文件数 | 2（本轮提交前的 ALIGNMENT_LOG 等，已在 R47/R48 提交中入库） |
| 契约测试 | `pytest tests -q` → **rc=0 / 1479 passed / 5 skipped** |
| 运行时间 | 约 11 s（含 fetch + 全量契约测试） |

## 3. 策略候选表

本轮不涉及策略研发，无新候选。

## 4. 回撤硬约束对照表

本轮不涉及回测，不适用。

## 5. 非 ok 分布表

| 项 | 结果 |
|---|---|
| fetch 失败 | **0**（`fetch_ok=True`） |
| 上游新提交 | **0**（behind=0） |
| 破坏性候选 | **0** |
| 契约测试失败 | **0** |

## 6. 非有限 IC 因子清单

本轮不计算因子，无新增。

## 7. 权威口径声明

- 上游权威 = `origin/main`（GitHub `shy3130/tick-stock-panel`，经 gh-proxy 镜像拉取）。
- 本地权威 = 当前分支 `feature/r28-build-optimize`；**本地领先上游 53 个 commit 属预期**
  （本项目所有 R33–R47 研究线都在此分支，未推上游）。
- 合并权威 = **人**。脚本只给证据与影响评估，不替人做合并决定。

## 8. bug → 测试映射表

本轮为新增检测脚本，无既有 bug 修复。
脚本内有一处残留表达式（`"--timeout=300" if False else "-x"`）已清除 —— 属写码残留，
不产生错误行为，但会污染命令语义，已修。

## 9. 数据正确性指标

| 指标 | 值 |
|---|---|
| `git rev-list --left-right --count HEAD...origin/main` | `53  0` |
| 上游 commit 数 | 0（behind=0，无新提交） |
| 影响模块分布 | 空（无变更文件） |
| 契约测试 | rc=0 / 1479 passed / 5 skipped |

## 10. 数字自更正留痕（累计 28 处，本轮无新增）

本轮无数字错误。

## 11. 未达标项表（含帕累托判断与下一步扩展路径）

| 未达标 | 现状 | 原因 | 证据 | 帕累托判断 | 下一步扩展路径 |
|---|---|---|---|---|---|
| **自动化程度** | 脚本已支持 `--quiet` 门控（无变更零输出，实测 rc=0 静默），但**未接入 Hermes cron** | **边界冲突**：Hermes cron 的 `script` 字段要求脚本位于 `~/.hermes/profiles/buffett/scripts/`，超出「只修改本项目目录内文件」边界 | `--quiet` 实测静默且日志仍累积（3 条） | 不冲突，是边界优先 | 由钱先生决定是否允许在该目录放一行启动器；命令见下方 |
| **上游变更影响评估未在真实变更上验证** | 本轮 behind=0，无变更可评 | 上游当前无新提交 | `r48_sync_latest.json` | — | 等上游有新提交时按流程走一遍并记录 |
| **未验证破坏性变更处理路径** | 破坏性候选分支代码已写但未触发 | 同上 | — | — | 构造一次模拟变更验证（下一轮） |

**cron 接入所需的一行启动器（需钱先生确认后可放行）**：

```bash
# 放到 ~/.hermes/profiles/buffett/scripts/r48_sync_cron.sh（当前未创建，越界）
#!/usr/bin/env bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r48_daily_sync.py --quiet
```

对应 cron 参数：`no_agent=true`、`schedule="every day at 16:30"`、`workdir=hermes_bridge`、
`deliver=origin`。**不调 LLM**，无变更静默退出。

## 12. 覆盖局限声明（未验证项清单）

- **未验证**：真实上游变更下的影响评估（behind=0）。
- **未验证**：破坏性变更的迁移方案生成（分支未触发）。
- **未验证**：cron 定时触发（尚未接入）。
- **未覆盖**：只检测 `origin/main`，未检测 release/tag。
- 本轮产物为**流程证据**，不构成对上游兼容性的结论。

---

### 复现命令

```bash
cd /media/felix/f/quant/tsp/tick-stock-panel/hermes_bridge
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r48_daily_sync.py
# 只看本地状态、不联网：
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r48_daily_sync.py --offline
```
