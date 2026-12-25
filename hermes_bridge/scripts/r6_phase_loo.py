#!/usr/bin/env python
"""R6-5b：相位分散的稳健性检验（留一相位法）。

背景：R6-5 把 5 个 offset 的持仓合并成一条序列后，IS Calmar 0.953→0.973（+0.020，恰好过门槛）。
但合并后只剩一条序列，失去了「5 相位逐个看」的稳健性维度 —— 单点数字不可信。

检验办法：**留一相位**（合并 4 个 offset，5 种子集）。若 5 个子集的 IS Calmar 全都高于
R5 冠军的 0.953，说明机制稳健；若某些子集掉回 0.95 以下，说明那 +0.020 来自某个相位
的偶然（即噪声）。

同时报出去重后的实际持仓数 —— 相位分散的代价是持仓数 ×~5，实盘可操作性必须评估。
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
BASE_IS = 0.953          # R5 冠军（独立指标平均）IS Calmar


def hdict(port, w, dates):
    dw = np.abs(np.diff(np.r_[1.0, w]))
    po = apply_exposure(port, w) - COST_RATE * dw
    mi, mo = metrics(po, dates, *IS), metrics(po, dates, *OOS)
    return {
        "is_cagr": mi["cagr"], "is_mdd": mi["mdd"],
        "is_calmar": mi["cagr"] / abs(mi["mdd"]) if mi["mdd"] else None,
        "oos_cagr": mo["cagr"], "oos_mdd": mo["mdd"], "oos_sharpe": mo["sharpe"],
        "oos_calmar": mo["cagr"] / abs(mo["mdd"]) if mo["mdd"] else None,
    }


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    score = np.load(OUT / "_score_icw_w20.npy")
    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)

    ports = [simulate_weighted(ret, score, k, 20, 50, rc.VOL, "invvol", 0.0) for k in OFFSETS]

    # 1) 留一相位：合并 4 个 offset 的 5 种组合
    loo = []
    for sub in combinations(range(5), 4):
        blend = np.mean(np.vstack([ports[k] for k in sub]), axis=0)
        r = hdict(blend, w, dates)
        r["phases"] = list(sub)
        loo.append(r)
        print(f"  子集 {sub} | IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} "
              f"C={r['is_calmar']:+.3f} | OOS C={r['oos_calmar']:+.3f}")

    is_vals = [r["is_calmar"] for r in loo]
    oos_vals = [r["oos_calmar"] for r in loo]
    all_above = all(v > BASE_IS for v in is_vals)

    # 2) 去重后实际持仓数（5 个相位 top50 的并集）
    union_sizes = []
    for t in range(0, len(dates) - 1):
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        ph = set()
        for off in OFFSETS:
            if (t - off) % 20 == 0:
                top = ok[np.argsort(-row[ok])[:50]]
                ph.update(top.tolist())
        if ph:
            union_sizes.append(len(ph))
    med_union = float(np.median(union_sizes)) if union_sizes else None

    out = {
        "round": "R6-5b",
        "loo_subset_is_calmar": is_vals,
        "loo_subset_oos_calmar": oos_vals,
        "loo_min_is_calmar": min(is_vals), "loo_max_is_calmar": max(is_vals),
        "base_is_calmar": BASE_IS,
        "all_subsets_above_base": all_above,
        "median_distinct_holdings": med_union,
        "loo": loo,
        "verdict": (
            "留一相位稳健（5/5 子集 IS 均高于基线）→ 相位分散可采信" if all_above
            else "留一相位不稳健（部分子集低于基线）→ +0.020 属噪声，否决"
        ),
    }
    (OUT / "r6_phase_loo.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    print(f"\n[留一] IS Calmar 区间 {min(is_vals):.3f}~{max(is_vals):.3f} | 基线 {BASE_IS}")
    print(f"[持仓] 去重后中位持仓数 {med_union}")
    print("[判定]", out["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
