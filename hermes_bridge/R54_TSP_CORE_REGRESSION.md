# R54 — TSP 核心回归纳入判据（⑦b）+ 315 失败的真实构成

## 一、问题

判据 ⑦（核心功能未破坏）此前只跑 `hermes_bridge/tests`，**TSP 核心 `backend/tests` 一行未测**。
也就是说「不破坏核心功能」这条一直没有证据 —— 它只是被标成 PASS_WITH_GAPS 而已。
这是判据口径**宽于**验收标准（验收要求「核心功能正常」「单元测试通过」）。

## 二、难点：backend/tests 不能按「全绿」判

实跑 `backend/tests` 全量：

```
315 failed, 5569 passed, 14 skipped, 1 xfailed in 839.99s (0:13:59)
```

若判据要求全绿 → 永远 FAIL。若因为「反正是上游的」而不看 → 又回到无证据。
所以判定口径改为 **「不得出现基线之外的新失败」**，并且基线必须**记录根因分类**。

### 315 个失败的真实构成（不是 315 个 bug）

按 pytest 失败块归类（284 块，块数少于失败行数是因为参数化用例共享一个块）：

| 根因 | 块数 | 说明 |
|---|---|---|
| `env_missing_pytest_asyncio` | **259** | `backend/.venv` 未安装 `pytest-asyncio` → 所有 `async def` 用例直接报 `async def functions are not natively supported`。而 `backend/pyproject.toml` 的 `dev` extras **声明了** `pytest-asyncio>=0.23` 且设了 `asyncio_mode = "auto"` |
| `env_polars_version_drift` | 7 | `polars.exceptions.InvalidOperationError: arithmetic on dtypes str and dyn int`（上游代码对 str 列做 `fill_null(0) + 1`，当前 polars 版本已拒绝） |
| `assertion` | 18 | 真实断言失败（需逐个判断，见下节「未查清项」） |

**关键事实**：`requirements.txt` 明令「backend 是 TSP 生产环境，本工程只读调用它，不往里装东西」。
因此 `pytest-asyncio` 缺失**只能记录为环境缺口，不能靠装包「修好」**。
这也解释了为什么历史记录里 backend 全量是「3 failed」，现在变成 315 —— **依赖环境变化，不是代码退化**。

## 三、做法

新增判据 `⑦b TSP 核心回归`（`scripts/r32_acceptance_check.py::c7b_backend_tests`）：

- 默认**不跑**（保持闸门轻量，且判据不因 15 分钟耗时而被跳过执行）
- `HB_BACKEND_TESTS=1` 时启用：实跑 `backend/tests`，解析 `FAILED` 行，
  判定 `当前 FAILED − 基线 FAILED` 非空 → **FAIL**；否则 **PASS**
- 基线文件 `registry/backend_tests_baseline.json`（**放在被 git 跟踪的位置**，
  不放 `out/` —— `out/` 被 gitignore，基线落在那里等于判据依赖未跟踪文件）
- 基线由 `scripts/r53_backend_tests_baseline.py --from <pytest 输出>` 生成，
  含 `failed_ids`（精确 node id，不是数量）、`root_cause_blocks`（根因分类）、`note`

为什么用**精确 node id 集合**而不是数量：上游增删测试会让数量变化，数量相等不代表失败集相同。

## 四、基线快照（本轮实跑）

```
summary : 315 failed, 5569 passed, 14 skipped, 1 xfailed in 839.99s (0:13:59)
failed  : 312 个唯一 node id / 284 个失败块
root_cause_blocks: {
  env_missing_pytest_asyncio: 259,
  assertion: 18,
  env_polars_version_drift: 7
}
```

## 五、实测判定（⑦b 启用后）

```
PASS | ⑦b TSP 核心回归 | 302 failed, 5582 passed, 14 skipped, 1 xfailed in 869.98s
     基线失败 312 本轮 299 / 新增回归=无 / 本轮转好=13 条
```

### 重要发现：engine jobs / 调度器的 13 条失败是**偶发**，不是确定性失败

同一天、**backend 代码零改动**的两次运行结果不同：

- 基线运行：`test_engine_jobs.py`(11) + `test_engine_schedules.py`(1) + `test_engine_trading_schedules.py`(1) 共 13 条失败
- 本次运行：这 13 条**全部通过**（`本轮转好=13 条`）

结论：这 13 条与本机负载/并发有关（两次运行之间我还在跑其它 pytest 与发布脚本）。
**它们不是确定性缺陷，也不是本轮改动引入的**。

处理方式：**不重刷基线**。基线保留这个偏保守的集合 —— 判据口径是「不得出现基线之外的新失败」，
保守基线只会更难通过，不会放水。若为了让数字好看去重刷基线，等于把判据调松。

