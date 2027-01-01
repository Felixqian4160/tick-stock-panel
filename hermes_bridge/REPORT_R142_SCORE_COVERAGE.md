# REPORT_R142 —— 打分覆盖稀疏：放宽「全部因子非空」（新路径，单变量）

> 预注册 `PREREG_R142_SCORE_COVERAGE.md` ｜ 脚本 `scripts/r142_score_coverage.py`、`scripts/r142_eval.py`
> 产物 `out/_score_icw_w20_cov50.npy`、`out/r142_score_coverage.json`

## 0. 背景

R131 发现：C00 基线分 `_score_icw_w20.npy` 每日有效值**中位 43 只**（min 0 / max 149；271/1927 天为 0）
→ harness 的 top-50 实为「把候选全买」。`build_score.py` 里两个约束：
`--universe 150`（最小市值 150 只）+ `good = … & ~np.isnan(arr).all(axis=1)`（**全部因子非空**）。

## 1. 假设（单变量）

H1：把「全部因子非空」放宽为「**≥50% 因子非空**」→ 候选池扩大 → harness 表现变化？

## 2. 结果

| 项 | 基线 | R142 cov50 |
|---|---:|---:|
| 每日有效值（中位） | 43 | **44** |
| max / 零值天数 | 149 / 271 | 149 / 251 |
| IS CAGR / Calmar | 2.57% / 0.20 | 2.50% / 0.19 |
| **OOS CAGR / Calmar** | **7.93% / 1.33** | **7.83% / 1.31** |
| OOS MDD | −6.02% | −6.02% |

**判定**：OOS Calmar 1.31 < 1.33 → **未过门槛 → 路径级失败**；**不改变 R86 上限推导**。

## 3. 关键发现（比结论更有用）

**「全部因子非空」不是瓶颈**：放宽后覆盖 43 → 44（几乎不变）。
→ 真正的瓶颈是 **`--universe 150`（最小市值阈值）+ 813 池交集**（实测池内 37~127 只/日）。
→ 该约束 R5 已试过 u300 / u500（IS 否决）→ 记入 `FAILED_PATHS.md`。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r142_score_coverage.py --window 20 --k 25 --l 120 --out _score_icw_w20_cov50.npy
../backend/.venv/bin/python scripts/r142_eval.py
```
