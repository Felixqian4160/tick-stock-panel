# cron_launchers —— Hermes Cron 门控启动器（权威副本）

本目录是 **权威源**；实际被 Hermes cron 调用的是部署副本
`~/.hermes/profiles/buffett/scripts/hb_*.py`（Hermes 要求 `script` 相对该目录解析）。
两份必须逐字节一致 —— `tests/test_cron_launchers.py` 做漂移检测。

## 为什么要启动器

Hermes cron 的 `script` 只按 `HERMES_HOME/scripts/` 解析相对路径，**不能指向项目目录**。
为不把判定逻辑复制到项目外，启动器只做四件事：

1. 固定解释器（`backend/.venv/bin/python`）与 `TSP_HEAVY_MIN_AVAILABLE_BYTES=0`；
2. `cwd` 切到 `hermes_bridge/`，让脚本内的 `HERE / "out"` 落到项目内；
3. 向 `hermes_bridge/out/cron_heartbeat.jsonl` 追加一行心跳（job/at/rc/note）；
4. 裁剪输出：无事件 → 零输出（cron 不投递）。

判定逻辑全部在项目内 `scripts/r48_daily_sync.py` / `scripts/r50_monitor_gate.py`，
**零复制**。启动器不调 LLM、不写 TSP 模拟账户。

## 部署

```bash
cp hermes_bridge/cron_launchers/hb_*.py ~/.hermes/profiles/buffett/scripts/
chmod +x ~/.hermes/profiles/buffett/scripts/hb_*.py
```

## 预注册调度（提交给用户批准后生效）

| 任务 | script | 调度 | 静默条件 |
|---|---|---|---|
| TSP-R48-每日同步检测 | `hb_r48_daily_sync.py` | 工作日 09:05（Asia/Shanghai） | 上游无变更且契约测试 rc=0 |
| TSP-R50-监控门控 | `hb_r50_monitor_gate.py` | 工作日 16:00（Asia/Shanghai） | 无事件 |
| TSP-R21-因子面板日更 | `hb_r21_daily_refresh.py` | 工作日 16:30（Asia/Shanghai） | （不静默：每次都打印新鲜度摘要） |

两者都用 `no_agent=true`（不调 LLM，脚本 stdout 原样投递），`deliver=origin`。

## 手动验证（已实测）

```bash
python3 ~/.hermes/profiles/buffett/scripts/hb_r50_monitor_gate.py
# → [monitor] 1 个事件
#     [info] cash_idle: 连续 13 个净值日空仓且持有现金 1,000,000
#   rc=0

python3 ~/.hermes/profiles/buffett/scripts/hb_r48_daily_sync.py
# → 零输出（上游无变更、契约测试 rc=0）
#   rc=0
```

心跳落盘（用于验收「是否已定时触发」）：

```bash
tail -2 hermes_bridge/out/cron_heartbeat.jsonl
# {"job": "r50_monitor_gate", "at": "...", "rc": 0, "stdout_bytes": 63}
# {"job": "r48_daily_sync",  "at": "...", "rc": 0, "note": "changed=0 contract_rc=0 decision=not_merged"}
```

## 状态：已注册，调度器实测触发成功；首次「到点自动触发」尚未发生

两个任务均已注册并启用（用户批准后保存）：

| 任务 | job_id | 调度 | 首次到点 |
|---|---|---|---|
| TSP-R48-每日同步检测 | `235a1c935bd0` | `5 9 * * 1-5`（weekdays 09:05） | 2026-12-28 09:05 |
| TSP-R50-监控门控 | `4b156a58f18f` | `0 16 * * 1-5`（weekdays 16:00） | 2026-12-28 16:00 |
| TSP-R21-因子面板日更 | `a17941c1ade9` | `30 16 * * 1-5`（weekdays 16:30） | 2026-12-28 16:30 |

已通过调度器路径手动触发（`cronjob(action='run')`）验证过两次，证据是**调度器写下的心跳**而非人工运行：
```
{"job": "r48_daily_sync", "at": "...T12:47:06", "rc": 0, "note": "changed=2 contract_rc=1 ..."}  ← 修复前，暴露 B13
{"job": "r48_daily_sync", "at": "...T13:34:18", "rc": 0, "note": "changed=2 contract_rc=0 ..."}  ← 修复后
```
因此判据 ㉖/㉘ 仍为 `PASS_WITH_GAPS`：**注册与调度链路已验证，但「按时刻自动触发」还没有真实发生过**。
只有到点后的心跳才算定时触发证据；人工跑的不算。

## B13：调度触发暴露的环境耦合（已修）

首次调度触发时契约测试 `rc=1`（2 个 MCP 集成测试 `ModuleNotFoundError: No module named 'mcp'`），
手动复跑却全绿。根因是**测试依赖调用者环境**，不是契约坏了：

- 测试进程内 `from mcp import ClientSession` —— 而 `mcp` 只属于 bridge 的 `.venv`
  （`requirements.txt` 明令不往 `backend/.venv` 装东西），本机能过纯因开发 shell 的 `PYTHONPATH`
  偶然指向别的 venv；
- `test_F7` 直接 `subprocess.run(["node", ...])`，node 只在 `~/.hermes/node/bin`，最小 PATH 找不到。

修法：MCP 调用移到 `scripts/mcp_probe.py`（由 bridge `.venv` 执行）；契约测试与判据 ⑦ 都剥离
`PYTHONPATH`/`PYTHONHOME`；`test_F7` 改 `_find_node()` 回落。验证口径：
`env -i PATH=/usr/bin:/bin HOME=$HOME pytest tests -q` 与常规环境**逐项一致**（1553 passed / 5 skipped）。

## 边界

- 不改 TSP 核心框架文件；启动器只经 TSP Open API 只读。
- 不自动合并上游变更（R48 只输出 `decision`，合入由人裁决）。
- Gateway 进程挂掉时 cron 不触发 —— TSP 自身告警推送是并行通道，不依赖本链路。
