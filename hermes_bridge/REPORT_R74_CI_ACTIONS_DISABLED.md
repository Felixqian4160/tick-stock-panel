# R74 — fork 侧 GitHub Actions 被禁用（2026-12-29）

## 现象
- `1208bb7a`（00:16:03Z）的 CI run 在 00:16:51Z 被取消（4 个 job 同时 cancelled，无更新 run 触发同名 concurrency 组）。
- `gh run rerun` 后 status=queued、jobs=0，10+ 分钟无 job 创建。
- 新 push（`d43cb9eb`、`4def9a34`）更新 PR head，但对应 sha 的 workflow run 数 = 0（事件未派发）。

## 根因证据
用 `workflow_dispatch` 直接触发，返回：

    HTTP 422: Actions has been disabled for this repository.
    (api.github.com/repos/Felixqian4160/tick-stock-panel/actions/workflows/471766058/dispatches)

- `GET /repos/…/actions/permissions` 仍报 `{"enabled":true,"allowed_actions":"all"}`，workflow 状态 CI/DCO = active → 设置面显示正常，平台面已禁用。
- `PUT /repos/…/actions/permissions` 重设为 enabled=true 后，dispatch 仍 422（无效）。
- GitHub status = All Systems Operational，unresolved incidents = 0；上游 shy3130 的同 workflow macos-26 job success。
- 仓库 archived=false，disabled=false；fork 公开可见。
- 结论：GitHub 平台侧对该 fork 禁用了 Actions（设置接口读到的仍是启用）。不是代码/工作流语法/权限问题。

## 本轮改动
- `.github/workflows/ci.yml` 增加 `workflow_dispatch:`（备用入口；需在默认分支存在才可 dispatch，PR 合并后生效）。
- 空提交 `d43cb9eb`、`4def9a34`（含 ci.yml 改动）已推 fork。

## 影响
- PR #1 的 CI 无法触发/变绿 —— GitHub 合规项「CI 绿」暂时无法满足（历史最好为 6/7，仅 macos-26 无 runner）。
- 本地证据不变：`bin/verify` 210 PASS / 0 FAIL、`hermes_bridge` 1631 passed / 4 skipped、验收 23 PASS / 8 PASS_WITH_GAPS。

## 需要人工
1. 打开 https://github.com/Felixqian4160/tick-stock-panel/actions 看是否有 fork 启用横幅（"I understand my workflows, go ahead and enable them"），点确认。
2. 或 GitHub Settings → Actions → 确认允许；再看 Billing（macOS 配额）。
3. 若均正常，联系 GitHub Support 询问 Actions disabled 原因。

## R74b 追加（2026-12-29 01:2x UTC）
- 代理验证（127.0.0.1:7897）：`actions/permissions` 仍 enabled=true；dispatch 仍 422 → **不是本地网络问题**。
- Actions 页面（经代理匿名取）能打开，显示历史 34 个 run，无「fork 工作流被禁用」横幅（匿名态可能看不到）。
- `PUT /repos/.../actions/workflows/471766058/enable` 成功，dispatch 仍 422。
- 新增 `ping.yml`（`on: push` 任意分支 + workflow_dispatch），推 `3638a218` 后该 sha 的 run 数 = 0 → **push 事件同样不派发**。
- 社区讨论（2026-12）同类报告：#215248 / #209968 / #211685 / #214132 一致结论三种可能：
  ① fork 级 "Workflows on this fork have been disabled" 横幅（需登录后点确认）；
  ② 账号级限制/账单（Free 账户 Actions 分钟用尽/支付失败）；
  ③ GitHub 平台侧误判（无自助修复，需 Support ticket）。
- 这是 GitHub 侧限制，仓库设置 API 改不回来。

## 需要用户做（按顺序）
1. 登录 GitHub 打开 https://github.com/Felixqian4160/tick-stock-panel/actions → 看有无 "Workflows on this fork have been disabled" 横幅 → 点 "I understand my workflows, go ahead and enable them"。
2. Settings → Actions → 确认允许；Settings → Billing and plans → 看 Actions 用量/限额/支付。
3. 仍不行 → 联系 GitHub Support（Account/Repository restriction 类目），附 422 原文、时间（2026-12-29T00:16:51Z 起）、仓库名。

## 裁定（2026-12-29 钱先生）
**「不需要用 action 只是做版本管理」** —— GitHub 只作版本管理（remote / 分支 / tag / PR 记录），不把 GitHub Actions / CI 绿作为验收项。

- 处置：删除探针 `ping.yml`；恢复 `.github/workflows/ci.yml` 为上游原样（去掉临时加的 `workflow_dispatch`）。
- 验收口径变化：GitHub 合规项里的「PR 需 CI 绿」→ **已裁定不做（NA）**；不影响任何本地判据（`bin/verify` 210 PASS / 0 FAIL、`hermes_bridge` 1631 passed、31 项判据 23 PASS / 8 PASS_WITH_GAPS）。
- 历史 CI 记录（6/7，仅 macos-26 cancelled）保留为证据，不再追。若以后要恢复 Actions：见上方「需要用户做」三步。
