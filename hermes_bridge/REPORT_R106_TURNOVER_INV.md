# R106 —— 低换手因子（−turnover_rate_f）C00 harness 验证：无 alpha

> 预注册 `PREREG_R106_TURNOVER_INV.md` ｜ 脚本 `scripts/r106_turnover_f_inv.py`
> 产物 `out/r106_turnover_f_inv.json` ｜ 口径同 r29_candidates 的 C00

## 1. 结果（5 offset 均值）

| 候选 | IS 2020-24 CAGR / Calmar | OOS 2025-26 CAGR / Calmar | OOS MDD |
|---|---|---|---|
| **C00 基线** | 2.57% / 0.20 | **7.93% / 1.33** | −6.02% |
| F1 `−turnover_rate_f` 单因子 | −0.61% / −0.07 | −1.75% / −0.29 | −6.06% |
| F2 基线 0.5 + F1 0.5 | −0.79% / −0.08 | −1.54% / −0.27 | −5.63% |

## 2. 判定（预注册：OOS Calmar > 1.33 且 MDD 不劣于 −6.02%）

- **未通过** → 不入面板，记路径级失败。
- 与 R94（财务因子）同结论：**因子层 IC 正 ≠ 策略层有效**。
- 诚实披露：符号是看到 R105 后才定的（post-hoc），本轮重点在策略层验证——结果仍为负。

## 3. 未做

未写面板、未改 registry；未跑其他候选。
