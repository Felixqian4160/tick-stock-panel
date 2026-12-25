#!/usr/bin/env python3
"""修复版最优标准的月度收益序列保存 — 用于分年度归因分析"""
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
TOP_N = 20

BEST = {3: (0.03, 20), 6: (0.03, 6), 9: (0.05, 6), 12: (0.05, 15)}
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


def monthly_rets(L, thr, K):
    rows = {}
    for y in sorted(set(int(m[:4]) for m in months if "2015" <= m[:4] <= "2026")):
        p = LB_DIR / str(y) / f"lb{L}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p)
        for m in [m for m in months if m[:4] == str(y) and "2015-01" <= m <= "2026-06"]:
            sub_all = df.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))
            if sub_all.is_empty():
                continue
            d_first = sub_all["date"].min()          # 决策日 = 当月第 1 个交易日 (防前视)
            sub = sub_all.filter(pl.col("date") == d_first)
            syms = sub["symbol"].to_list()
            mat = np.full((len(syms), nF), np.nan, dtype=np.float32)
            have = set(sub.columns)
            for j, f in enumerate(F):
                if f in have:
                    mat[:, j] = sub[f].to_numpy().astype(np.float32)
            rows[m] = (syms, mat, d_first)
        del df
    res = {}
    for m, (syms, mat, d0) in rows.items():
        ti = M_IDX[m]
        win = MAT[ti - L:ti]
        nw = np.sum(np.isfinite(win), axis=0)
        mean = np.nanmean(win, axis=0)
        std = np.nanstd(win, axis=0)
        icir = np.abs(mean) / np.maximum(std, 1e-6)
        ok = np.isfinite(icir) & (nw >= L // 2) & (np.abs(mean) >= thr)
        order = np.argsort(-icir)
        picked = [q for q in order if ok[q]][:K]
        if not picked:
            res[m] = 0.0
            continue
        dirs = np.where(mean[picked] > 0, 1.0, -1.0)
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
        top_idx = np.argsort(-sc)[:TOP_N]
        pick = [syms[i] for i in top_idx if sc[i] > -998]
        if not pick:
            res[m] = 0.0
            continue
        rets = fwd_many(pick, d0)
        res[m] = float(np.mean(rets)) if len(rets) else 0.0
    return res


all_out = {}
for L, (thr, K) in BEST.items():
    r = monthly_rets(L, thr, K)
    all_out[str(L)] = {"thr": thr, "K": K, "monthly": r}
    arr = np.array(list(r.values()))
    chain = float(np.prod(1 + arr))
    print(f"L{L} thr{thr} K{K}: {len(r)}月, 链式 {chain*100:.0f}%, 年化 {chain**(12/len(arr))-1:.1%}", flush=True)

outp = OUT_DIR / "optimal_standard_monthly_series_20261121.json"
outp.write_text(json.dumps(all_out, ensure_ascii=False, indent=1))
print(f"→ {outp} ({time.time()-t0:.0f}s)", flush=True)