# PREREG R77d —— 单一基线统一（消除 ㉚ 混用口径）

- 编号：R77d ｜ 日期：2026-12-30 ｜ 轮次：R77
- 状态：**预注册（执行前写）**；执行脚本 `scripts/r77d_unify_baseline.py`

## 1. 要解决的问题

`out/r52_search_log.json` 的 `global_correction` 的 p 值来自**两种基线**：
- R44/R45 用 `vs_C20_oos_p`（预注册 primary_criterion = vs C20，覆盖 30/120）
- 其余轮用 `vs_base_oos_p`（覆盖 120/120）

→ 判据 ㉚ 长期 `PASS_WITH_GAPS`（混用口径）。要求：明确**是否计划统一基线口径**，并给出两口径差异对结论的影响。

## 2. 本轮裁定（预注册）

1. **统一基线 = C00（vs_base）**，因为它覆盖 120/120；vs_C20 只覆盖 30/120，不能做全局基线。
2. **新主判据（R77d 起）**：对既有 12 轮 120 条候选的 `p_value_vs_base` 做一次 **Benjamini-Hochberg FDR，q=0.10**。
3. **不改任何东西**：不新增候选、不改观察期 OOS 区间、不改候选定义、不重算收益 → 这是**同一批 120 条**的口径统一，不是新搜索。
4. **vs_C20 口径保留为次要**（30/120 覆盖，8 拒绝），不进主判据。
5. **旧混用口径记录完整保留**（`global_correction.historical_mixed_record`），不覆盖、不删除。

## 3. 已知信息（诚实披露）

- 该 log 里已有一个 `sensitivity_all_vs_base` 块：n_with_p_value=120、**n_reject=0**。
- 因此本轮统一后的结论**已知为 0 拒绝**——比旧混用口径（10 拒绝）**更保守**。
- 这条预注册不因此改变判据；它只是把「两口径同时报」变成「口径唯一 + 旧口径留档」。
- 结论影响：统一后**没有任何单条候选在全局 BH 下显著**；R44/R45 的 vs_C20 8 条拒绝属「对 C20 基线的显著」而非「全局显著」→ 10× 推定结论不变（0 命中）。

## 4. 验收

- 判据 ㉚ 的改判条件：`global_correction.unified_baseline_primary` 存在、`prereg=="R77d"`、`n_with_p_value==120`、含 `n_reject`。
- 两口径必须同时出现在 detail 与报告里（混用旧口径 10 拒绝 + 统一新口径 0 拒绝）。
- 回归测试：`tests/test_r77d_baseline_unify.py`（BH 计算 + 证据块 + 旧记录保留）。
