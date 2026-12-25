#!/usr/bin/env python3
"""L3 续持规则对比 — 真实连续调仓模拟 (quant_33 / top10 / score加权 / 21日持有)

对比两种续持:
  reroll : 每期强制清仓重选 (每次买卖都付成本) = 现代理口径
  hold   : 下期未入选→卖出; 再次选入→继续持有 (只在新买卖时付成本)

模拟模型 (简化但因果):
  每月决策日 d0 选 top10; 连续 N 个调仓期, 每期持仓重叠继承;
  收益 = 持仓股票从 d0 到下期决策日 d1 的持有收益 (close[d1]/open[d0]-1)
        - 买入成本(该期新买入股票) - 卖出成本(该期卖出的股票)
  停牌/缺失: 用持有日到期的实际收益; 无法取数则记 0
输出: data/research/multiperiod_funnel_20261121/l3_holdrule_proxy.csv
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
COST = 0.005  # 单边成本 0.25%*2 (买卖各 0.25%)
L = 3
K = 8
TOPN = 10
QUANT = 0.33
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

# 决策月(有截面数据的)
def all_months():
    return [m for m in months if "2015-01" <= m <= "2026-06" and m in month_rows]


def select_pool(dec_month):
    ti = M_IDX[dec_month]
    win = MAT[ti - L:ti]
    nw = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    icir = np.abs(mean) / np.maximum(std, 1e-6)
    ok = np.isfinite(icir) & (nw >= 1)
    aic = np.abs(mean)
    vals = np.sort(aic[ok])
    if len(vals) == 0:
        return {}
    cut = vals[max(int(len(vals) * (1 - QUANT) - 1), 0)]
    keep = ok & (aic >= cut)
    order = np.argsort(-icir)
    pool = {}
    for i in order:
        if not keep[i]:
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


def price_at(symbol, d, field):
    row = px_by_sym.get(symbol)
    if row is None:
        return None
    dates = row[0]
    i = bisect_left(dates, d)
    if i >= len(dates) or dates[i] != d:
        return None
    return row[1 if field == 'open' else 2][i]


def holding_ret(symbol, d0, d1):
    """d0 买入(open) 到 d1 起始(open) 的持有收益; 无交易值则 NaN"""
    o0 = price_at(symbol, d0, 'open')
    o1 = price_at(symbol, d1, 'open')
    if o0 is None or o1 is None or o0 <= 0 or o1 <= 0:
        return None
    return o1 / o0 - 1.0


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


def top_picks(m):
    syms, mat, d0 = month_rows[m]
    pool = select_pool(m)
    picked = []
    dirs = []
    for fname, dd in pool.items():
        fi = F_IDX.get(fname)
        if fi is not None:
            picked.append(fi)
            dirs.append(1.0 if dd == 'high' else -1.0)
    if not picked:
        return []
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
    return [syms[i] for i in order if sc[i] > -998][:TOPN]


dm = [m for m in months if "2015-01" <= m <= "2026-06" and m in month_rows]
print(f"决策月 {len(dm)}, {time.time()-t0:.0f}s", flush=True)


def run_sim(rule):
    nav = 1.0
    prev_pos = []
    rets_period = []
    for idx in range(len(dm) - 1):
        m0, m1 = dm[idx], dm[idx + 1]
        d0 = month_rows[m0][2]
        d1 = month_rows[m1][2]
        picks = top_picks(m0)
        if not picks:
            if prev_pos:
                er = [holding_ret(s, d0, d1) for s in prev_pos]
                er = [x for x in er if x is not None]
                if er:
                    nav *= (1 + np.mean(er) - COST)
                    rets_period.append(np.mean(er) - COST)
            prev_pos = []
            continue
        if rule == 'reroll':
            rets = [holding_ret(s, d0, d1) for s in picks]
            rets = [x for x in rets if x is not None]
            if rets:
                nav *= (1 + np.mean(rets) - COST * 2)
                rets_period.append(np.mean(rets) - COST * 2)
            prev_pos = list(picks)
        else:
            keep = [s for s in prev_pos if s in picks]
            sold = [s for s in prev_pos if s not in picks]
            new = [s for s in picks if s not in prev_pos]
            rets_hold = [holding_ret(s, d0, d1) for s in prev_pos]
            rets_hold = [x for x in rets_hold if x is not None]
            gross = float(np.mean(rets_hold)) if rets_hold else 0.0
            turnover = (len(sold) + len(new)) / max(len(prev_pos) + len(new), 1)
            cost = COST * turnover
            nav *= (1 + gross - cost)
            rets_period.append(gross - cost)
            prev_pos = list(picks)
    return nav, np.array(rets_period)

navs = {}
for rule in ['reroll', 'hold']:
    nav, arr = run_sim(rule)
    n = len(arr)
    chain = nav - 1
    ann = nav ** (12.0 / n) - 1 if nav > 0 else -1
    navs[rule] = {"nav": nav, "ann": ann, "chain": chain, "n": n, "rets": arr.tolist()}
    print(f"{rule}: NAV {nav:.3f} 年化 {ann*100:+.1f}%  chain {chain*100:+.0f}%", flush=True)

outf = OUT_DIR / "l3_holdrule_proxy.json"
outf.write_text(json.dumps(navs, indent=2, ensure_ascii=False))
print(f"→ {outf} ({time.time()-t0:.0f}s)", flush=True)