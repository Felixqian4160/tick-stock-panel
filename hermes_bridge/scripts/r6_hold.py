#!/usr/bin/env python
"""R6-3：持有期（单一维度）—— 检验换手节奏能否抬高 Calmar 前沿。

动机
----
R6-1（基本面）、R6-2（两腿组合）均已否决，前沿未被抬高。历史结论里「持有期」是
少数被标为主要杠杆的维度（缩短持有期能让持仓更贴近当期 top-N），但从未在 R5 冠军
的配置上系统扫过。

本轮「一维改动」= 持有期 hold ∈ {10, 15, 20, 25, 30, 40}，其余全部沿用 R5 冠军：
w20 ICW top-25 / 面板内最小市值 150∩813 池 / M50 / 逆波动(1/vol60) / 双闸门 l1=0.3。

IS 先行判定（2020-2024）；OOS 只做最终评估；5 offset 取均值。
成本已含在 harness 内（fees 0.0002 + slip 5bps，往返 0.0014）——缩短持有期必然增加换手成本，
若短持有期只是在「未计成本」下好看，本轮的 IS Calmar 会直接反映出来。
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
BASE_HOLD = 20


def eval_hold(score, w, ret, dates, hold, m_pos=50):
    per = {"is": [], "oos": []}
    ph = []
    for k in OFFSETS:
        port = simulate_weighted(ret, score, k, hold, m_pos, rc.VOL, "invvol", 0.0)
        dw = np.abs(np.diff(np.r_[1.0, w]))
        po = apply_exposure(port, w) - COST_RATE * dw
        mi, mo = metrics(po, dates, *IS), metrics(po, dates, *OOS)
        per["is"].append(mi)
        per["oos"].append(mo)
        ph.append({"offset": k, "oos_cagr": mo["cagr"], "oos_mdd": mo["mdd"]})
    out = {}
    for tag in ("is", "oos"):
        for f in ("cagr", "mdd", "sharpe"):
            v = [x[f] for x in per[tag] if x[f] is not None and x[f] == x[f]]
            out[f"{tag}_{f}"] = float(np.mean(v)) if v else None
        c, m = out[f"{tag}_cagr"], out[f"{tag}_mdd"]
        out[f"{tag}_calmar"] = c / abs(m) if (c and m) else None
    out["per_offset_oos"] = ph
    return out


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)
    score = np.load(OUT / "_score_icw_w20.npy")

    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)

    rows = []
    for hold in (10, 15, 20, 25, 30, 40):
        o = eval_hold(score, w, ret, dates, hold)
        o["hold"] = hold
        rows.append(o)
        flag = ""
        if (o["oos_cagr"] or 0) >= 0.20 and abs(o["oos_mdd"] or 1) <= 0.10:
            flag = "  <== 达B"
        elif (o["oos_cagr"] or 0) >= 0.15 and abs(o["oos_mdd"] or 1) <= 0.08:
            flag = "  <== 达A"
        print(f"  hold={hold:3d} | IS {o['is_cagr']:+.4f}/{o['is_mdd']:+.4f} C={o['is_calmar']:+.3f} | "
              f"OOS {o['oos_cagr']:+.4f}/{o['oos_mdd']:+.4f} Sh={o['oos_sharpe']:+.3f} "
              f"C={o['oos_calmar']:+.3f}{flag}")

    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    best = rows[0]
    base = next(r for r in rows if r["hold"] == BASE_HOLD)
    improved = (best["is_calmar"] or 0) > (base["is_calmar"] or 0) + 0.02
    verdict = {
        "round": "R6-3",
        "change": "持有期扫描（单一维度），其余沿用 R5 冠军",
        "is_selected_hold": best["hold"],
        "is_calmar": best["is_calmar"], "oos_calmar": best["oos_calmar"],
        "baseline_hold": BASE_HOLD,
        "baseline_is_calmar": base["is_calmar"], "baseline_oos_calmar": base["oos_calmar"],
        "verdict": ("持有期在 IS 上有效（抬高了前沿）→ 进入 OOS 复核" if improved
                    else "持有期在 IS 上无增量 → 否决，前沿未抬高"),
        "table": rows,
    }
    (OUT / "r6_hold.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print("\n[IS 选优] hold=", best["hold"], "|", verdict["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
