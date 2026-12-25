"""R18-1：查清 2010-2018 D 段 −2.87% / MDD −52.9% 的根因（数据 / 策略 / 市场 三选一或组合）。

做法（不改判据，沿用 r17_d_backtest 的同一套打分/闸门/持仓/成本）：
  1) 逐年拆 2010-2018（+ 2019-2026 作对照）：策略 5-offset 均值 CAGR / MDD / 年均暴露；
  2) 同期间 813 等权基准（adaptive_lab 定义的 same 宇宙、5 相位、20 日调仓、成本 0.0014）；
  3) 消融：去闸门（w=1）vs 带闸门，判断是「选股腿」还是「市场闸门」；
  4) 数据核对：每年 150 最小市值候选池的实际人数、score 覆盖、因子非空率、ret 覆盖。

输出: out/r18_d_rootcause.json
用法: ../backend/.venv/bin/python scripts/r18_d_rootcause.py
"""
# ruff: noqa: N812
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import r17_d_backtest as R  # noqa: E402
from adaptive_lab import load_pool_mask  # noqa: E402
from backtest_signals import simulate  # noqa: E402

OUT = BRIDGE / "out"
YEARS = [str(y) for y in range(2010, 2027)]


def year_metrics(p: np.ndarray, dates: np.ndarray, y: str) -> dict:
    sel = (np.char.startswith(dates.astype(str), y))
    x = p[sel]
    if x.size < 20:
        return {"cagr": None, "mdd": None, "sharpe": None}
    nav = np.empty(x.size + 1)
    nav[0] = 1.0
    np.cumprod(1.0 + x, out=nav[1:])
    mdd = float((nav / np.maximum.accumulate(nav) - 1.0).min())
    cagr = float(nav[-1] ** (252.0 / x.size) - 1.0) if nav[-1] > 0 else None
    sd = float(np.std(x, ddof=1))
    return {"cagr": cagr, "mdd": mdd, "sharpe": float(np.mean(x) / sd * np.sqrt(252)) if sd > 0 else None}


def main() -> int:
    dates, symbols = R.load_axes()
    close, mv = R.load_matrices(dates, symbols)
    score = np.load(OUT / "_d_score_icw_w20_ext.npy")
    br, mom = R.load_gate(dates)
    w = R.gate_w(br, mom)
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    vol = R.stock_vol(ret, 60)
    xret = np.where(np.isnan(ret), 0.0, ret)

    # 策略 5 相位组合日收益（与 r17_d_backtest 同口径）
    outs, outs_raw = [], []
    for k in R.OFFSETS:
        wmat, cd = R.build_weight(score, k, 50, vol)
        port = (wmat * xret).sum(axis=1)
        port[cd] -= R.COST
        o = np.zeros_like(port)
        o[1:] = port[1:] * w[:-1]
        o = o - R.COST * np.abs(np.diff(np.r_[1.0, w]))
        outs.append(o)
        outs_raw.append(port)
    outs = np.array(outs)
    outs_raw = np.array(outs_raw)

    # 813 等权基准（5 相位，20 日调仓，成本 0.0014）
    pm = load_pool_mask(dates, symbols)
    hit = np.zeros_like(ret, dtype=bool)
    hit[:, pm] = True
    bench = []
    for k in R.OFFSETS:
        bp, _ = simulate(ret, hit, k, 20, 10 ** 9, tranche=20)
        bench.append(bp)
    bench = np.array(bench)

    w_yearly = {}
    for y in YEARS:
        sel = np.char.startswith(dates.astype(str), y)
        w_yearly[y] = float(np.mean(w[sel])) if sel.any() else None

    table = {}
    for y in YEARS:
        row = {"strategy": {}, "benchmark_813": {}, "strategy_nogate": {}}
        for tag, arr in (("strategy", outs), ("benchmark_813", bench), ("strategy_nogate", outs_raw)):
            ms = [year_metrics(arr[i], dates, y) for i in range(5)]
            c = [m["cagr"] for m in ms if m["cagr"] is not None]
            d = [m["mdd"] for m in ms if m["mdd"] is not None]
            row[tag] = {"cagr": float(np.mean(c)) if c else None,
                        "mdd": float(np.mean(d)) if d else None}
            if tag == "strategy":
                row["per_offset_cagr"] = [m["cagr"] for m in ms]
        row["exposure_mean"] = w_yearly[y]
        table[y] = row

    # 数据核对：每年候选数（score 有限）/ 有市值标的数 / 因子非空率
    cov = {}
    for y in YEARS:
        sel = np.char.startswith(dates.astype(str), y)
        sc = score[sel]
        cov[y] = {
            "days": int(sel.sum()),
            "mean_candidates": float(np.isfinite(sc).sum(axis=1).mean()),
            "days_with_any_score": int((np.isfinite(sc).sum(axis=1) > 0).sum()),
            "mv_nonnull_per_day": float(np.isfinite(mv[sel]).sum(axis=1).mean()),
            "ret_finite_per_day": float(np.isfinite(ret[sel]).sum(axis=1).mean()),
        }

    # 汇总
    d_years = [y for y in YEARS if int(y) <= 2018]
    neg = [y for y in d_years if (table[y]["strategy"]["cagr"] or 0) < 0]
    neg_b = [y for y in d_years if (table[y]["benchmark_813"]["cagr"] or 0) < 0]
    beat = [y for y in d_years
            if (table[y]["strategy"]["cagr"] or -9) > (table[y]["benchmark_813"]["cagr"] or -9)]
    seg_bench = {}
    for tag, arr in (("benchmark_813", bench), ("strategy", outs), ("strategy_nogate", outs_raw)):
        ms = [R.metrics(arr[i], dates, *R.DSEG) for i in range(5)]
        seg_bench[tag] = R.agg(ms)

    res = {
        "round": "R18",
        "item": "1 D 段 2010-2018 根因（数据 / 策略 / 市场）",
        "segments": {"dseg": seg_bench},
        "yearly": table,
        "coverage": cov,
        "summary": {
            "d_years": d_years,
            "strategy_neg_years": neg,
            "benchmark_neg_years": neg_b,
            "strategy_beats_bench_years": beat,
            "n_years": len(d_years),
        },
    }
    (OUT / "r18_d_rootcause.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({y: {k: (round(v, 3) if isinstance(v, float) else v)
                          for k, v in table[y]["strategy"].items() if k in ("cagr", "mdd")}
                      for y in d_years}, ensure_ascii=False))
    print(json.dumps({y: round(table[y]["benchmark_813"]["cagr"], 3) for y in d_years}, ensure_ascii=False))
    print("seg", json.dumps({k: {kk: round(vv, 4) for kk, vv in v.items() if vv is not None}
                             for k, v in seg_bench.items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
