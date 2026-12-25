"""R7-5 适用性评估：持仓数（手动可执行性）/ 换手 / 胜率 / 逐年表现（单一维度：M）。

用途：回答「这套策略在什么条件下可用」——资金规模、持仓数、换手频率、市场环境依赖。

用法：../backend/.venv/bin/python scripts/r7_applicability.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402
from r7_phase import gate, smooth  # noqa: E402

OUT = BRIDGE / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
OFFSETS = (0, 1, 2, 3, 4)
YEARS = [("2020", "2020-01-01", "2020-12-31"), ("2021", "2021-01-01", "2021-12-31"),
         ("2022", "2022-01-01", "2022-12-31"), ("2023", "2023-01-01", "2023-12-31"),
         ("2024", "2024-01-01", "2024-12-31"), ("2025", "2025-01-01", "2025-12-31"),
         ("2026", "2026-01-01", "2026-12-11")]


def one(p, dates, s, e):
    m = metrics(p, dates, s, e)
    m["calmar"] = (m["cagr"] / abs(m["mdd"])) if (m["cagr"] and m["mdd"]) else None
    return m


def extra(p: np.ndarray, dates, start: str, end: str) -> dict:
    """胜率 / 年换手 / 持有天数（用于适用性）。"""
    mask = (dates >= start) & (dates <= end)
    x = p[mask]
    x = x[np.isfinite(x)]
    if x.size == 0:
        return {"win_rate": None, "ann_turnover": None}
    return {"win_rate": float((x > 0).mean()),
            "ann_vol": float(np.std(x, ddof=1) * np.sqrt(252))}


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    vol = stock_vol(ret, 60)
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, 0.30)
    dw = np.abs(np.diff(np.r_[1.0, w]))

    rows = []
    for m_pos in (10, 20, 30, 50):
        ports = [simulate_weighted(ret, score, k, 20, m_pos, vol, "invvol", 0.0)
                 for k in OFFSETS]
        blend = np.mean(np.vstack(ports), axis=0)
        pb = apply_exposure(blend, w) - COST_RATE * dw
        is_m, oos_m = one(pb, dates, *IS), one(pb, dates, *OOS)
        ex = extra(pb, dates, *OOS)
        yrs = {nm: one(pb, dates, s, e)["cagr"] for nm, s, e in YEARS}
        tier = ("A" if (oos_m["cagr"] or 0) >= 0.15 and abs(oos_m["mdd"] or 9) <= 0.08 else "-")
        rows.append({"m_pos": m_pos, "is": is_m, "oos": oos_m, "tier": tier,
                     "win_rate_oos": ex["win_rate"], "ann_vol_oos": ex["ann_vol"],
                     "by_year": yrs,
                     "n_neg_years": sum(1 for v in yrs.values() if v is not None and v < 0)})
        print(f"  M={m_pos:>3}: IS {is_m['cagr']:+.4f}/{is_m['mdd']:+.4f} C={is_m['calmar']:.3f} | "
              f"OOS {oos_m['cagr']:+.4f}/{oos_m['mdd']:+.4f} C={oos_m['calmar']:.3f} → {tier} | "
              f"胜率 {ex['win_rate']:.1%} 波动 {ex['ann_vol']:.1%} 负年 {rows[-1]['n_neg_years']}",
              flush=True)

    out = {"rows": rows,
           "note": "M=持仓数；相位分散（5 offset 各 1/5）；双闸门 l1=0.30；成本 0.0014 往返"}
    (OUT / "r7_applicability.json").write_text(json.dumps(out, ensure_ascii=False, indent=2,
                                                          default=float), encoding="utf-8")
    print(f"[out] {OUT / 'r7_applicability.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
