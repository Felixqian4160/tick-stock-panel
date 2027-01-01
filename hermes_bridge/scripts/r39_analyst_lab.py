#!/usr/bin/env python
# ruff: noqa: B905, E702, F841, N806, RUF059
"""R39 分析师研报路线：按 PREREG_ANALYST_R39.md 跑 H01–H10。

数据：data/research/r39_analyst/part.parquet（akshare stock_research_report_em，2017→今）
判据：预注册冻结，N=10，BH-FDR q=0.10，DSR(n_trials=10)，OOS Calmar ≥13.30，MDD ≥−6.02%
纪律：只做实现，不做选参；每条假设相对基线 C00 只改一个变量。

PIT：研报发布时刻未知 → 一律 T+1 生效（searchsorted side="right"），比「当天生效」更保守。
排除字段：2026/2027/2028-盈利预测-*（绝对年份命名，8.3% 非空，旧研报全 NaN）；
         近一月个股研报数（抓取时快照，恒 0）。二者均不可用于历史回测。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 backend/.venv/bin/python hermes_bridge/scripts/r39_analyst_lab.py
输出：hermes_bridge/out/r39_analyst_results.json
"""
from __future__ import annotations

import json
import sys
from datetime import date as _date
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
from r34_external_lab import pct_rank  # noqa: E402
from r35_valuation_lab import blend, nanmean_stack, restrict  # noqa: E402

# 东财评级 → 序数。空串/未知 = NaN（不得凭名字猜测）
RATING_SCORE = {
    "买入": 2.0, "增持": 1.0, "持有": 0.0, "中性": 0.0,
    "减持": -1.0, "卖出": -2.0,
}


def rating_ordinal(s: str) -> float:
    return RATING_SCORE.get((s or "").strip(), float("nan"))


def load_reports() -> pl.DataFrame:
    p = DATA / "research" / "r39_analyst" / "part.parquet"
    if not p.is_file():
        raise FileNotFoundError("先运行 r39_fetch_analyst.py")
    df = pl.read_parquet(p).with_columns(
        pl.col("rating").map_elements(rating_ordinal, return_dtype=pl.Float64).alias("r_score"),
        pl.col("date").str.slice(0, 10).alias("d"),
    )
    return df


