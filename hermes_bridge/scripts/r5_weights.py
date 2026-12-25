"""第五轮：组合内权重方案 × 持有期（换手）扫描。

新增能力：加权模拟器（等权 / 逆波动 / 分数加权），支持任意持有期。
只改本工程代码，不触碰 TSP。

用法: ../backend/.venv/bin/python scripts/r5_weights.py --score _score_icw_w20.npy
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
from r5_exposure import M_POS, OUT  # noqa: E402

OFFSETS = (0, 1, 2, 3, 4)


def stock_vol(ret: np.ndarray, n: int = 60) -> np.ndarray:
    """逐标的 n 日滚动波动（滞后 1 日，因果）。"""
    ny, ns = ret.shape
    v = np.full((ny, ns), np.nan)
    x = np.nan_to_num(ret, nan=0.0)
    for t in range(n + 1, ny):
        seg = x[t - n:t]
        sd = seg.std(axis=0, ddof=1)
        v[t] = np.where(sd > 0, sd, np.nan)
    return np.r_[np.full((1, ns), np.nan), v[:-1]]


def simulate_weighted(ret, score, offset, hold, m_pos, vol, mode, score_w):
    """加权 cohort 模拟。返回组合日收益。"""
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        if mode == "equal":
            w = np.ones(top.size)
        elif mode == "invvol":
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            if not np.isfinite(w).any():
                w = np.ones(top.size)
            w = np.where(np.isfinite(w), w, np.nanmedian(w))
        elif mode == "score":
            r = row[top]
            w = np.exp(score_w * (r - r.mean()) / (r.std() + 1e-12))
        else:
            raise ValueError(mode)
        w = w / w.sum()
        end = min(t + 1 + hold, ny)
        blk = x[t + 1:end][:, top]
        acc[t + 1:end] += blk @ w
        cnt[t + 1:end] += 1
        acc[t + 1] -= COST_RATE
    return np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", default="_score_icw_w20.npy")
    ap.add_argument("--m", type=int, default=M_POS)
    a = ap.parse_args()

    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    score = np.load(OUT / a.score)
    global vol
    vol = stock_vol(ret, 60)

    br = np.r_[np.nan, breadth[:-1]]
    rows = []
    for hold in (20, 40):
        for mode, sw in (("equal", 0), ("invvol", 0), ("score", 0.5), ("score", 1.0), ("score", 2.0)):
            for floor in (0.2, 0.3, 0.4):
                per = {"is": [], "oos": [], "full": []}
                for k in OFFSETS:
                    port = simulate_weighted(ret, score, k, hold, a.m, vol, mode, sw)
                    w = np.where(br > 0.55, 1.0, floor)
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
                    c, m = r[f"{tag}_cagr"], r[f"{tag}_mdd"]
                    r[f"{tag}_calmar"] = c / abs(m) if (c and m) else None
                r["name"] = f"h{hold} {mode}{sw if mode=='score' else ''} f{floor:.1f}"
                r.update({"hold": hold, "mode": mode, "score_w": sw, "floor": floor})
                rows.append(r)
                print(f"  {r['name']:22} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar']:+.3f} | "
                      f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh={r['oos_sharpe']:+.3f} "
                      f"C={r['oos_calmar']:+.3f}", flush=True)
    p = OUT / "r5_weights.json"
    p.write_text(json.dumps({"generated_at": datetime.now(UTC).astimezone().isoformat(),
                             "score": a.score, "m": a.m, "rows": rows}, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    with p.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["name", "hold", "mode", "score_w", "floor", "is_cagr", "is_mdd", "is_calmar",
                "oos_cagr", "oos_mdd", "oos_sharpe", "oos_calmar", "full_cagr", "full_mdd", "full_calmar"]
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
