# R73 — ㉖ 每日同步：两条失败分支的隔离演练（2026-12-29）

㉖ 的 gap 此前是：只演练过「fetch 成功 + 契约测试 rc=0」的正常路径。本轮补上两条失败分支。

| 场景 | 做法 | 结果 |
|---|---|---|
| A fetch 失败 | 临时 git 仓库 `out/r73_probe_repo`（origin 指向不存在的路径）→ `r48_daily_sync.py --repo … --no-contract` | `fetch_ok=false`，`decision_reason` 以「fetch 失败，未做变更评估」开头，`decision` 仍为 `not_merged` |
| B 契约测试失败 | `--offline --contract-cmd "<python> -c 'import sys; sys.exit(1)'"`（R73 给 r48 加的可测参数，默认行为不变） | `contract_test.rc = 1` 如实记录（不静默成通过） |
| C 对照 | `--offline`（默认契约命令：pytest tests -q） | `contract_test.rc = 0`（1627 passed, 4 skipped） |

- 产物：`out/r73_sync_branches.json`；各场景记录在 `out/r73_case_{a_fetch_fail,b_contract_fail,c_control}/`
- 脚本：`scripts/r73_sync_branches_drill.py --run`
- 回归测试：`tests/test_r73_sync_branches.py`（4 条）
- 改动：`scripts/r48_daily_sync.py` 加 `--contract-cmd` / `--contract-timeout`（可测参数，默认不变）
- 判据 ㉖：新增文字「R73 失败分支 PASS（fetch 失败 → fetch_ok=false；契约失败 → rc!=0 如实记录；对照 rc=0）」
- 仍 PASS_WITH_GAPS：这是按判据设计（㉖ 不会升到 PASS），剩余未验证项为「契约测试真失败时的适配/回退决策链」（只验了记录，未验后续动作）
