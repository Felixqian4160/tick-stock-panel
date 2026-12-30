# R89 —— 涨停板情绪指标（regime_history）：相关弱，做闸门也没用

> 预注册 `PREREG_R89_SENTIMENT_REGIME.md` ｜ 脚本 `scripts/r89_sentiment_regime.py`、`scripts/r89b_sentiment_gate.py`
> 产物 `out/r89_sentiment_regime.json`、`out/r89b_sentiment_gate.json`

## 1. 相关检验（regime_history 31 列 vs 未来 20 日全市场收益，n=1453）

| 列 | corr20 IS | corr20 OOS | p(IS) | BH |
|---|---:|---:|---:|---|
| `limit_down` | +0.115 | +0.048 | 0.0003 | ✓ |
| `max_consecutive` | +0.110 | +0.008 | 0.0006 | ✓ |
| `avg_turnover` | **−0.100** | **−0.053** | 0.0018 | ✓ |
| `total_amount` | **−0.095** | **−0.061** | 0.0031 | ✓ |
| `strong_down_pct` | +0.085 | +0.044 | 0.0081 | ✓ |
| `speculation_score` | +0.075 | +0.002 | 0.0197 | ✓ |
| `ge5_count` | +0.063 | −0.003 | 0.0493 | ✗ |

**BH 拒绝 6 列**；但按预注册「IS/OOS 同号且两边 |corr| ≥ 0.05」只有 **`avg_turnover`、`total_amount`** 过线
（其余 OOS 掉到 0.00–0.048）。两列都是**市场成交热度**，负相关（成交越热 → 未来 20 日收益越低）。

## 2. 探索性闸门（r89b，**非预注册**）

把 `total_amount` / `avg_turnover` 做 exposure 闸门（高 → 0.3 或 0），单 offset：

| 闸门 | IS Calmar | OOS Calmar | OOS MDD |
|---|---:|---:|---:|
| **C00 基线（breadth/mom60 双闸门）** | 0.19 | **1.561** | −0.056 |
| total_amount（高→0.3） | 0.18 | 0.75 | −0.081 |
| avg_turnover（高→0.3） | 0.21 | 0.92 | −0.081 |
| total_amount（高→0 全退） | −0.01 | −0.34 | −0.028 |

**全部不如 C00 基线**（且 MDD 更差）→ 相关信号**不能变成可用闸门**。

## 3. 结论

- `regime_history` 的涨停板情绪指标**有弱相关**（IS 显著、BH 拒绝），但 OOS 衰减到 |corr|≈0.05，**做闸门不改善 Calmar**。
- 与历史结论一致：**择时/regime 闸门无增量**（已多次证伪）。
- 数据源保留（`regime_history` 覆盖 2004–2026 31 列，可查），但作为**择时**用途判为路径级失败。
