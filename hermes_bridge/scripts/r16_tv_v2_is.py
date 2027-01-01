#!/usr/bin/env python3
"""R16 前置 1：TV 因子→icw_small 的 IS 选参 → OOS 验证（不得按 OOS 排名筛）。

IS 选参规则：用 R15 out/r15_tv_backtest.json 里 TV 因子单独的 **IS** Calmar 排名取 top-1/top-3；
组合权重 w 也只在 IS 里选（IS Calmar 最大）。
OOS 只做判定：提升 ≥0.1 Calmar 且 MDD 不恶化 → v2 候选。
同时对比 R15 exploratory 的 OOS top3（ind_fisher / ind_linreg / ind_hma）——若不一致即 OOS 窥探噪声。
产物：out/r16_tv_backtest_v2.json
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

    def m5(score):
        sc = np.where(pool[None, :], score, np.nan)
        pi, po = [], []
        for k in OFFSETS:
            wm, cd = bt.build_wm(sc, k, 50, vol, 20, "equal")
            p = (wm * x).sum(axis=1)
            p[cd] -= COST
            pi.append(a.m_metrics(p, dates, *IS))
            po.append(a.m_metrics(p, dates, *OOS))
        return a.m_agg(pi), a.m_agg(po)

    tb = json.loads((OUT / "r15_tv_backtest.json").read_text(encoding="utf-8"))
    tf = tb["tv_factors"]
    eligible = [r for r in tf if r["is"]["calmar"] is not None]
    is_top = sorted(eligible, key=lambda r: -(r["is"]["calmar"] or -9))[:3]
    is_ids = [r["id"] for r in is_top]

    base = np.load(OUT / "_score_icw_small.npy")
    b_is, b_oos = m5(base)

    trials = []
    for r in is_top:
        aid = r["id"]
        f = ta.get(aid).extract_features(ohlc)
        fr = _cs_rank(f) * float(r["direction"])
        for w in (0.2, 0.5, 1.0):
            sc = _cs_rank(base) + w * fr
            mi, mo = m5(sc)
            trials.append({
                "tv": aid, "w": w, "is": mi, "oos": mo,
                "d_calmar_oos": (mo["calmar"] or 0) - (b_oos["calmar"] or 0),
                "d_cagr_oos": (mo["cagr"] or 0) - (b_oos["cagr"] or 0),
                "d_mdd_oos": abs(mo["mdd"] or 0) - abs(b_oos["mdd"] or 0),
            })
    # IS 选参：IS Calmar 最高
    best_is = max(trials, key=lambda t: (t["is"]["calmar"] or -9))
    oos_ok = (best_is["d_calmar_oos"] >= 0.1) and (best_is["d_mdd_oos"] <= 1e-12)

    exploratory_top3 = ["ind_linreg", "ind_fisher", "ind_hma"]  # R15 exploratory OOS-ranked
    overlap = sorted(set(is_ids) & set(exploratory_top3))

    res = {
        "purpose": "R16 前置1：TV 因子加入 icw_small 的 IS 选参 → OOS 验证",
        "selection_rule": "IS 只用 R15 的 TV 因子单独 IS Calmar 排名；w 也只用 IS Calmar 选",
        "baseline_icw_small": {"is": b_is, "oos": b_oos},
        "is_top3_tv_factors": is_ids,
        "is_top3_is_calmar": [r["is"]["calmar"] for r in is_top],
        "trials": trials,
        "best_by_is": best_is,
        "v2_candidate": bool(oos_ok),
        "exploratory_top3": exploratory_top3,
        "overlap_is_vs_exploratory": overlap,
        "verdict": ("IS 选出的 TV 因子与 R15 exploratory（OOS 排名）top3 重叠=%s → exploratory 结果 = OOS 窥探噪声"
                    % (overlap or "无")),
        "note": "基线 icw_small OOS: 20.79%/MDD −27.99%/Calmar 0.743（与 R15 相同 harness）",
    }
    (OUT / "r16_tv_backtest_v2.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print("is_top3", is_ids, "best_by_is", best_is["tv"], best_is["w"],
          round(best_is["oos"]["calmar"], 3), round(best_is["d_calmar_oos"], 3),
          "v2", oos_ok, "overlap", overlap)
    print("WROTE out/r16_tv_backtest_v2.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
