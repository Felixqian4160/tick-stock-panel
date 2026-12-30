#!/usr/bin/env python3
"""R77 — 连续时间轴（2020-01-02→2026-12-11）上的候选指标 vs 沪深300。

输出 out/r77_nav_metrics.csv（每候选一行）：
  round,name,n,cagr,mdd,sharpe,calmar,hs_cagr,hs_mdd,hs_calmar,excess_cagr_pp,
  final_mult,hs_mult,excess_mult,oos_cagr,oos_mdd,oos_calmar（r52 参考）

用法：../backend/.venv/bin/python scripts/r77_nav_metrics.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _stats(nav: np.ndarray) -> tuple[float, float, float, float]:
    """nav 序列（起点 1.0 之前的首日已含首日收益）→ cagr, mdd, sharpe, calmar。"""
    n = len(nav)
    if n < 2:
        return (float("nan"),) * 4
    r = np.empty(n)
    r[0] = nav[0] - 1.0
    r[1:] = nav[1:] / nav[:-1] - 1.0
    cagr = float(nav[-1] ** (252.0 / n) - 1.0)
    peak = np.maximum.accumulate(nav)
    mdd = float(np.min(nav / peak - 1.0))
    sd = float(np.std(r, ddof=1))
    sharpe = float(np.mean(r) / sd * np.sqrt(252.0)) if sd > 0 else float("nan")
    calmar = cagr / abs(mdd) if mdd < 0 else float("nan")
    return cagr, mdd, sharpe, calmar


def main() -> int:
    df = pl.read_parquet(OUT / "r77_candidate_nav.parquet")
    hs = pl.read_csv(OUT / "r77_hs300.csv")
    hs_map = dict(zip(hs["date"].to_list(), hs["close"].to_list(), strict=True))
    try:
        slog = json.loads((OUT / "r52_search_log.json").read_text(encoding="utf-8"))
        oos = {c["name"]: c for c in slog.get("candidates", [])}
    except Exception:  # noqa: BLE001
        oos = {}

    rows = []
    for g in df.partition_by(["round", "name"], as_dict=False):
        rnd, nm = g["round"][0], g["name"][0]
        gg = g.sort("date")
        is_v = gg.filter(pl.col("window") == "is")["nav"].to_list()
        oos_v = gg.filter(pl.col("window") == "oos")["nav"].to_list()
        if not is_v or not oos_v:
            continue
        cont = np.asarray(is_v + [is_v[-1] * v for v in oos_v], dtype=float)
        dates = gg["date"].to_list()
        cl = [hs_map.get(d) for d in dates]
        first = next((c for c in cl if c), None)
        if not first:
            continue
        bench = np.asarray([c / first if c else np.nan for c in cl], dtype=float)
        # 缺失日用前值
        for i in range(1, len(bench)):
            if np.isnan(bench[i]):
                bench[i] = bench[i - 1]
        cagr, mdd, sharpe, calmar = _stats(cont)
        hs_cagr, hs_mdd, _, hs_calmar = _stats(bench)
        m = oos.get(nm, {})
        rows.append({
            "round": rnd, "name": nm, "n": len(cont),
            "cagr": round(cagr, 4), "mdd": round(mdd, 4), "sharpe": round(sharpe, 3),
            "calmar": round(calmar, 3),
            "hs_cagr": round(hs_cagr, 4), "hs_mdd": round(hs_mdd, 4),
            "hs_calmar": round(hs_calmar, 3),
            "excess_cagr_pp": round((cagr - hs_cagr) * 100, 2),
            "final_mult": round(float(cont[-1]), 3), "hs_mult": round(float(bench[-1]), 3),
            "excess_mult": round(float(cont[-1] / bench[-1]), 3),
            "oos_cagr": m.get("oos_cagr"), "oos_mdd": m.get("oos_mdd"),
            "oos_calmar": m.get("oos_calmar"),
        })

    out = pl.DataFrame(rows).sort("cagr", descending=True)
    out.write_csv(OUT / "r77_nav_metrics.csv")
    print(f"WROTE out/r77_nav_metrics.csv rows={out.height}")
    print(out.head(8).select(["name", "cagr", "mdd", "calmar", "hs_cagr", "excess_cagr_pp"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
