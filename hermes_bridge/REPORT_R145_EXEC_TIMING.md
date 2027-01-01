> ⚠ **已被 R145b 安慰剂检验否证**：shift0/shift2 同样改善（1.37 / 1.55，shift2 还更高）→ 改善与「T+1 开盘」无关，是 open 收益序列的度量差异 → **不作为候选采纳**。见 `REPORT_R145b_PLACEBO.md`。

# REPORT_R145 —— 执行口径：T 日收盘成交 vs T+1 日开盘成交

> 预注册 `PREREG_R145_EXEC_TIMING.md` ｜ 脚本 `scripts/r145_exec_open.py`
> 产物 `out/_cache_ret_open.npy`、`out/r145_exec_open.json`

## 1. 假设（单变量：执行价）

C00 harness 的 `_cache_ret.npy` 是 close-to-close，score[t] 用 t 日收盘数据 → 等价于「t 日收盘成交」。
H1：换成 open-to-open（x'[t] = or[t+1]，or[t]=open[t]/open[t−1]−1）→ 等价「t 日收盘出信号、t+1 开盘成交、持有 20 日」。
其余全部不变（score=`_score_icw_w20.npy`、invvol、m_pos=50、hold=20、5 offset、双闸门、成本 0.0014）。

## 2. 结果

| 候选 | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---:|---:|---:|
| C00（T 日收盘成交） | 2.57% / 0.20 | 7.93% / **1.33** | −6.02% |
| **R145（T+1 日开盘成交）** | 2.90% / 0.23 | **8.15% / 1.46** | **−5.65%** |

**判定**：OOS Calmar 1.46 > 1.33 且 MDD −5.65% 不劣于 −6.02% → **过预注册门槛**（IS 同向改善 2.57%→2.90%）。

## 3. 读法（诚实）

- 改善幅度小（Calmar +0.13 / CAGR +0.22pp / MDD −0.37pp）→ 属**口径敏感性**而非新 alpha；
  **不改变 R86 上限推导**（1.46 远低于 13.297）。
- 含义：**「收盘价成交」是乐观假设**；改 T+1 开盘后策略仍成立（且略好），说明 edge 不是「同日收盘」假象。
- 单一 trial（未做多重比较校正；BH 需 n≥2）。

## 4. 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r145_exec_open.py
```
