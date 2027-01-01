# REPORT_R133 —— v2 门槛（IC + 上尾超额）回溯筛选结果

> 预注册 `PREREG_FORMULA_EXPLORATION_v2.md` ｜ 数据 `out/r132_top_excess_scan.json`、`out/r13{0,1}_formula_harness.json`

## 结果（回溯筛选，不耗新预算）

| 阶段 | 数量 |
|---|---:|
| 三批生成（R128/R129/R130） | 600 |
| 过 v1 IC 门槛 | 63 |
| **再过硬性新判据（excess>0 且 t>2）** | **2** |
| 过 harness（OOS Calmar > 1.33 且 MDD 不劣于 −6.02%） | **0** |
| 接受 | **0** |

两条新判据入选公式的 harness 结果：

| AST | OOS CAGR | OOS Calmar | OOS MDD |
|---|---:|---:|---:|
| `ts_mean(((open - prev_close) / (ma10 / turnover_rate)),60)` | 8.61% | **0.83** | −10.46% |
| `abs((ts_mean(turnover_rate,60) / ts_std(turnover_rate,60)))` | 0.76% | **0.22** | −3.49% |

**结论**：即使加了「上尾超额」门槛，这 2 条仍在 harness 上未过（0.83 / 0.22 < 1.33）→
**公式组合空间（现有 16 字段 × 运算符集合）在该 harness 下无 alpha**，与 R128–R130 三批一致。

- 不改变 R86 上限推导（Calmar ≤ 0.83）
- 季度搜索预算 **600 / 2500**（回溯筛选不耗预算）
- 本轮**无新接受公式** → 第 22 项披露：生成 600（累计）/ 过 IC 63 / 过 v2 2 / 过 harness 0 / 接受 0

## 下一步选项

1. **停该路径**（三批 600 + v2 门槛 0 过 harness）→ 转回 `FAILED_PATHS.md` 记录；等 K① 边界裁定
2. 换输入字段集（预注册）→ 需新预注册且消耗预算
