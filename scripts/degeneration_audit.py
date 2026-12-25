#!/usr/bin/env python3
"""Degeneration 审计 — 判断选股 alpha 是否来自真实因子选择 (L12 口径)

对照实验 (同 L12: 决策月 [t-12,t), 因子方向=mean符号, 截面百分位打分, top20, fwd21 净收益):
  D1_RANDOM_STOCK : 每期随机 20 只 (0 信息下限)
  D2_RANDOM_FACTOR: 随机选 K=20 因子池 (选股不来自 IC 排序)
  D3_REVERSE     : 选 ICIR 最差 20 个 (反向)
  D4_SPARSE      : 只用总有效月<=40 的 7 个稀疏因子 (验证 ICIR 爆表假 alpha)
  D5_ALL_POOL    : 全部 466 因子等权 (不加选择)
  D6_SHUFFLED    : ICIR 打乱 (破坏真实关系)
输出: data/research/multiperiod_funnel_20261121/degeneration_L12.csv
"""
import sys, json, time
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
L = 12
K = 20
DEC_START, DEC_END = "2015-01", "2026-06"
RNG = np.random.default_rng(42)

t0 = time.time()

# ---------- IC ----------
ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
nF = len(F)
MAT = wide.select(F).to_numpy().astype(float)
F_IDX = {f: i for i, f in enumerate(F)}

# 总有效月 (稀疏因子)
n_valid = np.sum(np.isfinite(MAT), axis=0)
sparse_idx = np.where(n_valid <= 40)[0]

dec_months = [m for m in months if DEC_START <= m <= DEC_END and M_IDX[m] - L >= 0]

# 预计算窗口 mean/std/有效月数
win_stat = {}
for m in dec_months:
    ti = M_IDX[m]
    win = MAT[ti - L:ti]
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    n_win = np.sum(np.isfinite(win), axis=0)
    valid = np.isfinite(mean)
    mean[~valid], std[~valid] = np.nan, np.nan
    n_win[~valid] = 0
    win_stat[m] = (mean, std, n_win)
print(f"决策月 {len(dec_months)}, 因子 {nF}", flush=True)

# ---------- 价格/fwd ----------
price_frames = []
for y in range(2014, 2027):
    p = PROJ / f"data/factor_values/{y}.parquet"
    if p.exists():
        price_frames.append(pl.read_parquet(p, columns=["symbol", "date", "open", "close"]))
px = pl.concat(price_frames).sort(["symbol", "date"])
px_by_sym = {}
for s in px["symbol"].unique().to_list():
    sub = px.filter(pl.col("symbol") == s)
    px_by_sym[s] = (sub["date"].to_list(), sub["open"].to_list(), sub["close"].to_list())


def fwd_ret(symbol, d):
    row = px_by_sym.get(symbol)
    if row is None:
        return None
    dates, opens, closes = row
    i = bisect_left(dates, d)
    if i >= len(dates) - 1 or dates[i] != d:
        return None
    o1, c21 = opens[i + 1], closes[i + 21] if i + 21 < len(dates) else None
    if o1 is None or c21 is None or o1 <= 0 or c21 <= 0:
        return None
    return c21 / o1 - 1.0 - COST


# ---------- 载入 lb12 截面 ----------
month_rows = {}
for y in sorted(set(int(m[:4]) for m in dec_months)):
    p = LB_DIR / str(y) / "lb12.parquet"
    if not p.exists():
        continue
    df = pl.read_parquet(p)
    for m in [m for m in dec_months if int(m[:4]) == y]:
        sub_all = df.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))
        if sub_all.is_empty():
            continue
        d_first = sub_all["date"].min()          # 决策日 = 当月第 1 个交易日 (防前视)
        sub = sub_all.filter(pl.col("date") == d_first)
        syms = sub["symbol"].to_list()
        mat = np.full((len(syms), nF), np.nan)
        have = set(sub.columns)
        for j, f in enumerate(F):
            if f in have:
                mat[:, j] = sub[f].to_numpy().astype(float)
        month_rows[m] = (syms, mat, d_first)
    del df
print(f"截面预取 {len(month_rows)} 月, {time.time()-t0:.0f}s", flush=True)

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


