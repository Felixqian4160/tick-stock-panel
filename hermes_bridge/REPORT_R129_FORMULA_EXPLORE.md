# REPORT_R129 —— 公式组合探索 批次 2

> 预注册 `PREREG_FORMULA_EXPLORATION.md`（§8 批次登记）｜ 脚本同 R128（新增 `--seed`/`--out`/`--in`）
> 产物 `out/r129_formula_explore.json`、`out/r129_formula_harness.json`

## 配置

- 种子 **20270102**｜生成数 200｜运算符集合/复杂度上限/阈值 与批次 1 相同（预注册不变）

## 结果

| 阶段 | 数量 |
|---|---:|
| 生成（AST 去重后） | **200**（尝试被 AST 去重 7） |
| IC 序列重复（>0.95） | 0 |
| 过三窗口 IC 门槛 | **22**（11.0%） |
| BH-FDR 拒绝（q=0.10, n=154） | 18 |
| **过 harness** | **0**（最高 OOS Calmar **0.61**，中位 −0.02，0/22 超基线 1.33） |
| 接受 | **0** |

披露：生成 200 / 过 IC 22 / 过 harness 0 / 过多重比较 0 / 接受 0 / 累计假阳性期望 10.0（本批）。
季度预算累计已用 **400** / 2500。

**路径级失败**（批次 2）；**不改变 R86 上限推导**（Calmar ≤0.61 未进高 Calmar 区间）。

## 复现

```bash
../backend/.venv/bin/python scripts/r128_formula_explore.py --n 200 --seed 20270102 --out r129_formula_explore.json
../backend/.venv/bin/python scripts/r128_formula_harness.py --in r129_formula_explore.json --out r129_formula_harness.json
```
