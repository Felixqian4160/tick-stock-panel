# REPORT_R128 —— 公式组合探索 批次 1（§5.5）

> 预注册 `PREREG_FORMULA_EXPLORATION.md` ｜ 脚本 `scripts/r128_formula_explore.py`、`scripts/r128_formula_harness.py`
> 产物 `out/r128_formula_explore.json`、`out/r128_formula_harness.json`

## 0. 背景

用户 2026-12-30 裁定 **不采购新数据** → 转入 §5.5 **公式组合空间**（现有字段 × 运算符组合 × 随机生成）。
GAP-D19 已按裁定改写为「现有字段的直接单因子已探索完；转入公式组合空间」。

## 1. 批次 1 配置（预注册）

- 运算符集合：算术 + 一元(log/sqrt/square/abs/sign) + 差分/变化率/二阶差分 + ts_mean/std/rank(w∈{5,10,20,60}) + cs_rank
- 复杂度：≤5 运算符、≤3 层嵌套、≤4 输入字段；输入字段 16 个（预注册清单）
- 种子 20270101｜生成数 **200**（季度预算 2500，已用 200）

## 2. 结果

| 阶段 | 数量 |
|---|---:|
| 生成（AST 去重后） | **200** |
| AST 重复（尝试中被去重） | 10（尝试 210） |
| IC 序列重复（相关 >0.95） | 0 |
| 过三窗口 IC 门槛 | **18**（9.0%） |
| **过 harness 策略层** | **0** |
| 接受 | **0** |
| 累计假阳性期望（α=0.05 × 200） | 10.0 |

- BH-FDR（q=0.10，n=154 有 p 值的）→ 拒绝 **11** 条；**但 harness 全部为负**
- harness 最高 OOS Calmar **0.83**（`ts_mean(((open − prev_close)/(ma10/turnover_rate)),60)`），中位 0.00 → **0/18 超过基线 1.33**
- 结论：**路径级失败**（批次 1）；**不改变 R86 上限推导**（Calmar ≤0.83 未进高 Calmar 区间）

## 3. 披露（§11 第 22 项）

生成总数 **200**｜过 IC 门槛 **18**｜过 harness **0**｜过多重比较校正 **0**｜接受 **0**｜累计假阳性期望 **10.0**
预注册文档：`PREREG_FORMULA_EXPLORATION.md`｜公式库查重：AST 去重 10 条、IC 相关去重 0 条｜本轮无接受公式 AST。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r128_formula_explore.py --n 200
../backend/.venv/bin/python scripts/r128_formula_harness.py
```

## 5. 下一步（批次 2）

- 剩余季度预算 2300；下一批**换种子**并在预注册里登记（不得临场改运算符集合/复杂度上限）
- 批次 1 观察：18/200 过 IC 门槛但 harness 全负 → 与 `FAILED_PATHS.md` 的结论一致（因子层 IC ≠ 策略层有效）
