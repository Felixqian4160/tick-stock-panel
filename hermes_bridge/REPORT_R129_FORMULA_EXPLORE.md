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

## 同路径 2 次失败 → 检查清单（§5.3「同路径失败 2 次写检查清单」）

批次 1（R128）+ 批次 2（R129）均：IC 门槛通过率 9%/11% → **harness 0**（最高 Calmar 0.83 / 0.61）。
检查清单（下批跑前逐条核）：

1. **IC 门槛不是充分条件**：两批过 IC 的 40 条公式（18+22）在 C00 harness（m=50、hold=20、双闸门、成本 0.0014）上全部为负
   → 与 `FAILED_PATHS.md` 的既有结论一致（因子层 IC ≠ 策略层有效）。
2. **打分方向**：score = `cs_rank(公式值)`（0..1），与 IC 正方向一致；已核对（正 IC + 高值 = 选中）——不是方向搞反。
3. **harness 是瓶颈**：是否换 harness 口径（如只做收益比较不做仓位）**不改**（预注册禁止临场改判据）。
4. **下一步**：换种子继续（批次 3），不改运算符集合/复杂度上限；若批次 3 仍 0 过 → 在检查清单里记「公式组合空间在该 harness 下无 alpha」并考虑停路径。