def score_and_pick(syms, mat, picked_idx, dirs):
    """picked_idx: 因子列号, dirs: ±1"""
    sub = mat[:, picked_idx]
    n_sym = sub.shape[0]
    scores = np.zeros(n_sym)
    cnts = np.zeros(n_sym)
    for j, fi in enumerate(picked_idx):
        col = sub[:, j]
        valid = np.isfinite(col)
        if not valid.any():
            continue
        r = np.zeros(valid.sum())
        ord_v = np.argsort(col[valid])
        r[ord_v] = np.arange(valid.sum()) / max(valid.sum() - 1, 1)
        pct = np.full(n_sym, np.nan)
        pct[valid] = r
        good = np.isfinite(pct)
        scores[good] += dirs[j] * pct[good]
        cnts[good] += 1
    with_cnt = cnts > 0
    sc = np.where(with_cnt, scores / np.maximum(cnts, 1), -999)
    top_idx = np.argsort(-sc)[:TOP_N]
    return [syms[i] for i in top_idx if sc[i] > -998]


def run_mode(mode):
    """返回每期收益数组"""
    outs = []
    for m in dec_months:
        if m not in month_rows:
            outs.append(0.0)
            continue
        syms, mat, d0 = month_rows[m]
        mean, std, n_win = win_stat[m]
        # 选择因子
        if mode == "D1_RANDOM_STOCK":
            pick_syms = RNG.choice(syms, size=min(TOP_N, len(syms)), replace=False)
            rets = fwd_many(list(pick_syms), d0)
            outs.append(float(np.mean(rets)) if len(rets) else 0.0)
            continue
        if mode == "D2_RANDOM_FACTOR":
            valid_f = np.where(np.isfinite(mean))[0]
            chosen = RNG.choice(valid_f, size=min(K, len(valid_f)), replace=False)
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D3_REVERSE":
            icir = np.abs(mean) / np.maximum(std, 1e-9)
            valid_f = np.where(np.isfinite(icir) & np.isfinite(mean))[0]
            order = np.argsort(icir[valid_f])   # 最差升序
            chosen = valid_f[order[:K]]
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D4_SPARSE":
            valid_s = [i for i in sparse_idx if np.isfinite(mean[i])]
            chosen = np.array(valid_s) if valid_s else np.array([0])
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D5_ALL_POOL":
            chosen = np.where(np.isfinite(mean))[0]
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D6_SHUFFLED":
            icir = np.abs(mean) / np.maximum(std, 1e-9)
            valid_f = np.where(np.isfinite(icir))[0]
            shuffled = RNG.permutation(len(valid_f))
            chosen = valid_f[shuffled[:K]]
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D0_OPTIMAL":
            icir = np.abs(mean) / np.maximum(std, 1e-9)
            valid_f = np.where(np.isfinite(icir) & np.isfinite(mean))[0]
            order = np.argsort(-icir[valid_f])
            chosen = valid_f[order[:K]]
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        elif mode == "D0_STRICT":
            # ICIR + 窗口内(12月)至少 6 个有效月, 排除稀疏占位因子
            icir = np.abs(mean) / np.maximum(std, 1e-9)
            n_win = win_stat[m][2]
            valid_f = np.where(np.isfinite(icir) & np.isfinite(mean) & (n_win >= 6))[0]
            if len(valid_f) < K:
                valid_f = np.where(np.isfinite(icir) & np.isfinite(mean))[0]
            order = np.argsort(-icir[valid_f])
            chosen = valid_f[order[:K]]
            dirs = np.where(mean[chosen] > 0, 1.0, -1.0)
        else:
            raise ValueError(mode)
        if len(chosen) == 0:
            outs.append(0.0)
            continue
        pick_syms = score_and_pick(syms, mat, chosen, dirs)
        if not pick_syms:
            outs.append(0.0)
            continue
        rets = fwd_many(pick_syms, d0)
        outs.append(float(np.mean(rets)) if len(rets) else 0.0)
    return np.array(outs)


MODES = ["D0_OPTIMAL", "D0_STRICT", "D1_RANDOM_STOCK", "D2_RANDOM_FACTOR", "D3_REVERSE",
         "D4_SPARSE", "D5_ALL_POOL", "D6_SHUFFLED"]
rows = []
for mode in MODES:
    arr = run_mode(mode)
    chain = float(np.prod(1.0 + arr))
    n = len(arr)
    rows.append({
        "mode": mode, "n_months": n,
        "chain": round(chain - 1, 4), "ann": round(chain ** (12.0 / n) - 1, 4),
        "mean_fwd": round(float(arr.mean()), 5), "median_fwd": round(float(np.median(arr)), 5),
        "hit_rate": round(float(np.mean(arr > 0)), 4), "pos_months": int((arr > 0).sum()),
    })
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)

out = OUT_DIR / "degeneration_L12.csv"
pl.DataFrame(rows).write_csv(out)
print(f"→ {out} ({time.time()-t0:.0f}s)", flush=True)