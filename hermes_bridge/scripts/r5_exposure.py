"""第五轮：暴露规则族扫描（breadth 阶梯 / 自身动量 / vol 目标），IS 选参 OOS 评估。

口径与第四轮一致：IS 2020-01-01~2024-12-31，OOS 2025-01-01~2026-12-16，5 相位均值，
成本 0.0014 往返 + 暴露变动成本。只读 out/ 缓存。

用法:
  ../backend/.venv/bin/python scripts/r5_exposure.py --stage floor      # 1D 底仓扫描
  ../backend/.venv/bin/python scripts/r5_exposure.py --stage ladder     # 3 级 breadth 阶梯
  ../backend/.venv/bin/python scripts/r5_exposure.py --stage grid --out-json out/r5_grid.json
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

from backtest_signals import COST_RATE, apply_exposure, metrics, simulate  # noqa: E402
from regime_core import HOLD, IS_END, IS_START, OOS_END, OOS_START  # noqa: E402

OUT = BRIDGE / "out"
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 50
THR = 0.55


def _mean(v):
    a = [x for x in v if x is not None and x == x]
    return float(np.mean(a)) if a else None


def holdings_from_score(score, offset, m_pos):
    ny, ns = score.shape
    hit = np.zeros((ny, ns), dtype=bool)
    for t in range(0, ny - 1):
        if (t - offset) % HOLD != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        hit[t, top] = True
    return hit


class Ctx:
    """缓存 5 相位的原始（未加暴露）组合收益与因果上下文。"""

    def __init__(self, score_path: str = "_score_icw_small.npy", m_pos: int = M_POS):
        self.ret = np.load(OUT / "_cache_ret.npy")
        self.dates = np.load(OUT / "_cache_dates.npy")
        self.breadth = np.load(OUT / "_r5_breadth.npy")
        self.score = np.load(OUT / score_path)
        self.m_pos = m_pos
        self.raw = {}
        for k in OFFSETS:
            hit = holdings_from_score(self.score, k, m_pos)
            port, _ = simulate(self.ret, hit, k, HOLD, 10 ** 9, tranche=HOLD)
            self.raw[k] = port

    def own_mom(self, port: np.ndarray, n: int) -> np.ndarray:
        """组合自身 n 日累计收益，滞后 1 日（因果）。"""
        nav = np.cumprod(1 + np.nan_to_num(port))
        m = np.full(port.size, np.nan)
        for t in range(n, port.size):
            m[t] = nav[t] / nav[t - n] - 1.0
        return np.r_[np.nan, m[:-1]]

    def vol20(self, port: np.ndarray) -> np.ndarray:
        v = np.full(port.size, np.nan)
        for t in range(21, port.size):
            sd = np.std(port[t - 20:t], ddof=1)
            v[t] = sd * np.sqrt(252) if sd > 0 else np.nan
        return np.r_[np.nan, v[:-1]]

    def dd(self, port: np.ndarray) -> np.ndarray:
        nav = np.cumprod(1 + np.nan_to_num(port))
        peak = np.maximum.accumulate(nav)
        d = 1 - nav / np.maximum(peak, 1e-9)
        return np.r_[0.0, d[:-1]]

    def eval_weights(self, wfunc) -> dict:
        per = {"is": [], "oos": [], "full": []}
        for k in OFFSETS:
            port = self.raw[k]
            ctx = {"breadth": np.r_[np.nan, self.breadth[:-1]], "port": port,
                   "own_mom60": self.own_mom(port, 60), "own_mom20": self.own_mom(port, 20),
                   "vol20": self.vol20(port), "dd": self.dd(port)}
            w = np.clip(wfunc(ctx), 0.0, 1.0)
            dw = np.abs(np.diff(np.r_[1.0, w]))
            port_o = apply_exposure(port, w) - COST_RATE * dw
            per["is"].append(metrics(port_o, self.dates, IS_START, IS_END))
            per["oos"].append(metrics(port_o, self.dates, OOS_START, OOS_END))
            per["full"].append(metrics(port_o, self.dates, IS_START, OOS_END))
        out = {}
        for tag, key in (("is", "is"), ("oos", "oos"), ("full", "full")):
            out[f"{tag}_cagr"] = _mean([x["cagr"] for x in per[key]])
            out[f"{tag}_mdd"] = _mean([x["mdd"] for x in per[key]])
            out[f"{tag}_sharpe"] = _mean([x["sharpe"] for x in per[key]])
        for tag in ("is", "oos", "full"):
            c, m = out[f"{tag}_cagr"], out[f"{tag}_mdd"]
            out[f"{tag}_calmar"] = (c / abs(m)) if (c is not None and m not in (None, 0)) else None
        out["per_offset_oos"] = [
            {"offset": k, "cagr": per["oos"][i]["cagr"], "mdd": per["oos"][i]["mdd"],
             "sharpe": per["oos"][i]["sharpe"]} for i, k in enumerate(OFFSETS)
        ]
        return out


def w_floor(off):
    def f(ctx):
        b = ctx["breadth"]
        return np.where(b > THR, 1.0, off)
    return f


def w_ladder(thr, off1, deep, off2):
    def f(ctx):
        b = ctx["breadth"]
        return np.where(b > thr, 1.0, np.where(b > deep, off1, off2))
    return f


def w_ladder_mom(thr, off1, deep, off2, mom_thr):
    """breadth 阶梯 + 自身 60 日动量闸门（跌破即降到 off2）。"""
    def f(ctx):
        b, m = ctx["breadth"], ctx["own_mom60"]
        base = np.where(b > thr, 1.0, np.where(b > deep, off1, off2))
        gate = np.where(np.nan_to_num(m, nan=0.0) < mom_thr, np.minimum(base, off2), base)
        return gate
    return f


def w_voltarget_cap(tv):
    def f(ctx):
        v = ctx["vol20"]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.clip(np.where(v > 0, tv / v, 0.0), 0.0, 1.0)
    return f


def _row(name, r):
    return {"name": name, "is_cagr": r["is_cagr"], "is_mdd": r["is_mdd"], "is_calmar": r["is_calmar"],
            "oos_cagr": r["oos_cagr"], "oos_mdd": r["oos_mdd"], "oos_sharpe": r["oos_sharpe"],
            "oos_calmar": r["oos_calmar"], "full_cagr": r["full_cagr"], "full_mdd": r["full_mdd"]}


def _print(rows):
    for r in rows:
        print(f"  {r['name']:26} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar'] or 0:+.3f} | "
              f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh={r['oos_sharpe'] or 0:+.3f} "
              f"C={r['oos_calmar'] or 0:+.3f}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="floor", choices=["floor", "ladder", "grid"])
    ap.add_argument("--score", default="_score_icw_small.npy")
    ap.add_argument("--out-json", default="")
    a = ap.parse_args()

    ctx = Ctx(a.score)
    rows = []
    if a.stage == "floor":
        for off in (0.0, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5):
            rows.append(_row(f"floor{int(off*100):02d}", ctx.eval_weights(w_floor(off))))
    elif a.stage == "ladder":
        for thr in (0.50, 0.55, 0.60):
            for deep in (0.40, 0.45, 0.50):
                if deep >= thr:
                    continue
                for off1 in (0.3, 0.4, 0.5):
                    for off2 in (0.0, 0.1, 0.15, 0.2, 0.3):
                        if off2 >= off1:
                            continue
                        rows.append(_row(f"lad t{int(thr*100)} d{int(deep*100)} o{int(off1*100)}/{int(off2*100)}",
                                         ctx.eval_weights(w_ladder(thr, off1, deep, off2))))
    else:
        for thr in (0.55, 0.60):
            for off1 in (0.4, 0.5):
                for off2 in (0.1, 0.2):
                    for mom in (-0.05, 0.0, 0.05):
                        rows.append(_row(f"mom t{int(thr*100)} o{int(off1*100)}/{int(off2*100)} m{mom:+.2f}",
                                         ctx.eval_weights(w_ladder_mom(thr, off1, 0.45, off2, mom))))
        for tv in (0.06, 0.08, 0.10, 0.12):
            rows.append(_row(f"vol{int(tv*100)}", ctx.eval_weights(w_voltarget_cap(tv))))

    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    _print(rows)
    if a.out_json:
        p = BRIDGE / a.out_json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "generated_at": datetime.now(UTC).astimezone().isoformat(),
            "stage": a.stage, "score": a.score, "m_pos": M_POS, "thr": THR,
            "is": [IS_START, IS_END], "oos": [OOS_START, OOS_END],
            "cost_round_trip": COST_RATE, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
        cp = p.with_suffix(".csv")
        with cp.open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            wr.writeheader()
            wr.writerows(rows)
        print(f"[out] {p} + {cp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
