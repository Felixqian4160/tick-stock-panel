# REPORT_R149 —— IC 时序加权：等权平均 vs 指数衰减（半衰期 20）

> 预注册 `PREREG_R149_EXP_DECAY_IC.md` ｜ 脚本 `scripts/r149_score_expdecay.py`、`scripts/r149_eval.py`
> 产物 `out/_score_icw_w20_hl20.npy`、`out/r149_exp_decay_ic.json`

## 1. 假设（单变量）

`build_score.py` 的 trailing |IC| 是 L=120 天**等权平均**；H1：改成**指数衰减加权**（hl=20 天），窗口仍 L=120。

## 2. 结果

| 候选 | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---:|---:|---:|
| C00 基线（等权） | 2.57% / 0.20 | 7.93% / **1.33** | −6.02% |
| R149 hl20（指数衰减） | 2.44% / 0.18 | 7.35% / **1.10** | −6.66% |

**判定**：OOS Calmar 1.10 < 1.33 → **未过门槛 → 路径级失败**；**不改变 R86 上限推导**。

## 3. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r149_score_expdecay.py --window 20 --k 25 --l 120 --out _score_icw_w20_hl20.npy
../backend/.venv/bin/python scripts/r149_eval.py
```
