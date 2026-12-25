#!/usr/bin/env python3
"""L3 买入规则网格: 买入只数 × 权重模式 代理评估 (L3/thr0.07/K12/ICIR 固定)

维度:
  TOPN  : 买入只数 10/15/20/25/30
  权重   : equal    — 等权 (select 股票后 1/N)
           score    — 按最终得分(rank 0-1)线性加权
           topheavy — 得分>0.9 的股票权重 2x, 其余 1x (归一化)
评估口径与 sweep 一致: 每月首日截面 rank 打分, fwd21 净收益扣 0.5%,
  决策截面只取当月第 1 个交易日(防前视)。
输出: data/research/multiperiod_funnel_20261121/l3_buyrule_grid_proxy.csv
"""
import json, time
from bisect import bisect_left
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026.parquet"
LB_DIR = PROJ / "data/research/factor_matrix_lb"
OUT_DIR = PROJ / "data/research/multiperiod_funnel_20261121"
COST = 0.005
L = 3
THR = 0.07
K = 12
t0 = time.time()

ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
nF = len(F)
MAT = wide.select(F).to_numpy().astype(np.float64)
F_IDX = {f: i for i, f in enumerate(F)}


def select_topk(dec_month):
    ti = M_IDX[dec_month]
    win = MAT[ti - L:ti]
    nw = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    icir = np.abs(mean) / np.maximum(std, 1e-6)
    ok = np.isfinite(icir) & (nw >= 1) & (np.abs(mean) >= THR)
    order = np.argsort(-icir)
    pool = {}
    for i in order:
        if not ok[i]:
            continue
        pool[F[i]] = 'high' if mean[i] > 0 else 'low'
        if len(pool) >= K:
            break
    return pool


price_frames = []
for y in range(2014, 2027):
    p = PROJ / f"data/factor_values/{y}.parquet"
    if p.exists():
        price_frames.append(pl.read_parquet(p, columns=["symbol", "date", "open", "close"]))
px = pl.concat(price_frames).sort(["symbol", "date"])
px_by_sym = {}
for s, dd, oo, cc in px.iter_rows():
    px_by_sym.setdefault(s, [[], [], []])
    px_by_sym[s][0].append(dd); px_by_sym[s][1].append(oo); px_by_sym[s][2].append(cc)


def fwd_ret(symbol, d):
    row = px_by_sym.get(symbol)
    if row is None:
        return None
    dates, opens, closes = row
    i = bisect_left(dates, d)
    if i >= len(dates) - 1 or dates[i] != d:
        return None
    o1 = opens[i + 1]
    c21 = closes[i + 21] if i + 21 < len(dates) else None
    if o1 is None or c21 is None or o1 <= 0 or c21 <= 0:
        return None
    return c21 / o1 - 1.0 - COST


fwd_cache = {}
def fwd_many(syms, d):
    out = []
    for s in syms:
        k = (s, d)
        v = fwd_cache.get(k)
        if v is None:
            v = fwd_ret(s, d)
            fwd_cache[k] = v
        if v is not None:
            out.append(v)
    return np.array(out) if out else np.array([])


month_rows = {}
for y in range(2015, 2027):
    p = LB_DIR / str(y) / "lb3.parquet"
    if not p.exists():
        continue
    df = pl.read_parquet(p)
    for m in [m for m in months if m[:4] == str(y) and "2015-01" <= m <= "2026-06"]:
        sub_all = df.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))
        if sub_all.is_empty():
            continue
        d_first = sub_all["date"].min()
        sub = sub_all.filter(pl.col("date") == d_first)
        syms = sub["symbol"].to_list()
        mat = np.full((len(syms), nF), np.nan, dtype=np.float32)
        have = set(sub.columns)
        for j, f in enumerate(F):
            if f in have:
                mat[:, j] = sub[f].to_numpy().astype(np.float32)
        month_rows[m] = (syms, mat, d_first)
    del df
print(f"截面预取 {len(month_rows)} 月, {time.time()-t0:.0f}s", flush=True)


def run(topn, wmode):
    outs = []
    for m in month_rows:
        syms, mat, d0 = month_rows[m]
        pool = select_topk(m)
        picked = []
        dirs = []
        for fname, dd in pool.items():
            fi = F_IDX.get(fname)
            if fi is not None:
                picked.append(fi)
                dirs.append(1.0 if dd == 'high' else -1.0)
        if not picked:
            outs.append(0.0)
            continue
        sub_mat = mat[:, picked]
        ns = sub_mat.shape[0]
        scores = np.zeros(ns)
        cnts = np.zeros(ns)
        for j, fi in enumerate(picked):
            col = sub_mat[:, j]
            valid = np.isfinite(col)
            if not valid.any():
                continue
            rv = np.zeros(valid.sum())
            ov = np.argsort(col[valid])
            rv[ov] = np.arange(valid.sum())
            pct = np.full(ns, np.nan)
            pct[valid] = rv / max(valid.sum() - 1, 1)
            good = np.isfinite(pct)
            scores[good] += dirs[j] * pct[good]
            cnts[good] += 1
        with_cnt = cnts > 0
        sc = np.where(with_cnt, scores / np.maximum(cnts, 1), -999)
        order = np.argsort(-sc)
        picks = [(syms[i], sc[i]) for i in order if sc[i] > -998][:topn]
        if not picks:
            outs.append(0.0)
            continue
        pick_syms = [p[0] for p in picks]
        if wmode == 'equal':
            rets = fwd_many(pick_syms, d0)
            outs.append(float(np.mean(rets)) if len(rets) else 0.0)
        else:
            # 加权: 用当月每只股票的平均得分(截面百分位 rank of score)
            sc_arr = np.array([p[1] for p in picks])
            rv = np.empty(len(sc_arr))
            ordv = np.argsort(sc_arr)
            rv[ordv] = np.arange(len(sc_arr))
            w = rv / max(len(sc_arr) - 1, 1)
            if wmode == 'topheavy':
                w = np.where(w > 0.9, 2.0, 1.0)
            w = w / w.sum()
            rets = []
            for i, s in enumerate(pick_syms):
                r = fwd_many([s], d0)
                if len(r):
                    rets.append(w[i] * r[0])
            outs.append(float(np.sum(rets)) if rets else 0.0)
    return np.array(outs)


TOPN_LIST = [10, 15, 20, 25, 30]
WMODES = ["equal", "score", "topheavy"]
results = []
for topn in TOPN_LIST:
    for wmode in WMODES:
        arr = run(topn, wmode)
        chain = float(np.prod(1 + arr))
        n = len(arr)
        ann = chain ** (12 / n) - 1
        nav = np.concatenate(([1.0], np.cumprod(1 + arr)))
        peak = np.maximum.accumulate(nav)
        dd = nav / peak - 1
        max_dd = float(dd.min())
        calmar = ann / abs(max_dd) if max_dd < 0 else float("nan")
        results.append({
            "topn": topn, "wmode": wmode, "ann": round(ann, 4),
            "chain": round(chain - 1, 4), "max_dd": round(max_dd, 4),
            "calmar": round(calmar, 4), "mean_fwd": round(float(arr.mean()), 5),
            "pos_months": int((arr > 0).sum()), "n_months": n,
        })
        print(f"topn={topn} w={wmode}: ann {ann*100:+.1f}% MDD {max_dd*100:.1f}% Calmar {calmar:.3f}", flush=True)

out_csv = OUT_DIR / "l3_buyrule_grid_proxy.csv"
pl.DataFrame(results).write_csv(out_csv)
print(f"→ {out_csv} ({time.time()-t0:.0f}s)", flush=True)