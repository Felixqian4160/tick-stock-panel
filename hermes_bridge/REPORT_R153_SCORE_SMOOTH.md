# REPORT_R153 —— 打分平滑（5 日滚动均值）

> 预注册 `PREREG_R153_SCORE_SMOOTH.md` ｜ 脚本 `scripts/r153_score_smooth.py`
> 产物 `out/_score_icw_w20_sm5.npy`、`out/r153_score_smooth.json`

## 结果

| 候选 | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---:|---:|---:|
| C00 基线 | 2.57% / 0.20 | 7.93% / **1.33** | −6.02% |
| R153 sm5（5 日滚动均值） | 2.65% / 0.21 | 7.27% / **1.23** | −5.93% |

**判定**：OOS Calmar 1.23 < 1.33 → **未过门槛 → 路径级失败**（只 MDD 微好 0.09pp）；**不改变 R86 上限推导**。

## 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r153_score_smooth.py
```
