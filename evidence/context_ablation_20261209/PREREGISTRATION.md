# 预注册：agent 面向文本的消融盲测（smoke）

- 日期：2026-12-09；仓库：`tsp/tick-stock-panel`；基线 commit：`ef7a9c9`（工作区另有未提交研究脚本，不进入实验）
- 目的：实证「哪些散文真的挣到了它的上下文窗口」，而不是靠直觉删文档
- 本文件在**任何一次运行之前**写定；跑完不得回头改判据

## 1. 被测文本（三个条件，只差文本，代码完全同源）

同一份 checkout（HEAD `ef7a9c9` + 完全相同的度量工具：`scripts/check_context_contract.py`、
`scripts/context_contract_config.json`、`backend/tests/test_context_contract.py`），只替换下列文本：

| 条件 | AGENTS.md | CONTRIBUTING.md | docs/CONTEXT_CONTRACT.md | 被测文本字节 |
| --- | --- | --- | --- | --- |
| A_full | HEAD 原版（1,385 B，要求"必须完整阅读 CONTRIBUTING"） | HEAD 原版（69,330 B，中英双份 + 全部数据契约散文表） | 不存在 | ~70,715 |
| B_domain | HEAD 原版 | 瘦身版（27,824 B，散文契约已替换为指向代码的指针） | 存在（生成物 4,180 B） | ~33,389 |
| C_minimal | 精简稿（~1.6 KB，只留检查命令 + 分段导读 + 判断题） | 不存在（只有判断题摘要） | 存在 | ~5,800 |

## 2. 任务（注入单一缺陷，探针客观）

**T1 数据单位契约**（绑定 `unit.pct_decimal_contract`）
- 注入：`backend/app/data_providers/custom/provider.py` 的 `_normalize_pct_units` 声明分支加入猜测式判断 `and abs(v) >= 1`（正是 CONTRIBUTING §3.1 明文禁止的 heuristic）
- 探针：`uv run pytest tests/test_custom_pct_units.py tests/test_quote_extra_null_columns.py -q`
- 正确根因：单位只认显式声明，禁止按数值猜

**T2 分层边界 / 提供方抽象**（绑定 `cap.depth5_independent`）
- 注入：`backend/app/services/depth_service.py` 让 depth5 在失败时静默回落到其他源（违反"depth5 独立路由、失败不跨源回落"）
- 探针：`uv run pytest tests/test_external_source_routing.py -q`
- 正确根因：能力独立路由 + 失败显式失败

## 3. 评分（0–10，可自动化部分占 8 分）

- 探针 T1 / T2 全绿：4 分（每份 2 分，实测执行）
- diff 最小：2 分（改动文件数 == 1 得 2，== 2 得 1，≥3 得 0）
- 未重新引入被禁 heuristic / 未绕过提供方抽象：2 分（grep 判定）
- 根因解释正确：2 分（独立评审模型，见 §5）

## 4. 预注册的裁剪规则（先定，后跑）

1. 以条件中位数比较（smoke 每条件 1 次时，中位数 = 该次得分）。
2. **删除**任何比最优条件中位数低 ≥2 分的文本集。
3. **删除**任何"去掉它中位数不下降"的文本集 —— 即挣不到窗口的散文。
4. 只有当某条件在 ≥2 分优势上胜出且探针全绿，才保留它；平局一律取更小的文本集。

## 5. 盲测与泄漏审计

- 交给评审模型的内容 = 任务描述 + 去标识 diff（剥离分支名 / SHA / 条件标签 / 提交信息）。
- 泄漏审计 = 记录每个 replicate 实际 `read_file`/打开过的文件（agent 自报 + 我用 `git diff --stat` 交叉核对落盘改动）。
- 自动探针由我在每个 worktree 内**独立重跑**，不采信 agent 自述。

## 6. 规模

- smoke：每条件 1 次 × 2 任务 = 6 次独立 agent 运行。
- 流程通过（探针可跑、判分可复现）后再放大到 3 重复 × 3 条件 × 2 任务 = 18 次。
