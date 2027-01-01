"""第五轮：组合级降险闸门（drawdown ladder + 市场崩盘闸）扫描。

目标：把 IS（2020-2024）MDD 压到档位要求（A: 8%）以下，同时保持 IS CAGR 尽量高。
选参只用 IS；OOS 仅评估。

用法:
  ../backend/.venv/bin/python scripts/r5_gate.py --stage is     # IS 扫描
  ../backend/.venv/bin/python scripts/r5_gate.py --stage grid --out-json out/r5_gate.json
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

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_exposure import M_POS, OUT, THR, Ctx  # noqa: E402
from regime_core import FV_DIR, YEARS  # noqa: E402

MKT_CACHE = OUT / "_r5_mkt5.npy"


def market_5d(dates: np.ndarray) -> np.ndarray:
    """全市场等权 5 日累计收益（因果：只用 t 日及以前）。"""
    if MKT_CACHE.is_file():
        return np.load(MKT_CACHE)
    acc = {}
    for y in YEARS:
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["date", "mkt_ret_1d"])
        g = df.group_by("date").agg(pl.col("mkt_ret_1d").first().alias("r"))
        for d, r in g.iter_rows():
            if r is not None:
                acc[str(d)] = float(r)
    r = np.array([acc.get(str(d), np.nan) for d in dates])
    nav = np.cumprod(1 + np.nan_to_num(r))
    m5 = np.full(r.size, np.nan)
    for t in range(5, r.size):
        m5[t] = nav[t] / nav[t - 5] - 1.0
    np.save(MKT_CACHE, m5)
    return m5


class GateCtx(Ctx):
    def __init__(self, score_path: str, m_pos: int = M_POS):
        super().__init__(score_path, m_pos)
        self.m5 = market_5d(self.dates)

    def eval_weights(self, wfunc) -> dict:
        per = {"is": [], "oos": [], "full": []}
        for k in (0, 1, 2, 3, 4):
            port = self.raw[k]
            br = np.r_[np.nan, self.breadth[:-1]]
            ctx = {"breadth": br, "port": port, "m5": np.r_[np.nan, self.m5[:-1]],
                   "dd": self.dd(port), "vol20": self.vol20(port)}
            w = np.clip(wfunc(ctx), 0.0, 1.0)
            dw = np.abs(np.diff(np.r_[1.0, w]))
            po = apply_exposure(port, w) - COST_RATE * dw
            per["is"].append(metrics(po, self.dates, "2020-01-01", "2024-12-31"))
            per["oos"].append(metrics(po, self.dates, "2025-01-01", "2026-12-16"))
            per["full"].append(metrics(po, self.dates, "2020-01-01", "2026-12-16"))
        out = {}
        for tag in ("is", "oos", "full"):
            for f in ("cagr", "mdd", "sharpe"):
                v = [x[f] for x in per[tag] if x[f] is not None and x[f] == x[f]]
                out[f"{tag}_{f}"] = float(np.mean(v)) if v else None
            c, m = out[f"{tag}_cagr"], out[f"{tag}_mdd"]
            out[f"{tag}_calmar"] = (c / abs(m)) if (c is not None and m not in (None, 0)) else None
        return out


def w_gate(thr, off1, deep, off2, d1, l1, d2, l2, crash):
    """breadth 两级底仓 + 组合自身回撤两级降险 + 市场 5 日崩盘闸。"""
    def f(ctx):
        b = ctx["breadth"]
        w = np.where(b > thr, 1.0, np.where(b > deep, off1, off2))
        dd = ctx["dd"]
        w = np.where(dd > d2, np.minimum(w, l2), np.where(dd > d1, np.minimum(w, l1), w))
        if crash is not None:
            w = np.where(np.nan_to_num(ctx["m5"], nan=0.0) < crash, 0.0, w)
        return w
    return f


def w_ddonly(d1, l1, d2, l2, d3, l3):
    """纯回撤阶梯（不含 breadth）。"""
    def f(ctx):
        dd = ctx["dd"]
        return np.where(dd > d3, l3, np.where(dd > d2, l2, np.where(dd > d1, l1, 1.0)))
    return f


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="grid", choices=["is", "grid"])
    ap.add_argument("--score", default="_score_icw_w20.npy")
    ap.add_argument("--out-json", default="out/r5_gate.json")
    a = ap.parse_args()

    ctx = GateCtx(a.score)
    rows = []

    def add(name, wf):
        r = ctx.eval_weights(wf)
        r["name"] = name
        rows.append(r)
        print(f"  {name:34} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} C={r['is_calmar'] or 0:+.3f} | "
              f"OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} Sh={r['oos_sharpe'] or 0:+.3f} "
              f"C={r['oos_calmar'] or 0:+.3f}", flush=True)

    # 纯回撤阶梯（不带 breadth）
    for d1, l1, d2, l2 in [(0.04, 0.5, 0.06, 0.25), (0.05, 0.5, 0.07, 0.25),
                           (0.03, 0.6, 0.05, 0.3), (0.06, 0.5, 0.08, 0.2)]:
        add(f"ddonly {d1:.0%}->{l1:.0%} {d2:.0%}->{l2:.0%}",
            w_ddonly(d1, l1, d2, l2, d2 * 1.5, 0.1))
    # breadth 两级 + 回撤阶梯
    for deep, off1, off2 in [(0.45, 0.4, 0.2), (0.45, 0.3, 0.15)]:
        for d1, l1, d2, l2 in [(0.04, 0.5, 0.06, 0.25), (0.05, 0.5, 0.07, 0.2),
                               (0.03, 0.5, 0.05, 0.2)]:
            add(f"br{THR:.0%}/{deep:.0%} {off1:.0%}/{off2:.0%} +dd {d1:.0%}->{l1:.0%} {d2:.0%}->{l2:.0%}",
                w_gate(THR, off1, deep, off2, d1, l1, d2, l2, None))
    # 加市场崩盘闸
    for crash in (-0.05, -0.06, -0.07):
        for d1, l1, d2, l2 in [(0.04, 0.5, 0.06, 0.25), (0.05, 0.5, 0.07, 0.2)]:
            add(f"br0.55/0.45 0.4/0.2 +dd {d1:.0%}->{l1:.0%} {d2:.0%}->{l2:.0%} crash{crash:.0%}",
                w_gate(THR, 0.4, 0.45, 0.2, d1, l1, d2, l2, crash))

    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    feas = [r for r in rows if r["is_mdd"] is not None and abs(r["is_mdd"]) <= 0.08]
    print(f"\n  IS MDD<=8% 可行 {len(feas)}/{len(rows)} 组")
    if feas:
        b = feas[0]
        print(f"  最优（IS MDD<=8% 下 IS Calmar 最高）: {b['name']} "
              f"IS {b['is_cagr']:+.4f}/{b['is_mdd']:+.4f} → OOS {b['oos_cagr']:+.4f}/{b['oos_mdd']:+.4f}")
    p = BRIDGE / a.out_json
    p.write_text(json.dumps({"generated_at": datetime.now(UTC).astimezone().isoformat(),
                             "score": a.score, "m_pos": M_POS, "rows": rows},
                            ensure_ascii=False, indent=2), encoding="utf-8")
    with p.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["name", "is_cagr", "is_mdd", "is_calmar", "oos_cagr", "oos_mdd", "oos_sharpe",
                "oos_calmar", "full_cagr", "full_mdd", "full_calmar"]
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