def window_features(df: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
                    windows=(60,), rev_pair=(60, 180)):
    """构造 (T,N) 矩阵：评级均值、覆盖机构数、研报条数、评级修正。

    PIT：报告日 d 的报告在 `searchsorted(dates, d, side='right')` 起生效（T+1）。
    窗口按**生效索引**计的交易日宽度。
    """
    T, N = len(dates), len(syms)
    dts = np.array([_date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}

    out = {f"rating_mean_{w}": np.full((T, N), np.nan) for w in windows}
    out.update({f"n_inst_{w}": np.full((T, N), np.nan) for w in windows})
    out.update({f"n_rep_{w}": np.full((T, N), np.nan) for w in windows})
    out["rating_rev"] = np.full((T, N), np.nan)

    sub = df.sort(["symbol", "d"])
    for key, grp in sub.group_by(["symbol"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        dstr = grp["d"].to_numpy()
        rv = grp["r_score"].to_numpy().astype(float)
        inst = grp["inst"].to_numpy()
        rd = np.array([_date.fromisoformat(x) for x in dstr.tolist()])
        # 生效索引：第一个 > rd 的交易日 → T+1
        ei = np.searchsorted(dts, rd, side="right")
        ok = ei < T
        if not ok.any():
            continue
        ei, rv, inst = ei[ok], rv[ok], inst[ok]
        # 同一生效索引内保持输入顺序（稳定）
        order = np.argsort(ei, kind="stable")
        ei, rv, inst = ei[order], rv[order], inst[order]
        m = len(ei)

        # 累计：评级求和 + 有效样本数
        valid = np.isfinite(rv)
        cum = np.concatenate([[0.0], np.cumsum(np.where(valid, rv, 0.0))])
        cnt = np.concatenate([[0], np.cumsum(valid.astype(np.int64))])

        for w in windows:
            lo = np.searchsorted(ei, np.arange(T) - w + 1, side="left")
            hi = np.searchsorted(ei, np.arange(T), side="right")
            c = cnt[hi] - cnt[lo]
            s = cum[hi] - cum[lo]
            out[f"rating_mean_{w}"][:, i] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
            out[f"n_rep_{w}"][:, i] = np.where(hi > lo, (hi - lo).astype(float), np.nan)
            # 覆盖机构数：逐机构判断窗口内是否有事件
            uq = np.unique(inst)
            acc = np.zeros(T, dtype=np.int64)
            for u in uq:
                eiu = ei[inst == u]
                lo_u = np.searchsorted(eiu, np.arange(T) - w + 1, side="left")
                hi_u = np.searchsorted(eiu, np.arange(T), side="right")
                acc += (hi_u > lo_u).astype(np.int64)
            out[f"n_inst_{w}"][:, i] = np.where(hi > lo, acc.astype(float), np.nan)

        # 评级修正：近 rev_pair[0] 日均值 − [rev_pair[0], rev_pair[1]) 均值
        w1, w2 = rev_pair
        lo1 = np.searchsorted(ei, np.arange(T) - w1 + 1, side="left")
        hi1 = np.searchsorted(ei, np.arange(T), side="right")
        lo2 = np.searchsorted(ei, np.arange(T) - w2 + 1, side="left")
        hi2 = lo1  # [t-w2+1, t-w1]
        c1 = cnt[hi1] - cnt[lo1]; s1 = cum[hi1] - cum[lo1]
        c2 = cnt[hi2] - cnt[lo2]; s2 = cum[hi2] - cum[lo2]
        m1 = np.where(c1 > 0, s1 / np.maximum(c1, 1), np.nan)
        m2 = np.where(c2 > 0, s2 / np.maximum(c2, 1), np.nan)
        out["rating_rev"][:, i] = m1 - m2

    return out


def upgrade_event_mat(df: pl.DataFrame, dates: np.ndarray, syms: np.ndarray,
                      window: int = 20) -> np.ndarray:
    """评级上调事件：本次评级 > 该股上一份研报评级 → 事件后 window 个交易日窗口内记 1。

    PIT：事件生效索引 = searchsorted(dates, d, side='right')（T+1）。
    """
    T, N = len(dates), len(syms)
    dts = np.array([_date.fromisoformat(x) for x in dates.tolist()])
    si = {s: i for i, s in enumerate(syms.tolist())}
    M = np.full((T, N), np.nan)
    for key, grp in df.sort(["symbol", "d"]).group_by(["symbol"], maintain_order=True):
        i = si.get(key[0])
        if i is None:
            continue
        rv = grp["r_score"].to_numpy().astype(float)
        dstr = grp["d"].to_numpy()
        prev = np.concatenate([[np.nan], rv[:-1]])
        up = np.isfinite(rv) & np.isfinite(prev) & (rv > prev)
        if not up.any():
            continue
        rd = np.array([_date.fromisoformat(x) for x in dstr[up].tolist()])
        ei = np.searchsorted(dts, rd, side="right")
        for e in ei:
            if 0 <= e < T:
                M[e:min(e + window, T), i] = 1.0
    return M


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    base_score = np.load(OUT / "_score_icw_w20.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    T, N = ret.shape
    print(f"ret {ret.shape} | dates {dates[0]}->{dates[-1]}", flush=True)

    df = load_reports()
    print(f"reports rows={df.height} | symbols={df['symbol'].n_unique()} | "
          f"date {df['d'].min()}..{df['d'].max()}", flush=True)
    print("rating 取值分布:", df["rating"].value_counts().sort("count", descending=True)
          .head(8).to_dicts(), flush=True)

    feats = window_features(df, dates, syms)
    cov = {k: round(float(np.isfinite(v).mean() * 100), 2) for k, v in feats.items()}
    print("覆盖率(%):", cov, flush=True)

    rating = feats["rating_mean_60"]
    inst = feats["n_inst_60"]
    nrep = feats["n_rep_60"]
    rev = feats["rating_rev"]
    up_mat = upgrade_event_mat(df, dates, syms, 20)

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    base_rank = pct_rank(base_score)
    uni = np.isfinite(base_rank)

    r_rank = pct_rank(rating)
    i_rank = pct_rank(inst)
    intersect = np.where(np.isfinite(r_rank) & np.isfinite(i_rank)
                         & (r_rank >= 0.7) & (i_rank >= 0.7), base_score, np.nan)

    cands = [
        {"name": "H01_rating_50", "desc": "评级均值 60d 50/50", "score": blend(base_score, rating, 0.5), "exposure": exp_dual},
        {"name": "H02_rating_25", "desc": "评级均值 60d 25/75", "score": blend(base_score, rating, 0.75), "exposure": exp_dual},
        {"name": "H03_inst_50", "desc": "覆盖机构数 60d 50/50", "score": blend(base_score, inst, 0.5), "exposure": exp_dual},
        {"name": "H04_nrep_50", "desc": "研报条数 60d 50/50", "score": blend(base_score, nrep, 0.5), "exposure": exp_dual},
        {"name": "H05_rev_50", "desc": "评级修正 50/50", "score": blend(base_score, rev, 0.5), "exposure": exp_dual},
        {"name": "H06_pure_rating", "desc": "纯评级均值（无价量）", "score": rating, "exposure": exp_dual},
        {"name": "H07_pure_inst", "desc": "纯覆盖机构数（无价量）", "score": inst, "exposure": exp_dual},
        {"name": "H08_upgrade_ev", "desc": "评级上调事件后 20 日窗口", "score": up_mat, "exposure": exp_dual},
        {"name": "H09_three", "desc": "三腿 价量+评级+机构数",
         "score": restrict(nanmean_stack([base_rank, r_rank, i_rank]), uni), "exposure": exp_dual},
        {"name": "H10_intersect", "desc": "高评级∩高覆盖 交集", "score": intersect, "exposure": exp_dual},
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
        "prereg": "hermes_bridge/PREREG_ANALYST_R39.md",
        "n_trials": n_trials,
        "protocol": {"is": list(IS_RANGE), "oos": list(OOS_RANGE),
                     "offsets": list(OFFSETS), "hold": HOLD, "baseline": "C00 (同 R29)"},
        "data": {"reports_rows": df.height, "symbols": df["symbol"].n_unique(),
                 "date_min": df["d"].min(), "date_max": df["d"].max(),
                 "coverage_pct": cov,
                 "excluded": ["2026/2027/2028-盈利预测-*", "近一月个股研报数"]},
        "baseline": {"is": base_res["is"], "oos": base_res["oos"]},
        "results": [{k: v for k, v in r.items()
                     if k not in ("is_daily_mean", "oos_daily_mean")} for r in results],
        "correction": {"bh_q": 0.10,
                       "n_sig_raw_0.05": int(sum(p <= 0.05 for p in pvals)),
                       "n_sig_bh": int(sum(sig_bh)),
                       "note": "BH-FDR q=0.10；DSR n_trials=10"},
    }
    (OUT / "r39_analyst_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r39_analyst_results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
