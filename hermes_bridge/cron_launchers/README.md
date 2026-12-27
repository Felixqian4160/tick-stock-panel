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

## 状态：定时触发尚未生效

cron 注册在审批卡片环节**超时未保存**（两个任务各等 2 分钟无响应，按 `do not retry` 未重试）。
因此判据 ㉘ 仍为 `PASS_WITH_GAPS`，措辞保持「手动可跑，未构成实时自动监控」。

判定「已定时触发」的唯一证据是 **cron 自动运行产生的心跳行**（人工跑的不算）：
批准后需连续观察 ≥2 个交易日，且心跳的 `at` 落在预定时刻区间内。

## 边界

- 不改 TSP 核心框架文件；启动器只经 TSP Open API 只读。
- 不自动合并上游变更（R48 只输出 `decision`，合入由人裁决）。
- Gateway 进程挂掉时 cron 不触发 —— TSP 自身告警推送是并行通道，不依赖本链路。
