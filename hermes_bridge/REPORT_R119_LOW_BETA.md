# R119 —— 低 beta（−uf_acad_r_beta）单因子 harness

> 预注册 `PREREG_R119_LOW_BETA.md` ｜ 脚本 `scripts/r119_low_beta.py` ｜ 产物 `out/r119_low_beta.json`

## 1. 为什么

`out/factor_eval_v1.parquet` 里 `uf_acad_r_beta` 三窗口 IC **全为负**：
train −0.040 / oos −0.035 / **holdout −0.143**（holdout 是全池 768 因子里的强值）。
→ 负号意味着「低 beta 更优」→ 取反后作为 score 试一次。
历史检查：R90–R118 的报告与 `out/*.json` 研究产物里 **没有任何 beta 研究**（只在字典/映射出现）→ 新方向。

## 2. 结果（C00 harness，5 offset 均值）

| 候选 | IS 2020-24 CAGR / Calmar | OOS 2025-26 CAGR / Calmar | OOS MDD |
|---|---|---|---|
| **C00 基线** | 2.57% / 0.20 | **7.93% / 1.33** | −6.02% |
| **H1 低 beta 单因子** | 1.66% / 0.24 | **−2.32% / −0.31** | −7.47% |

**判定（预注册门槛：OOS Calmar > 1.33 且 MDD 不劣于 −6.02% 且 IS Calmar > 0.20）→ 未通过**：
OOS 年化为负（−2.32%）、Calmar −0.31、MDD 也劣化。**路径级失败**，不入面板。

## 3. 读法

- 因子层 IC 为负（高 beta 更差）≠ 低 beta 组合能赚钱：holdout 的 IC 幅度（0.143）看着大，但**因子层 IC 正 ≠ 策略层有效**（这是第 5 次复现该结论）。
- **不改变 R86 上限推导**（Calmar −0.31 未进入高 Calmar 候选区间）。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r119_low_beta.py
```
