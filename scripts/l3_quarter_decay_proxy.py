#!/usr/bin/env python3
"""L3 因子池: 静态年度池 vs 季度衰减复核 — 代理评估对比

静态   : 每年年初(1月)用前3月IC选 thr0.07/ICIR top12, 全年不变
复核   : 每年年初选12, 每季度初(4/7/10月)检查: 池中因子前3月|IC|均值
         < 保留线 → 剔除 (不新增); 保留线=入选线(0.07) 或 半线(0.035)
评估口径: 与 sweep 相同 — 每月初截面 rank 打分 top20 等权, fwd21 净收益(扣0.5%)
输出: data/research/multiperiod_funnel_20261121/l3_quarter_decay_proxy.json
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
TOP_N = 20
L = 3
THR = 0.07
K = 12
t0 = time.time()

# ---------- IC 宽表 ----------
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

def window_stat(dec_month, L):
    ti = M_IDX[dec_month]
    win = MAT[ti - L:ti]
    nw = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    icir = np.abs(mean) / np.maximum(std, 1e-6)
    mean[~np.isfinite(mean)] = np.nan
    return mean, icir, nw

def select_topk(dec_month, L, thr, K):
    """按窗口 IC 选因子: |IC|>=thr, ICIR 降序 topK, 返回 {factor: direction}"""
    mean, icir, nw = window_stat(dec_month, L)
    ok = np.isfinite(icir) & (nw >= L // 2) & (np.abs(mean) >= thr)
    order = np.argsort(-icir)
    pool = {}
    for i in order:
        if not ok[i]:
            continue
        pool[F[i]] = 'high' if mean[i] > 0 else 'low'
        if len(pool) >= K:
            break
    return pool

# ---------- 价格 fwd ----------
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
    if row is None: return None
    dates, opens, closes = row
    i = bisect_left(dates, d)
    if i >= len(dates) - 1 or dates[i] != d: return None
    o1 = opens[i + 1]
    c21 = closes[i + 21] if i + 21 < len(dates) else None
    if o1 is None or c21 is None or o1 <= 0 or c21 <= 0: return None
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

# ---------- 加载 lb3 截面 (只取每月首个交易日) ----------
month_rows = {}
for y in range(2015, 2027):
    p = LB_DIR / str(y) / "lb3.parquet"
    if not p.exists(): continue
    df = pl.read_parquet(p)
    for m in [m for m in months if m[:4] == str(y) and '2015-01' <= m <= '2026-06']:
        sub_all = df.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))
        if sub_all.is_empty(): continue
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

def evaluate(pool_provider):
    """pool_provider(dec_month) -> {factor: direction}, 每月决策"""
    arr_all = []
    for m in month_rows:
        syms, mat, d0 = month_rows[m]
        pool = pool_provider(m)
        picked = []
        dirs = []
        for fname, dd in pool.items():
            fi = F_IDX.get(fname)
            if fi is not None:
                picked.append(fi); dirs.append(1.0 if dd == 'high' else -1.0)
        if not picked:
            arr_all.append(0.0); continue
        sub_mat = mat[:, picked]
        ns = sub_mat.shape[0]
        scores = np.zeros(ns); cnts = np.zeros(ns)
        for j, fi in enumerate(picked):
            col = sub_mat[:, j]
            valid = np.isfinite(col)
            if not valid.any(): continue
            rv = np.zeros(valid.sum())
            ov = np.argsort(col[valid]); rv[ov] = np.arange(valid.sum())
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
            arr_all.append(0.0); continue
        rets = fwd_many(pick, d0)
        arr_all.append(float(np.mean(rets)) if len(rets) else 0.0)
    return np.array(arr_all)

# ---------- 模式 1: 静态年度池 ----------
def static_pool(dec_month):
    y = int(dec_month[:4])
    if y not in static_cache:
        static_cache[y] = select_topk(f"{y-1}-12", L, THR, K)
    return static_cache[y]

# ---------- 模式 2: 季度复核 (保留线可配) ----------
def make_quarter_decay(keep_line):
    cache = {}
    def provider(dec_month):
        y = int(dec_month[:4])
        q = (int(dec_month[5:7]) - 1) // 3  # 0,1,2,3
        key = (y, q)
        if key in cache:
            return cache[key]
        if q == 0:
            pool = select_topk(f"{y-1}-12", L, THR, K)
        else:
            # 继承上季度池, 剔除 |IC|(前3月) < keep_line 的因子
            prev = cache.get((y, q - 1))
            if prev is None:
                prev = select_topk(f"{y-1}-12", L, THR, K)
            pool = {}
            mean, _, _ = window_stat(month_of_quarter(y, q, months), L)
            for fname, dd in prev.items():
                fi = F_IDX.get(fname)
                if fi is not None and np.isfinite(mean[fi]) and abs(mean[fi]) >= keep_line:
                    pool[fname] = dd
        cache[key] = pool
        return pool
    return provider

def month_of_quarter(year, q, months):
    """季度首月: q0->01, q1->04, q2->07, q3->10"""
    mm = {0: '01', 1: '04', 2: '07', 3: '10'}[q]
    cand = f"{year}-{mm}"
    # 用该月存在的决策月 (若该月无决策月则用下一存在月)
    if cand in M_IDX:
        return cand
    for m in months:
        if m > cand:
            return m
    return cand

static_cache = {}
modes = {
    "static_year": static_pool,
    "decay_keep070": make_quarter_decay(0.07),
    "decay_keep050": make_quarter_decay(0.05),
    "decay_keep035": make_quarter_decay(0.035),
}
results = {}
for name, provider in modes.items():
    arr = evaluate(provider)
    chain = float(np.prod(1 + arr))
    n = len(arr)
    ann = chain ** (12 / n) - 1
    nav = np.concatenate(([1.0], np.cumprod(1 + arr)))
    peak = np.maximum.accumulate(nav)
    dd = nav / peak - 1
    max_dd = float(dd.min())
    calmar = ann / abs(max_dd) if max_dd < 0 else float("nan")
    results[name] = {
        "ann": round(ann, 4), "chain": round(chain - 1, 4),
        "max_dd": round(max_dd, 4), "calmar": round(calmar, 4),
        "mean_fwd": round(float(arr.mean()), 5), "pos_months": int((arr > 0).sum()),
        "n_months": n,
    }
    print(f"{name}: ann {ann*100:+.2f}%  chain {chain*100-100:+.0f}%  MDD {max_dd*100:.1f}%  "
          f"Calmar {calmar:.3f}  pos {int((arr>0).sum())}/{n}", flush=True)

# 季度复核剔除的因子数量统计
print("\n=== 季度复核剔除数量 (保留线0.05) ===")
prov = make_quarter_decay(0.05)
for y in range(2016, 2027):
    sizes = []
    for q in range(4):
        pool = prov(f"{y}-{'01' if q==0 else '04' if q==1 else '07' if q==2 else '10'}")
        sizes.append(len(pool))
    print(f"  {y}: Q1={sizes[0]} Q2={sizes[1]} Q3={sizes[2]} Q4={sizes[3]}")

OUT_DIR.joinpath("l3_quarter_decay_proxy.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
print(f"\n→ 已存 l3_quarter_decay_proxy.json ({time.time()-t0:.0f}s)")