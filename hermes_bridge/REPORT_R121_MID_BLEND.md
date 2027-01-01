# R121 —— 中位因子 × 基线复合分混合

> 预注册 `PREREG_R121_MID_BLEND.md` ｜ 脚本 `scripts/r121_mid_blend.py` ｜ 产物 `out/r121_mid_blend.json`

## 结果（C00 harness，5 offset 均值）

| 候选 | IS 2020-24 CAGR / Calmar | OOS 2025-26 CAGR / Calmar | OOS MDD |
|---|---|---|---|
| C00 基线 | 2.57% / 0.20 | 7.93% / 1.33 | −6.02% |
| H1 base 0.5 + mid 0.5 | −2.98% / −0.11 | 8.71% / 1.09 | −7.98% |
| H2 base 0.7 + mid 0.3 | −2.69% / −0.10 | 8.61% / 1.08 | −7.93% |

- 混合后 **OOS CAGR 略升**（8.71% / 8.61% vs 7.93%）但 **Calmar 更差**（1.09 / 1.08 < 1.33），MDD 也劣化（−7.98%）
- **IS 年化为负**（−2.98% / −2.69%）→ 预注册门槛未过 → **路径级失败**，不入面板

## 判定

未通过（OOS Calmar > 1.33 且 MDD 不劣于 −6.02% 的门槛）。

**不改变 R86 上限推导**（Calmar ≤1.09 未进入高 Calmar 候选区间）。
这是 mid 因子（R117 单因子 1.08）后的第二次失败 —— 该方向按「同路径失败 2 次」规则**停路径**。

## 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r121_mid_blend.py
```
