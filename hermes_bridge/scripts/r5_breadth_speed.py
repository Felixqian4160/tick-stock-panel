"""第五轮：宽度响应速度（平滑窗口）× 阶梯阈值 扫描。

机制：breadth = 全池 (close>ma20) 占比。第四轮用 60 日均值（慢）；本轮扫 1/5/10/20 日，
用更快响应捕捉崩盘。选参只看 IS。

用法: ../backend/.venv/bin/python scripts/r5_breadth_speed.py --score _score_icw_w20.npy
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from r5_exposure import M_POS, OUT, Ctx  # noqa: E402
from regime_core import YEARS, load_market  # noqa: E402

RAW_CACHE = OUT / "_r5_breadth_raw.npy"


def breadth_raw(dates: np.ndarray) -> np.ndarray:
    if RAW_CACHE.is_file():
        return np.load(RAW_CACHE)
    mkt = load_market(YEARS)
    g = (mkt.group_by("date")
         .agg((pl.col("close") > pl.col("ma20")).mean().alias("br"))
         .sort("date"))
    m = {str(d): float(b) for d, b in g.iter_rows()}
    arr = np.array([m.get(str(d), np.nan) for d in dates])
    np.save(RAW_CACHE, arr)
    return arr


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return x
    out = np.full(x.size, np.nan)
    for t in range(x.size):
        a = max(0, t - n + 1)
        seg = x[a:t + 1]
        if np.isfinite(seg).any():
            out[t] = np.nanmean(seg)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", default="_score_icw_w20.npy")
    ap.add_argument("--m", type=int, default=M_POS)
    a = ap.parse_args()

    ctx = Ctx(a.score, a.m)
    raw = breadth_raw(ctx.dates)
    rows = []
    for win in (1, 5, 10, 20, 60):
        br_full = smooth(raw, win)
        for thr in (0.35, 0.45, 0.55, 0.65):
            for deep in (0.20, 0.30, 0.40):
                if deep >= thr:
                    continue
                for off1, off2 in ((0.4, 0.15), (0.5, 0.2), (0.3, 0.0)):
                    def wf(c, thr=thr, deep=deep, off1=off1, off2=off2, br_full=br_full):
                        b = np.r_[np.nan, br_full[:-1]]
                        return np.where(b > thr, 1.0, np.where(b > deep, off1, off2))
                    r = ctx.eval_weights(wf)
                    r["name"] = f"win{win:02d} thr{thr:.2f} deep{deep:.2f} {off1:.0%}/{off2:.0%}"
                    rows.append(r)
    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    for r in rows[:20]:
        print(f"  {r['name']:34} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar']:+.3f} | "
              f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh={r['oos_sharpe']:+.3f} C={r['oos_calmar']:+.3f}")
    feas = [r for r in rows if abs(r["is_mdd"] or 9) <= 0.10]
    print(f"\n  IS MDD<=10% 可行 {len(feas)}/{len(rows)}")
    for r in feas[:5]:
        print(f"   {r['name']:34} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar']:+.3f} | "
              f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} C={r['oos_calmar']:+.3f}")
    p = OUT / "r5_breadth_speed.json"
    p.write_text(json.dumps({"generated_at": datetime.now(UTC).astimezone().isoformat(),
                             "score": a.score, "m": a.m, "rows": rows},
                            ensure_ascii=False, indent=2), encoding="utf-8")
    with p.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["name", "is_cagr", "is_mdd", "is_calmar", "oos_cagr", "oos_mdd", "oos_sharpe", "oos_calmar"]
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
