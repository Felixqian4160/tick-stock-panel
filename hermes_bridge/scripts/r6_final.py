#!/usr/bin/env python
"""R6 定稿：相位分散版 = 新基线（R6-5 通过 IS 门槛后的完整产物）。

产出 `out/result_r6.json`，必须包含（规则要求）：
- IS / OOS 指标
- 5 相位（相位分散版没有 5 个独立相位 → 用**留一相位** 5 个子集作为稳健性代理）
- 对照 (a) 同条件等权全池 与 (b) 去核心组件消融
- 档位判定 + 「是否双超 (a)(b)」判定
- TSP 交叉验证口径（打分腿，见 out/r5_tsp_backtest.json）
"""

from __future__ import annotations

import json
import sys
from itertools import combinations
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
TIERS = {"A": (0.15, 0.08), "B": (0.20, 0.10), "C": (0.10, 0.03), "D": (0.08, 0.02)}


def h(port, w, dates) -> dict:
    dw = np.abs(np.diff(np.r_[1.0, w]))
    po = apply_exposure(port, w) - COST_RATE * dw
    mi, mo = metrics(po, dates, *IS), metrics(po, dates, *OOS)
    return {
        "is_cagr": mi["cagr"], "is_mdd": mi["mdd"],
        "is_sharpe": mi["sharpe"],
        "is_calmar": mi["cagr"] / abs(mi["mdd"]) if mi["mdd"] else None,
        "oos_cagr": mo["cagr"], "oos_mdd": mo["mdd"], "oos_sharpe": mo["sharpe"],
        "oos_calmar": mo["cagr"] / abs(mo["mdd"]) if mo["mdd"] else None,
        "oos_win_rate": mo.get("win_rate"), "oos_profit_factor": mo.get("profit_factor"),
    }


def tier_of(oos_cagr, oos_mdd) -> str:
    """按 Calmar 从易到难：先看是否同时满足各档的 (CAGR, |MDD|)。"""
    for t in ("D", "C", "B", "A"):
        c, m = TIERS[t]
        if oos_cagr >= c and abs(oos_mdd) <= m:
            return t
    return "-"


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    score = np.load(OUT / "_score_icw_w20.npy")
    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)            # 双闸门 l1=0.3

    ports = [simulate_weighted(ret, score, k, 20, 50, rc.VOL, "invvol", 0.0) for k in OFFSETS]
    blend = np.mean(np.vstack(ports), axis=0)

    main_r = h(blend, w, dates)
    tier = tier_of(main_r["oos_cagr"], main_r["oos_mdd"])

    # 5 相位稳健性 = 留一相位 5 个子集
    loo = []
    for sub in combinations(range(5), 4):
        b = np.mean(np.vstack([ports[k] for k in sub]), axis=0)
        r = h(b, w, dates)
        r["phases"] = list(sub)
        loo.append(r)
    loo_is = [r["is_calmar"] for r in loo]
    loo_oos = [r["oos_calmar"] for r in loo]

    # (b) 消融 = 组合方式回退为「各相位独立，指标平均」（= R5 冠军）
    ab_ports = [h(p, w, dates) for p in ports]
    ab = {}
    for k in ("is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe"):
        ab[k] = float(np.mean([r[k] for r in ab_ports]))
    ab["is_calmar"] = ab["is_cagr"] / abs(ab["is_mdd"])
    ab["oos_calmar"] = ab["oos_cagr"] / abs(ab["oos_mdd"])

    # (a) 官方 813 池等权
    r5 = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    row_a = next(r for r in r5["table"] if r["tag"] == "a_equal_pool")
    a = {k: row_a[k] for k in ("is_cagr", "is_mdd", "oos_cagr", "oos_mdd", "oos_sharpe")}
    a["is_calmar"] = a["is_cagr"] / abs(a["is_mdd"])
    a["oos_calmar"] = a["oos_cagr"] / abs(a["oos_mdd"])

    beats_a = (main_r["oos_calmar"] > a["oos_calmar"] and main_r["oos_cagr"] > a["oos_cagr"])
    beats_b = (main_r["oos_calmar"] > ab["oos_calmar"] and main_r["oos_cagr"] > ab["oos_cagr"])

    out = {
        "round": "R6",
        "strategy": "相位分散版：R5 冠军打分 + 5 个 offset 资金分 5 份错开调仓（各 1/5 权重）",
        "params": {
            "panel": "w20", "K": 25, "L": 120, "lag": 21,
            "universe": "面板1337内最小市值150 ∩ 813池",
            "M": 50, "weight": "invvol(1/vol60)", "hold": 20,
            "exposure": "min(breadth20阶梯[0.65/0.20→1.0/0.3/0], mom60阶梯[0.00/-0.10→1.0/0.3/0])",
            "portfolio": "5 offset 资金分 5 份，收益序列等权合并",
            "cost": "fees 0.0002 + slip 5bps（往返 0.0014）",
        },
        "strategy_metrics": main_r,
        "strategy_tier": tier,
        "per_phase_loo": loo,
        "per_phase_loo_is_calmar_min": min(loo_is),
        "per_phase_loo_oos_calmar_min": min(loo_oos),
        "table": [
            {"tag": "strategy", **main_r},
            {"tag": "a_equal_pool", **a},
            {"tag": "b_no_phase_blend", **ab},
        ],
        "bench_a": a, "ablation_b": ab,
        "beats_a_calmar": bool(beats_a), "beats_b_calmar": bool(beats_b),
        "tsp_crosscheck": {
            "note": "TSP 原生回测只能验证打分腿（见 out/r5_tsp_backtest.json，"
                    "OOS +13.70%/−25.87%/Sharpe 0.70）；"
                    "TSP 无法表达相位分散与逆波动加权 → 该层证据仅来自本工程模拟器",
        },
    }
    (OUT / "result_r6.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                        encoding="utf-8")

    print(f"策略   IS {main_r['is_cagr']:+.4f}/{main_r['is_mdd']:+.4f} "
          f"C={main_r['is_calmar']:+.3f} | OOS {main_r['oos_cagr']:+.4f}/"
          f"{main_r['oos_mdd']:+.4f} Sh={main_r['oos_sharpe']:+.3f} "
          f"C={main_r['oos_calmar']:+.3f} → 档 {tier}")
    print(f"留一相位 IS 区间 {min(loo_is):.3f}~{max(loo_is):.3f} | "
          f"OOS 区间 {min(loo_oos):.3f}~{max(loo_oos):.3f}")
    print(f"(a) 等权全池  OOS {a['oos_cagr']:+.4f}/{a['oos_mdd']:+.4f} C={a['oos_calmar']:+.3f}")
    print(f"(b) 去相位分散 OOS {ab['oos_cagr']:+.4f}/{ab['oos_mdd']:+.4f} "
          f"C={ab['oos_calmar']:+.3f}")
    print(f"双超 (a) Calmar={beats_a} | 双超 (b) Calmar={beats_b}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
