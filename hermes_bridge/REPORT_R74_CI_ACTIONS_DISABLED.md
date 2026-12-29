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
