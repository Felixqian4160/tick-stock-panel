# REPORT_R152 —— 打分因子池扩容（248 → 539 = 440 uf_ + 99 mid_）

> 预注册 `PREREG_R152_FACTOR_POOL_EXPAND.md` ｜ 脚本 `scripts/r152_score_pool_expand.py`、`scripts/r152_eval.py`
> 产物 `out/_score_icw_fv440_mid99.npy`、`out/r152_pool_expand.json`

## 1. 假设（单变量：因子池）

`build_score.py` 只读 `panel_w20` 的 248 个 uf_（窗口变体）；
H1：扩到 `factor_values` 440 uf_ + `factor_values_mid` 99 mid_ = **539**，其余完全同 C00。

## 2. 结果

| 候选 | 因子数 | 覆盖 | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---:|---:|---:|---:|---:|
| C00 基线 | 248 | finite 0.0408 | 2.57% / 0.20 | 7.93% / **1.33** | −6.02% |
| **R152 池 539** | 539 | **0.1122**（IC 天数 1907） | **−3.54% / −0.11** | 7.06% / **1.28** | **−5.54%** |

**判定**：OOS Calmar 1.28 < 1.33 → **未过门槛 → 路径级失败**；**不改变 R86 上限推导**。

## 3. 读法

- 扩池把**覆盖**从 0.041 提到 0.112（IC 天数 1678→1907）——**变了**，但 harness **未改善**（1.28 vs 1.33，IS 转负）；
- 「因子池扩容能提升」这条直觉再次被否（与 memory 中「因子池扩展会稀释共识」一致）；
- **不改变 R86 上限推导**。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r152_score_pool_expand.py --window 20 --k 25 --l 120 --out _score_icw_fv440_mid99.npy
../backend/.venv/bin/python scripts/r152_eval.py
```
