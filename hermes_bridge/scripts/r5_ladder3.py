"""第五轮：三级宽度阶梯（20 日平滑宽度）× 逆波动加权。

选参只用 IS Calmar。网格 ≤36 组。
用法: ../backend/.venv/bin/python scripts/r5_ladder3.py --score _score_icw_w20.npy
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_combo import smooth  # noqa: E402
from r5_exposure import OUT  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402

OFFSETS = (0, 1, 2, 3, 4)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", default="_score_icw_w20.npy")
    ap.add_argument("--m", type=int, default=50)
    a = ap.parse_args()

    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw = np.load(OUT / "_r5_breadth_raw.npy")
    score = np.load(OUT / a.score)
    vol = stock_vol(ret, 60)
    br_s = smooth(raw, 20)
    br = np.r_[np.nan, br_s[:-1]]

    rows = []
    for mode in ("equal", "invvol"):
        for t1, t2, t3 in ((0.65, 0.50, 0.38), (0.65, 0.48, 0.35), (0.60, 0.45, 0.35)):
            for l1, l2, l3 in ((0.55, 0.30, 0.10), (0.70, 0.40, 0.15), (0.50, 0.25, 0.0),
                               (0.60, 0.35, 0.05)):
                per = {"is": [], "oos": [], "full": []}
                for k in OFFSETS:
                    port = simulate_weighted(ret, score, k, 20, a.m, vol, mode, 0.0)
                    w = np.where(br > t1, 1.0, np.where(br > t2, l1, np.where(br > t3, l2, l3)))
                    dw = np.abs(np.diff(np.r_[1.0, w]))
                    po = apply_exposure(port, w) - COST_RATE * dw
                    per["is"].append(metrics(po, dates, "2020-01-01", "2024-12-31"))
                    per["oos"].append(metrics(po, dates, "2025-01-01", "2026-12-16"))
                    per["full"].append(metrics(po, dates, "2020-01-01", "2026-12-16"))
                r = {}
                for tag in ("is", "oos", "full"):
                    for f in ("cagr", "mdd", "sharpe"):
                        v = [x[f] for x in per[tag] if x[f] == x[f]]
                        r[f"{tag}_{f}"] = float(np.mean(v)) if v else None
                    c, mo = r[f"{tag}_cagr"], r[f"{tag}_mdd"]
                    r[f"{tag}_calmar"] = c / abs(mo) if (c and mo) else None
                r["name"] = (f"{mode} t{t1:.2f}/{t2:.2f}/{t3:.2f} "
                             f"L{l1:.2f}/{l2:.2f}/{l3:.2f}")
                r.update({"mode": mode, "t1": t1, "t2": t2, "t3": t3,
                          "l1": l1, "l2": l2, "l3": l3, "m": a.m})
                r["per_offset_oos"] = [
                    {"offset": k, "cagr": per["oos"][i]["cagr"], "mdd": per["oos"][i]["mdd"],
                     "sharpe": per["oos"][i]["sharpe"]} for i, k in enumerate(OFFSETS)]
                rows.append(r)
                print(f"  {r['name']:40} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar']:+.3f} | "
                      f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh={r['oos_sharpe']:+.3f} "
                      f"C={r['oos_calmar']:+.3f}", flush=True)
    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    print("\n  按 IS Calmar 排序：")
    for r in rows:
        print(f"   {r['name']:40} IS C={r['is_calmar']:+.3f} → OOS {r['oos_cagr']:+.4f}/"
              f"{r['oos_mdd']:+.4f} C={r['oos_calmar']:+.3f}")
    p = OUT / "r5_ladder3.json"
    p.write_text(json.dumps({"generated_at": datetime.now(UTC).astimezone().isoformat(),
                             "score": a.score, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    with p.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["name", "mode", "t1", "t2", "t3", "l1", "l2", "l3", "m", "is_cagr", "is_mdd", "is_calmar",
                "oos_cagr", "oos_mdd", "oos_sharpe", "oos_calmar", "full_cagr", "full_mdd", "full_calmar"]
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
