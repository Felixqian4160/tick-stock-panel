"""R8 适用性②：容量上限（ADTV 冲击 + 整手双约束）。

上一轮给的「约 2.4 亿」是估算；本轮用真实 ADTV（20 日均额，滞后 1 日，因果）
按单笔占 ADTV 5%/10%/20% 反解可承载资金，并取 25 分位（保守）。

产物：out/r8_capacity2.json
用法：../backend/.venv/bin/python scripts/r8_capacity2.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
HOLD, M_POS, L1 = 20, 50, 0.30
SHARES = (0.05, 0.10, 0.20)


def main() -> int:
    from r7_capacity import load_adtv
    from r7_phase import gate, smooth

    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, L1)
    adtv = load_adtv(dates, syms)

    caps: dict[float, list[float]] = {k: [] for k in SHARES}
    n_days = 0
    for t in range(0, dates.size - 1):
        if t % HOLD or not np.isfinite(w[t]) or float(w[t]) <= 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:M_POS]]
        a = adtv[t][top]
        a = a[np.isfinite(a) & (a > 0)]
        if a.size < 10:
            continue
        n_days += 1
        per_name_cap = float(np.percentile(a, 25))     # 保守：25 分位
        slots = min(M_POS, int(a.size))
        for k in SHARES:
            # 单只金额 = C*w/slots ⇒ C = per_name_cap*k*slots/w
            caps[k].append(per_name_cap * k * slots / float(w[t]))

    out = {
        "n_rebalance_days": n_days,
        "adtv_percentile_used": 25,
        "capacity_by_adtv_share": {
            f"{int(k * 100)}pct": {
                "median": float(np.median(v)) if v else None,
                "p25": float(np.percentile(v, 25)) if v else None,
                "min": float(np.min(v)) if v else None,
            } for k, v in caps.items()
        },
    }
    (OUT / "r8_capacity2.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    for k, v in caps.items():
        if v:
            print(f"  单笔占 ADTV {k:.0%}: 可承载资金 中位 {np.median(v) / 1e8:.2f} 亿"
                  f"（25 分位 {np.percentile(v, 25) / 1e8:.2f} 亿）")
    print(f"[out] {OUT / 'r8_capacity2.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
