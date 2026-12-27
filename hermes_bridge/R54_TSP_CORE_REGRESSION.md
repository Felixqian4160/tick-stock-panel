# R54 — TSP 核心回归纳入判据（⑦b）

## 一、问题

判据 ⑦（核心功能未破坏）此前只跑 `hermes_bridge/tests`，**TSP 核心 `backend/tests` 一行未测**。
也就是说「不破坏核心功能」这条一直没有证据 —— 它只是被标成 PASS_WITH_GAPS 而已。
这是判据口径**宽于**验收标准（验收要求「核心功能正常」「单元测试通过」）。

## 二、难点：backend/tests 不能按「全绿」判

`backend/tests` 存在**上游既存失败**（与本项目改动无关）。若判据要求全绿 → 永远 FAIL；
若因为「反正是上游的」而不看 → 又回到无证据。
所以判定口径改为 **「不得出现基线之外的新失败」**。

## 三、做法

新增判据 `⑦b TSP 核心回归`（`scripts/r32_acceptance_check.py::c7b_backend_tests`）：

- 默认**不跑**（保持闸门轻量，且判据不因 15 分钟耗时而被跳过执行）
- `HB_BACKEND_TESTS=1` 时启用：实跑 `backend/tests`，解析 `FAILED` 行，
  判定 `当前 FAILED − 基线 FAILED − 已知偶发` 非空 → **FAIL**；否则 **PASS**
- 基线文件 `registry/backend_tests_baseline.json`（**放在被 git 跟踪的位置**，
  不放 `out/` —— `out/` 被 gitignore，基线落在那里等于判据依赖未跟踪文件）
- 基线由 `scripts/r53_backend_tests_baseline.py --from <pytest 输出> [--flaky-from <另一次输出>]` 生成，含：
  `failed_ids`（精确 node id，不是数量）、`root_cause_blocks`（根因分类）、
  `env`（backend/.venv 的 pytest / pytest-asyncio / polars 版本）、`known_flaky_ids`（已知偶发）

为什么用**精确 node id 集合**而不是数量：上游增删测试会让数量变化，数量相等不代表失败集相同。
为什么把 `env` 写进基线：换环境（尤其 pytest-asyncio 有无）会把环境差异读成代码回归。

## 四、当前基线（环境修复后，2026-12-27 第二次实跑）

```
summary : 31 failed, 5853 passed, 14 skipped, 1 xfailed in 844.22s (0:14:04)
failed  : 31 个唯一 node id / 25 个失败块
root_cause_blocks: {
  flaky_engine_jobs: 12,
  env_polars_version_drift: 7,
  repo_contract_gate: 3,
  assertion: 3
}
env.packages: {pytest: 9.2.0, pytest-asyncio: 1.5.0, polars: 1.44.2}
known_flaky_ids: 13 条（engine jobs / 调度器一族）
```

> 上一版基线（`315 failed / 5569 passed`，259 块根因 `env_missing_pytest_asyncio`）
> 属**环境缺口期口径**，已被本节数字取代，不再作为当前基线引用；
> 旧文件归档在 `.backups/backend_tests_baseline_pre_pytest_asyncio.json`。

## 五、环境缺口期 vs 修复后（数字自更正留痕）

| 时点 | failed | passed | 主要根因 |
|---|---|---|---|
| 缺 `pytest-asyncio` | **315** | 5569 | 259 块 async 用例直接报 `not natively supported`（根本没执行） |
| 装回 `pytest-asyncio==1.5.0` 后 | **31** | 5853 | flaky_engine_jobs 12 · polars 版本漂移 7 · repo 契约门禁 3 · 断言 3 |

**根因**：`backend/pyproject.toml` 的 `dev` extras 声明了 `pytest-asyncio>=0.23`，
且 `[tool.pytest.ini_options]` 设了 `asyncio_mode = "auto"`，
但 `backend/.venv` 同步时没带 dev extras（`uv.lock` 里其实锁了 1.5.0）→ 所有 `async def` 用例不可执行。
经用户明确授权（选项 A）按 `uv.lock` 锁定版本装入 `backend/.venv`（唯一一处破例，见 requirements.txt 注记），
**未升级/未触碰其它包**（`polars` 1.44.2、`pytest` 9.2.0、`pydantic` 2.14.4 均未变）。

