#!/usr/bin/env python
"""R6-5：相位分散组合（单一维度）—— 组合「方式」而非组合「成分」。

动机
----
R5 冠军的口径是「5 个 offset 各自跑一遍，取指标均值」：每个 offset 都是一条独立的
完整策略，指标平均只是消除相位噪声，**并不产生分散效应**。

真正的分散应该是：5 个 offset 的持仓**同时持有**，每份 1/5 权重，
这样任意时点都有 5 批不同调仓日的持仓在账上，持仓宽度 ≈ M×5。
这直接作用于 MDD（分散），而不是收益——正是抬高 Calmar 唯一可能的方向。

已知预期（历史结论，用于对照解释）
- dynic 项目曾证伪「5 offset 等权合成」（两两日收益相关均值 0.958，同信号同持仓 → 分散无效）；
- 但那是另一套配置（W250/433 因子/K30），本轮在 R5 冠军配置上从未验证过。
- 若两两相关仍 >0.95，则说明本配置下相位分散同样无效，属独立复现。

本轮「一维改动」= 组合方式（独立指标平均 → 收益序列合并），其余全部沿用 R5 冠军：
w20 / L=120 / K=25 / 面板内最小市值 150∩813 / M50 / 逆波动 / 双闸门 l1=0.3 / hold 20。

对照（规则要求两套）
- (a) 同条件等权全池：官方 813 池口径
- (b) 去核心组件消融：**组合方式回退为 R5 冠军口径**（独立指标平均）= 同一脚本内 inline 计算
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import r5_confirm as rc
from backtest_signals import COST_RATE, apply_exposure, metrics
from r5_weights import simulate_weighted, stock_vol

OUT = Path(__file__).resolve().parent.parent / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)


def _agg(per: list[dict]) -> dict:
    out = {}
    for f in ("cagr", "mdd", "sharpe"):
        v = [x[f] for x in per if x[f] is not None and x[f] == x[f]]
        out[f] = float(np.mean(v)) if v else None
    out["calmar"] = out["cagr"] / abs(out["mdd"]) if (out["cagr"] and out["mdd"]) else None
    return out


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    score = np.load(OUT / "_score_icw_w20.npy")
    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)

    # 5 个 offset 的原始组合日收益
    ports = [simulate_weighted(ret, score, k, 20, 50, rc.VOL, "invvol", 0.0)
             for k in OFFSETS]

    # 相位两两日收益相关（决定分散是否可能有效）
    corrs = [float(np.corrcoef(ports[i], ports[j])[0, 1])
             for i in range(5) for j in range(i + 1, 5)]
    corr_mean = float(np.mean(corrs))
    corr_min = float(np.min(corrs))
    print(f"[phase] 两两日收益相关 均值 {corr_mean:.3f} | 最小 {corr_min:.3f}")

    # (b) 消融 = R5 冠军口径：每个 offset 独立 → 指标平均
    dw = np.abs(np.diff(np.r_[1.0, w]))
    per_is, per_oos = [], []
    for p in ports:
        po = apply_exposure(p, w) - COST_RATE * dw
        per_is.append(metrics(po, dates, *IS))
        per_oos.append(metrics(po, dates, *OOS))
    a_is, a_oos = _agg(per_is), _agg(per_oos)
    print(f"[b] 独立指标平均  IS {a_is['cagr']:+.4f}/{a_is['mdd']:+.4f} C={a_is['calmar']:+.3f} | "
          f"OOS {a_oos['cagr']:+.4f}/{a_oos['mdd']:+.4f} Sh={a_oos['sharpe']:+.3f} "
          f"C={a_oos['calmar']:+.3f}")

    # 相位分散 = 5 条收益序列等权合并 → 一条序列 → 一次指标
    blend = np.mean(np.vstack(ports), axis=0)
    pb = apply_exposure(blend, w) - COST_RATE * dw
    b_is = metrics(pb, dates, *IS)
    b_oos = metrics(pb, dates, *OOS)
    b_is_c = b_is["cagr"] / abs(b_is["mdd"]) if b_is["mdd"] else None
    b_oos_c = b_oos["cagr"] / abs(b_oos["mdd"]) if b_oos["mdd"] else None
    print(f"[p] 相位分散合并  IS {b_is['cagr']:+.4f}/{b_is['mdd']:+.4f} C={b_is_c:+.3f} | "
          f"OOS {b_oos['cagr']:+.4f}/{b_oos['mdd']:+.4f} Sh={b_oos['sharpe']:+.3f} "
          f"C={b_oos_c:+.3f}")

    # 官方 (a)
    r5 = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    row_a = next(r for r in r5["table"] if r["tag"] == "a_equal_pool")

    improved = (b_is_c or 0) > (a_is["calmar"] or 0) + 0.02
    verdict = {
        "round": "R6-5",
        "change": "组合方式：5 offset 持仓同时持有（收益序列合并），单一维度",
        "phase_corr_mean": corr_mean, "phase_corr_min": corr_min,
        "ablation_independent_is": a_is, "ablation_independent_oos": a_oos,
        "blend_is": {**b_is, "calmar": b_is_c}, "blend_oos": {**b_oos, "calmar": b_oos_c},
        "bench_a": {"is_cagr": row_a["is_cagr"], "is_mdd": row_a["is_mdd"],
                    "oos_cagr": row_a["oos_cagr"], "oos_mdd": row_a["oos_mdd"]},
        "verdict": ("相位分散在 IS 上有效（抬高了前沿）→ 进入 OOS 复核" if improved
                    else "相位分散在 IS 上无增量 → 否决（独立复现：offset 分散 ≠ 信号分散）"),
        "table": [{"tag": "ablation_independent", "is_calmar": a_is["calmar"],
                   "oos_calmar": a_oos["calmar"], **{f"is_{k}": v for k, v in a_is.items()},
                   **{f"oos_{k}": v for k, v in a_oos.items()}},
                  {"tag": "phase_blend", "is_calmar": b_is_c, "oos_calmar": b_oos_c,
                   **{f"is_{k}": v for k, v in b_is.items()},
                   **{f"oos_{k}": v for k, v in b_oos.items()}}],
    }
    (OUT / "r6_phase.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print("\n[判定]", verdict["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
