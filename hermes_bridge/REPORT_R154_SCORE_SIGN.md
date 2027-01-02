# REPORT_R154 —— 排序方向取反（-score）

> 预注册 `PREREG_R154_SCORE_SIGN.md` ｜ 脚本 `scripts/r154_score_sign.py`
> 产物 `out/_score_icw_w20_neg.npy`、`out/r154_score_sign.json`

## 结果

| 候选 | IS CAGR / Calmar | OOS CAGR / Calmar | OOS MDD |
|---|---:|---:|---:|
| C00 基线（买高分） | 2.57% / 0.20 | 7.93% / **1.33** | −6.02% |
| R154 取反（买低分） | 2.33% / 0.19 | 1.20% / **0.26** | −4.61% |

**判定**：OOS Calmar 0.26 < 1.33 → **未过门槛 → 路径级失败**；**不改变 R86 上限推导**。

## 读法

- **方向正确**：买高分（7.93%/1.33）远好于买低分（1.20%/0.26）→ 分数**只在头部有效**，不是全截面线性
- 与 R131/R132 的发现一致：「IC 来自中/下段，上尾可交易性弱」——但**方向不是反的**（取反更差）
- 不改变 R86 上限推导

## 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python scripts/r154_score_sign.py
```