## 六、复现命令

```bash
cd backend
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 .venv/bin/python -m pytest tests -q -p no:cacheprovider \
  > /tmp/backend.txt 2>&1
cd ../hermes_bridge
../backend/.venv/bin/python scripts/r53_backend_tests_baseline.py --from /tmp/backend.txt
HB_BACKEND_TESTS=1 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```

## 七、18 个 `assertion` 类失败的实际内容（逐条列出，不笼统说「上游既存」）

| 失败用例 | 报错要点 | 归类 |
|---|---|---|
| `test_ratchets_have_not_grown` | `C5: raw fetch()/axios outside the request wrappers`（`frontend/src/custom/assistant/*.ts`） | TSP 前端契约门禁 |
| `test_root_instructions_stay_small` | `C1: AGENTS.md is 2326 bytes > budget 2000` | TSP 文档预算门禁 |
| `test_prose_budget_has_not_regrown` | `C6: agent-facing prose is 76172 bytes > budget 40000` | TSP 文档预算门禁 |
| `test_cli_exit_code_is_a_usable_gate` | `CompletedProcess(...) exit=1` | engine CLI 门禁 |
| `test_real_spawn_dag_records_reports_and_reuses_after_restart` | `'failed'` | engine jobs（子进程/重启） |
| `test_failed_node_blocks_dependents_and_retry_reuses_verified_parent` | `'failed'` | engine jobs |
| `test_recovery_checks_live_lock_and_fences_delayed_dispatch` | `'failed'` | engine jobs（锁） |
| `test_recovery_keeps_a_committed_result_after_lost_worker_ack` | `'failed'` | engine jobs（恢复） |
| `test_missing_facts_fail_without_reusing_old_output` | `'failed'` | engine jobs |
| `test_final_commit_is_recovered_when_state_write_did_not_happen` | `DID NOT RAISE OSError` | engine 状态写入 |
| `test_save_price_variant_retains_input_and_runs_checked_new_basis` | `KeyError: 'input'` | engine 输入契约 |
| `test_api_schema_submission_reports_errors_and_missing_service` | `'failed'` | engine API |
| `test_scheduler_shutdown_keeps_owner_until_active_work_exits` | `'failed'` | 调度器停机 |
| `test_workbench_and_cli_share_witnessed_continuous_run` | 输出被截断（需 `-vv`） | engine 一致性 |
| `test_missed_slots_rollback_overlap_and_restart_keep_one_job` | `'failed'` | 调度器槽位 |
| `test_market_holiday_catchup_restart_and_original_report` | `'failed'` | 调度器节假日补跑 |
| `test_write_invalidates_frame_cache` | ext 帧缓存未失效（列里出现 `ext_tags_*`） | ext 缓存 |
| `test_worker_and_service_share_sources_and_keep_market_root` | `ValueError: unknown strategy: sample_local` | 策略库缺样本策略 |

**归类结论**：3 条是 TSP 自身的前端/文档预算门禁，约 12 条集中在 engine jobs / 调度器
（子进程、锁、重启、恢复），2 条与 ext 缓存 / 策略库样本有关。
**没有一条落在本项目改动面内**（`git status backend/` 只有未跟踪的 `_diag_start.py`，
`git log -- backend/` 最近提交为 R28 基线）。

**仍未验证**：这 18 条没有逐条深挖到「为什么 engine jobs 在本机 fail」（可能与本机进程数、
锁文件残留、或并发跑测试有关）。因此它们作为基线存在，**不代表已确认无害**。

## 八、覆盖局限（未验证，不得写成通过）

- **18 个 `assertion` 根因的失败只做到「逐条列出 + 归类」**（见第七节），
  没有深挖到「为什么 engine jobs 在本机 fail」。因此它们是基线，**不代表已确认无害**。
- `pytest-asyncio` 缺失使 **259 块（约 83%）的 async 用例根本没有被执行**。
  也就是说 TSP 的 async 路径（AI provider、ext 拉取、engine jobs 等）
  在本机**处于未验证状态**，不是「通过」。这是当前最大的一块未验证面。
- ⑦b 默认不跑，所以**默认闸门仍然不覆盖 TSP 核心**；只有显式 `HB_BACKEND_TESTS=1`
  时才覆盖。这是刻意的取舍（15 分钟耗时），必须在报告里如实标注。
- 基线是**本机环境**的基线。换机器（尤其装了 `pytest-asyncio`）后基线必须重刷，
  否则会出现大量「本轮转好」而判据仍 PASS 的假象（判据逻辑允许转好，但读者会误判）。
