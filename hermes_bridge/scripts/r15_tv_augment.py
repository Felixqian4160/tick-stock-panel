#!/usr/bin/env python3
"""R15-100 一.6 + 二：TV 因子「若纳入」组合试验 + 关键扩大回测项重跑（TV-augmented）。

背景：r15_tv_backtest.py 的候选门槛（OOS Calmar>1.65）无 TV 资产通过 → 未纳入。
本脚本做兜底验证：把 OOS 最好的 3 个 TV 因子（来自 100 资产清单）强行加入 icw_small 打分，
看是否改善；并对「最佳 aug 变体」（按 IS calmar 选）重跑 rolling / phase / sensitivity。

口径：单因子打分 harness（5-offset 等权 top-50 hold20 cost 0.0014），与 R14 的 gate 口径不可比。
产物：out/r15_tv_augment.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402
import tv_assets as ta  # noqa: E402
import tv_indicators as ti  # noqa: E402
from adaptive_lab import load_pool_mask  # noqa: E402

OUT = HERE / "out"
IS, OOS = bt.IS, bt.OOS
OFFSETS = (0, 1, 2, 3, 4)
COST = a.COST_RT


def _cs_rank(A):  # noqa: N803
    return pd.DataFrame(A).rank(axis=1, pct=True).to_numpy()


def main() -> int:
    dates, x, vol, br, mom = bt.load_core()  # noqa: RUF059
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    pool = load_pool_mask(dates, syms)
    ohlc = ti.load_ohlcv()

    def series(score):
        sc = np.where(pool[None, :], score, np.nan)
        out = []
        for k in OFFSETS:
            wm, cd = bt.build_wm(sc, k, 50, vol, 20, "equal")
            p = (wm * x).sum(axis=1)
            p[cd] -= COST
            out.append(p)
        return out

    def m5(ss, s0, s1):
        return a.m_agg([a.m_metrics(s, dates, s0, s1) for s in ss])

    base = np.load(OUT / "_score_icw_small.npy")
    base_ss = series(base)
    base_is, base_oos = m5(base_ss, *IS), m5(base_ss, *OOS)

    tb = json.loads((OUT / "r15_tv_backtest.json").read_text(encoding="utf-8"))
    frs = [r for r in tb["tv_factors"] if r["oos"]["calmar"] is not None]
    top3 = sorted(frs, key=lambda r: -r["oos"]["calmar"])[:3]
    print("top3 by OOS calmar:", [(r["id"], round(r["oos"]["calmar"], 3)) for r in top3])

    trials = []
    best = None
    for r in top3:
        aid = r["id"]
        f = ta.get(aid).extract_features(ohlc)
        fr = _cs_rank(f) * float(r.get("direction", 1.0))
        for w in (0.2, 0.5, 1.0):
            score = _cs_rank(base) + w * fr
            ss = series(score)
            mi, mo = m5(ss, *IS), m5(ss, *OOS)
            row = {"tv": aid, "w": w, "is": mi, "oos": mo,
                   "d_calmar": (mo["calmar"] or 0) - (base_oos["calmar"] or 0),
                   "d_cagr": (mo["cagr"] or 0) - (base_oos["cagr"] or 0),
                   "d_mdd": abs(mo["mdd"] or 0) - abs(base_oos["mdd"] or 0)}
            trials.append(row)
            if best is None or (mi["calmar"] or -9) > (best["is"]["calmar"] or -9):
                best = row

    key = {}
    if best is not None:
        aid = best["tv"]
        f = ta.get(aid).extract_features(ohlc)
        dirn = next(float(r.get("direction", 1.0)) for r in tb["tv_factors"] if r["id"] == aid)
        best_score = np.where(pool[None, :],
                              _cs_rank(base) + best["w"] * _cs_rank(f) * dirn, np.nan)
        aug_ss = series(np.where(pool[None, :], _cs_rank(base) + best["w"] * _cs_rank(f) * dirn,
                                 np.nan))
        rows = []
        for y in range(2020, 2027):
            for h, (s0, s1) in enumerate([(f"{y}-01-01", f"{y}-06-30"),
                                           (f"{y}-07-01", f"{y}-12-31")], start=1):
                rows.append({"period": f"{y}H{h}", **m5(aug_ss, s0, s1)})
        key["rolling_half"] = rows
        ph = []
        for k in OFFSETS:
            wm, cd = bt.build_wm(best_score, k, 50, vol, 20, "equal")
            p = (wm * x).sum(axis=1)
            p[cd] -= COST
            ph.append({"offset": k, "oos": a.m_metrics(p, dates, *OOS)})
        key["phase"] = ph
        sens = {}
        for nm, cf in (("cost_-50%", COST * 0.5), ("cost_base", COST), ("cost_+50%", COST * 1.5)):
            per = []
            for k in OFFSETS:
                wm, cd = bt.build_wm(best_score, k, 50, vol, 20, "equal")
                p = (wm * x).sum(axis=1)
                p[cd] -= cf
                per.append(a.m_metrics(p, dates, *OOS))
            sens[nm] = a.m_agg(per)
        key["sensitivity"] = sens

    res = {"purpose": "R15-100 TV 因子『若纳入』组合试验 + 关键项重跑",
           "top3_by_oos_calmar": [r["id"] for r in top3],
           "baseline_icw_small": {"is": base_is, "oos": base_oos},
           "trials": trials,
           "best_by_is": best,
           "key_rerun": key,
           "note": "harness=等权 top-50 单因子口径；与 R14 gate 口径不可直接比；"
                   "best 按 IS calmar 选（IS 只选参纪律）"}
    (OUT / "r15_tv_augment.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("base icw_small oos", base_oos)
    for t in trials:
        print(t["tv"], t["w"], round(t["oos"]["cagr"], 4) if t["oos"]["cagr"] else None,
              round(t["oos"]["calmar"] or 0, 3), "dcal", round(t["d_calmar"], 3))
    print("WROTE out/r15_tv_augment.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
