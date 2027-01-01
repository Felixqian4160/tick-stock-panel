# REPORT_R144 —— 打分权重：`|IC|`（无符号）vs 带符号 IC

> 预注册 `PREREG_R144_SIGNED_IC.md` ｜ 脚本 `scripts/r144_score_signed.py`、`scripts/r144_eval.py`
> 产物 `out/_score_icw_w20_signed.npy`、`out/r144_score_signed.json`

## 1. 假设（单变量）

`build_score.py` L139 用 `absic = np.abs(np.nan_to_num(ic, nan=0.0))` → trailing 权重是 **|IC|（无符号）**，
负 IC 因子被正向加权。H1：改成**带符号 IC 权重**（选因子仍按 |trail|，分母 `sum(|w|)`）→ harness 表现变化？

## 2. 结果

| 项 | C00 基线（|IC|） | R144 signed |
|---|---:|---:|
| IS CAGR / Calmar | 2.57% / 0.20 | 2.30% / 0.19 |
| **OOS CAGR / Calmar** | **7.93% / 1.33** | **1.44% / 0.32** |
| OOS MDD | −6.02% | −4.85% |

**判定**：OOS Calmar 0.32 < 1.33 → **未过门槛 → 路径级失败**；**不改变 R86 上限推导**。

## 3. 读法

- 「带符号 IC 权重」在经验上被广泛推荐，但**在 C00 这套池/窗口/口径下反而更差**（1.33 → 0.32）——
  **因子层/理论层的直觉 ≠ 策略层有效**（又一次复现）。
- 无符号 |IC| 的「方向错误」在本数据里被别的机制（IC 加权本身+top-K 选择）抵消/掩盖，说明**该权重形式本身不是提升杠杆**。
- 不改变 R86 上限推导（0.32 未进高 Calmar 区间）。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r144_score_signed.py --window 20 --k 25 --l 120 --out _score_icw_w20_signed.npy
../backend/.venv/bin/python scripts/r144_eval.py
```
