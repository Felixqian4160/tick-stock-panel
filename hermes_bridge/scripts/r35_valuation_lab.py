#!/usr/bin/env python
# ruff: noqa: B905, N806, RUF059
"""R35 估值数据路线：按 PREREG_VALUATION_R35.md 跑 H01–H10。

数据：data/research/r35_daily_basic/year=*.parquet（Tushare daily_basic，1927 交易日）
判据：预注册冻结，N=10，BH-FDR q=0.10，DSR(n_trials=10)，OOS Calmar ≥13.30，MDD ≥−6.02%
纪律：只做实现，不做选参；每条假设相对基线 C00 只改一个变量。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r35_valuation_lab.py
输出：hermes_bridge/out/r35_valuation_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    HOLD,
    IS_RANGE,
    OFFSETS,
    OOS_RANGE,
    bh_fdr,
    causal_ladder,
    deflated_sharpe,
    run_candidate,
    tstat,
    vol_matrix,
)
from r34_external_lab import mat_from_long, pct_rank  # noqa: E402


def nanmean_stack(arrs):
    """逐格 nanmean（全 NaN → NaN），不产 RuntimeWarning。"""
    a = np.stack(arrs)
    cnt = np.isfinite(a).sum(0)
    s = np.nansum(a, axis=0)
    return np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan)


def blend(a, b, wa=0.5):
    """按 pct rank 合成；wa 为 a 的权重。

    **宇宙一致性（PREREG §7）**：a 为 NaN（不在 baseline 宇宙）→ 结果必须 NaN，
    不能被 b 把宇宙从 ~41 只扩到 ~1249 只（旧实现犯过，H01/H02 结果因此完全同值）。
    """
    ra, rb = pct_rank(a), pct_rank(b)
    ok = np.isfinite(ra)
    out = np.full(ra.shape, np.nan)
    both = ok & np.isfinite(rb)
    only_a = ok & ~np.isfinite(rb)
    out[both] = wa * ra[both] + (1 - wa) * rb[both]
    out[only_a] = ra[only_a]
    return out


def restrict(score: np.ndarray, universe: np.ndarray) -> np.ndarray:
    """把 score 限制在 universe 内（外面全部 NaN）。"""
    return np.where(universe, score, np.nan)


def load_daily_basic(dates: np.ndarray, syms: np.ndarray) -> pl.DataFrame:
    files = sorted((DATA / "research" / "r35_daily_basic").glob("year=*.parquet"))
    if not files:
        raise FileNotFoundError("先运行 r35_fetch_daily_basic.py")
    df = pl.concat([pl.read_parquet(f) for f in files], how="diagonal_relaxed")
    df = df.with_columns(pl.col("date").cast(pl.String))
    df = df.filter(pl.col("date").is_in(dates.tolist()) & pl.col("symbol").is_in(syms.tolist()))
    return df.unique(subset=["date", "symbol"], keep="last")


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    db = load_daily_basic(dates, syms)
    print(f"daily_basic rows={db.height} | cols={len(db.columns)}", flush=True)

    def g(col):
        return mat_from_long(db, dates, syms, col)

    pe = g("pe_ttm")
    pb = g("pb")
    ps = g("ps_ttm")
    dv = g("dv_ttm")
    trf = g("turnover_rate_f")
    tmv = g("total_mv")

    ep = np.where(np.isfinite(pe) & (pe > 0), 1.0 / np.maximum(pe, 1e-9), np.nan)
    bp = np.where(np.isfinite(pb) & (pb > 0), 1.0 / np.maximum(pb, 1e-9), np.nan)
    sp = np.where(np.isfinite(ps) & (ps > 0), 1.0 / np.maximum(ps, 1e-9), np.nan)

    val = nanmean_stack([pct_rank(ep), pct_rank(bp), pct_rank(sp)])
    div = pct_rank(dv)
    lturn = pct_rank(-trf)
    size = pct_rank(-np.log(np.where(np.isfinite(tmv) & (tmv > 0), tmv, np.nan)))

    print("val/div/lturn/size 覆盖:",
          {k: round(float(np.isfinite(v).mean() * 100), 2)
           for k, v in [("val", val), ("div", div), ("lturn", lturn), ("size", size)]}, flush=True)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    base_rank = pct_rank(base_score)
    uni = np.isfinite(base_rank)
    leg_vd = nanmean_stack([pct_rank(val), pct_rank(div)])

    cands = [
        {"name": "H01_val_50", "desc": "估值腿 50/50", "score": blend(base_score, val, 0.5), "exposure": exp_dual},
        {"name": "H02_val_25", "desc": "估值腿 25/75", "score": blend(base_score, val, 0.75), "exposure": exp_dual},
        {"name": "H03_div_50", "desc": "股息腿 50/50", "score": blend(base_score, div, 0.5), "exposure": exp_dual},
        {"name": "H04_valdiv_50", "desc": "估值+股息合并 50/50", "score": blend(base_score, leg_vd, 0.5), "exposure": exp_dual},
        {"name": "H05_lturn_50", "desc": "低换手腿 50/50", "score": blend(base_score, lturn, 0.5), "exposure": exp_dual},
        {"name": "H06_size_50", "desc": "小市值腿 50/50", "score": blend(base_score, size, 0.5), "exposure": exp_dual},
        {"name": "H07_pure_val", "desc": "纯估值（无价量）", "score": val, "exposure": exp_dual},
        {"name": "H08_val_gate", "desc": "估值闸门：剔除 val<0.2 的 20%",
         "score": np.where(np.isfinite(val) & (val >= 0.2), base_score, np.nan), "exposure": exp_dual},
        {"name": "H09_three_val_div", "desc": "三腿等权 价量+估值+股息",
         "score": restrict(nanmean_stack([base_rank, pct_rank(val), pct_rank(div)]), uni),
         "exposure": exp_dual},
        {"name": "H10_three_val_lturn", "desc": "三腿等权 价量+估值+低换手",
         "score": restrict(nanmean_stack([base_rank, pct_rank(val), pct_rank(lturn)]), uni),
         "exposure": exp_dual},
    ]

    data = {"ret": ret, "dates": dates}
    vol = vol_matrix(ret, 60)
    base_res = run_candidate({"name": "C00_baseline", "desc": "基线（同 R29 C00）",
                              "score": base_score, "exposure": exp_dual}, data, vol)
    print(f"C00 OOS {base_res['oos']['cagr']*100:.2f}% / MDD {base_res['oos']['mdd']*100:.2f}% "
          f"/ Calmar {base_res['oos']['calmar']:.3f}", flush=True)

    results = []
    for c in cands:
        r = run_candidate(c, data, vol)
        results.append(r)
        print(f"{r['name']:22s} OOS CAGR {r['oos']['cagr']*100:7.2f}% "
              f"MDD {r['oos']['mdd']*100:7.2f}% Calmar {r['oos']['calmar']:6.3f}", flush=True)

    n_trials = len(results)
    pvals = []
    for r in results:
        _, p = tstat(r["oos_daily_mean"] - base_res["oos_daily_mean"])
        pvals.append(p)
    sig_bh = bh_fdr(pvals, q=0.10)
    for r, p, s in zip(results, pvals, sig_bh):
        r["vs_base_oos_p"] = float(p)
        r["sig_bh_q0.10"] = bool(s)
        r["dsr"] = deflated_sharpe(r["oos_daily_mean"], n_trials)

    payload = {
        "prereg": "hermes_bridge/PREREG_VALUATION_R35.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r35_valuation_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r35_valuation_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
