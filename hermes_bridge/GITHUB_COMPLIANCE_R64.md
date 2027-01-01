# GitHub 合规记录（R64，2026-12-28）

> 对应 goal 提示词「版本GitHub」段。本轮首次把分支推到 GitHub。

## 1. 远端拓扑

| remote | URL | 权限 | 用途 |
|---|---|---|---|
| origin | `https://gh-proxy.com/https://github.com/shy3130/tick-stock-panel.git` | **READ**（上游） | 只 fetch（每日同步检测） |
| fork | `https://github.com/Felixqian4160/tick-stock-panel.git` | admin（自己的 fork） | push 分支与 tag |

- 本轮新建 fork：`Felixqian4160/tick-stock-panel`（`isFork=true`，default branch `main`）。
- **未向上游 shy3130 开 PR**（用户 2026-12-28 明确选择：只推自己的 fork）。
- fork 的 `main` = 上游 main `da4588d3`（fork 创建时的上游基线，未改写）。

## 2. 推送内容

| ref | commit | 说明 |
|---|---|---|
| `fork/feature/r28-build-optimize` | head 以 `git ls-remote --heads fork` 为准（首次推送 86813748；本记录每提交一次 head 前移） | 本轮工作分支（领先 origin/main 106 commit） |
| `fork/main` | `da4588d3` | 上游基线（fork 自动创建，未 force push） |
| `fork/tags/baseline-r28-20261225` | `2192cdc4` | 基线 tag（本轮首次 push，未改写） |
| `fork/tags/v0.5.4` … `v0.5.0` | 已存在 | 上游 tag，原样带入，未改写 |

- `git push` 无 force；main 未被改写。
- 本地 `main`（`56a0b785`）落后 origin/main 6 个 commit → **未推**（避免把落后基线推上去）。
- 推送前 `git status --short` 为空（脏文件 0）。

## 3. 敏感文件与泄露扫描

- `git grep -E "sk-[A-Za-z0-9]{16,}"` → 0 命中。
- `git grep -E "\b[0-9a-f]{32,}\b"` → 4 命中，全部是文档里的推广链接 ref / run id / 测试用 coupon 常量，非密钥。
- 密钥文件（`data/user_data/` 下 0600）从未进入 git；CipherVault 守卫在本轮拦截了读取/复制，未绕过。
- fork 的 Actions 权限：`enabled=true`，`allowed_actions=all`。

## 4. CI / PR 状态

- **fork 内 PR #1**：`Felixqian4160/tick-stock-panel#1`（feature → fork main），**不向上游开 PR**。
- **CI 绿**：run `52351405752`（head `9aa11d91`）7/7；重写后 run `52391648414`（head `d91b5272`）6/7，macos-26 无 runner 被 cancelled（见 `REPORT_R65_R68_CI.md`）。
- **DCO 绿**：R69 filter-branch 给 114 个非 merge commit 补 `Signed-off-by`（树不变），head `589c96b1` → `d91b5272`，备份分支 `backup/r68-pre-signoff`。
- 上游：落后 origin/main 1 个 commit（`da4588d3`）。

## 5. 复现

```bash
git ls-remote --heads fork | head
git ls-remote --tags fork | tail
git rev-parse --short fork/feature/r28-build-optimize   # 推送后应为最新 commit
```

## R74c 裁定（2026-12-29）
**钱先生：「不需要用 action 只是做版本管理」** → GitHub Actions / CI 绿不再作为验收项（NA）。
- 之后 fork 侧 Actions 被平台禁用（`REPORT_R74_CI_ACTIONS_DISABLED.md`），不再追、不再作为缺口。
- 仍在用的 GitHub 能力：remote 备份 / 分支 / tag / PR 记录 / 提交历史。
- 通过 CI 得到过的证据（run `52351405752` 7/7 等）保留在历史记录里。