修复后原本没执行的 async 用例真的跑起来了：failed **315 → 31**、passed **5569 → 5853**（+284）。

## 六、已知偶发：engine jobs / 调度器的 13 条

同一天、**backend 代码零改动**的两次运行结果不同：

- 基线运行：`test_engine_jobs.py`(11) + `test_engine_schedules.py`(1) + `test_engine_trading_schedules.py`(1) 共 13 条失败
- 另一次运行：这 13 条**全部通过**（`本轮转好=13 条`）

结论：这 13 条与本机负载/并发有关，**不是确定性缺陷**。
处理方式：写进基线的 `known_flaky_ids`，判据里**单列为「偶发，不判」**
（不计新增失败、也不算通过，报告里必须显示命中数）。
不这么做的话，判据会因负载抖动随机 FAIL —— 一个会乱跳的闸门等于没有闸门。
`known_flaky` 仅允许 engine jobs/调度器一族（`tests/test_r54_core_regression.py::test_G8` 锁死），
防止「把难修的失败偷偷塞进偶发集」。

## 七、剩余 31 条失败的构成（逐条列出，不笼统说「上游既存」）

| 根因 | 块数 | 说明 |
|---|---|---|
| `flaky_engine_jobs` | 12 | engine jobs / 调度器一族，偶发（见第六节） |
| `env_polars_version_drift` | 7 | `polars.exceptions.InvalidOperationError: arithmetic on dtypes str and dyn int`（上游代码对 str 列做 `fill_null(0) + 1`，当前 polars 1.44.2 拒绝） |
| `repo_contract_gate` | 3 | TSP 自身前端/文档预算门禁：`C1 AGENTS.md 2326B > 2000`、`C5 raw fetch()`、`C6 prose 76172B > 40000` |
| `assertion` | 3 | `test_cli_exit_code_is_a_usable_gate`（exit=1）、`test_write_invalidates_frame_cache`、`test_worker_and_service_share_sources_and_keep_market_root`（`ValueError: unknown strategy: sample_local`） |

**没有一条落在本项目改动面内**（`git status backend/` 只有未跟踪的 `_diag_start.py`，
`git log -- backend/` 最近提交为 R28 基线）。

## 八、复现命令

```bash
cd backend
TICK_HEAVY_MIN_AVAILABLE_BYTES=0 .venv/bin/python -m pytest tests -q -p no:cacheprovider \
  > /tmp/backend.txt 2>&1
cd ../hermes_bridge
../backend/.venv/bin/python scripts/r53_backend_tests_baseline.py --from /tmp/backend.txt \
  [--flaky-from /tmp/backend_other_run.txt]
HB_BACKEND_TESTS=1 ../backend/.venv/bin/python scripts/r32_acceptance_check.py
```

## 九、覆盖局限（未验证，不得写成通过）

- 剩余 31 条只做到「逐条归类」，**没有深挖到为什么它们在本机 fail**
  （engine jobs 偶发、polars 版本漂移、repo 契约门禁都是上游侧）。因此它们是基线，
  **不代表已确认无害**。
- ⑦b 默认不跑，所以**默认闸门仍然不覆盖 TSP 核心**；只有显式 `HB_BACKEND_TESTS=1`
  时才覆盖。这是刻意的取舍（14 分钟耗时），必须在报告里如实标注。
- 基线是**本机环境**的基线。换机器/重建 venv 后必须重刷，否则会出现
  「本轮转好/转差」被误读为代码回归（判据已把 env 写进基线便于识别陈旧）。
- `env_polars_version_drift` 的 7 条是**上游代码 × 当前 polars 版本**的行为差异，
  未判定是「上游 bug」还是「polars 破坏性变更」；未修。
