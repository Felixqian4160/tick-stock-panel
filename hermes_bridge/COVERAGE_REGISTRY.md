# 条款覆盖登记（验收包第 20 项）

> 用户裁定优先于 goal 文本。本文件逐条登记：裁定覆盖了哪些条款、哪些继续执行、替代门禁是什么、PR 合并门禁是什么。

## Ruling 1 — 2026-12-29 钱先生：「不需要用 action 只是做版本管理」
| 项 | 内容 |
|---|---|
| 覆盖条款 | goal【版本(GitHub)】中「PR需CI绿」「CI：Actions跑判据+测试+lint 不达标即红 CI 失败不得合并 CI 日志作验收证据链」；【报告规则】GitHub合规「PR含变更证据验收结果且CI绿」；【验证】版本管理合规中的 CI 绿项 |
| 继续执行 | GitHub 作为版本权威：main 保护 / 禁 force push main / 一个可验证变更一个 PR / 变更适配走 PR / tag 已发布不改写 / 敏感文件不入库 / 产物随 PR 入库 / 关键 commit 已 push / 脏文件披露 / PR #1 记录 |
| 替代门禁 | **本地门禁**：`hermes_bridge/bin/verify`（210 PASS / 0 FAIL / exit 0）+ `pytest tests`（1637 passed / 6 skipped）+ `ruff check --config backend/pyproject.toml scripts bridge tests`（All checks passed） |
| PR 合并门禁 | ① 本地 verify 全绿 ② 主代理/Pro 验收（判据四档、不变量、口径） ③ PR 描述含变更/证据/关联 commit；**无 CI** |
| 背景证据 | fork 侧 GitHub Actions 被平台禁用（dispatch 返回 422 `Actions has been disabled for this repository`；见 REPORT_R74_CI_ACTIONS_DISABLED.md），历史最好 6/7（macos-26 无 runner） |
| 历史记录 | 已通过的 CI run（run 52351405752 7/7）保留为历史证据，不再追；已删探针 ping.yml、还原 ci.yml |

## 判定口径
- 相关判据项（32 项 acceptance）不含 CI 门禁，未受影响：**PASS 24 / PASS_WITH_GAPS 8 / PARTIAL 0 / FAIL 0**
- 「GitHub 合规」项对外表述时必须写明「CI 已按用户裁定 NA」，不得宣称 CI 绿
