#!/usr/bin/env python3
"""因子入选标准优化扫描器 — 对每个回看周期 L∈{3,6,9,12} 找最佳强势因子入选标准

入选标准维度:
  THR       |IC| 阈值 (min_abs_ic) : 0.00/0.02/0.03/0.04/0.05
  K        因子数量                : 6/9/12/15/20
  RANK     排序方式                : ic  (|mean_ic| 降序, 现状)
                                    icir(|mean_ic/mean_std| 降序, 更稳)
  STAB     稳定性过滤              : 0  (无)
                                    0.6(窗口内 IC 同号月份占比 ≥0.6)

评估(代理): 每月决策月 m 用 [m-L,m) IC 按标准选因子 → 方向=窗口 mean 符号 →
           m 月末在 lbL 库对选中因子做横截面百分位, 方向修正取均值 → top20 等权
           → 前向 21 日净收益(扣0.5%)。全期 2015-01~2026-06 连乘对比。

输出: data/research/multiperiod_funnel_20261121/admission_sweep_{L}.csv
"""
import json
import sys
import time
from bisect import bisect_left

import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026.parquet"
LB_DIR = PROJ / "data/research/factor_matrix_lb"
OUT_DIR = PROJ / "data/research/multiperiod_funnel_20261121"
COST = 0.005
TOP_N = 20
DEC_START, DEC_END = "2015-01", "2026-06"

L = int(sys.argv[1]) if len(sys.argv) > 1 else 3
t0 = time.time()

# 可选 CLI: python sweep_admission_criteria.py <L> [thr_list] [k_list]
#   例: python sweep_admission_criteria.py 3 "0,0.02,0.03,0.04,0.05" "6,9,12,15,20"
THRS_OVERRIDE = None
KS_OVERRIDE = None
if len(sys.argv) >= 3 and sys.argv[2].strip():
    THRS_OVERRIDE = [float(x) for x in sys.argv[2].split(",")]
if len(sys.argv) >= 4 and sys.argv[3].strip():
    KS_OVERRIDE = [int(x) for x in sys.argv[3].split(",")]

# ---------- 1. IC 宽表 ----------
ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic")).sort(["month", "factor"])
months = icc["month"].unique().sort().to_list()
M_IDX = {m: i for i, m in enumerate(months)}
wide = icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                 sort_columns=True).sort("month")
F = [c for c in wide.columns if c != "month"]
nF = len(F)
MAT = wide.select(F).to_numpy().astype(np.float64)  # [n_month, nF]
F_IDX = {f: i for i, f in enumerate(F)}

# 决策月列表 (窗口 [m-L, m) 必须完整落在 IC 范围内)
dec_months = [m for m in months if DEC_START <= m <= DEC_END]
valid_dec = []
for m in dec_months:
    ti = M_IDX[m]
    if ti - L >= 0:
        valid_dec.append(m)
dec_months = valid_dec
print(f"L={L}: {len(dec_months)} 决策月 ({dec_months[0]}~{dec_months[-1]}), "
      f"{nF} 因子, IC {months[0]}~{months[-1]}", flush=True)

# ---------- 2. 预计算每决策月每因子的窗口统计 (mean, std, pos_ratio, n_valid) ----------
win_stat = {}   # m -> (mean[nF], std[nF], pos_ratio[nF], n_valid[nF])
for m in dec_months:
    ti = M_IDX[m]
    win = MAT[ti - L:ti]
    n_valid = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    pos_ratio = np.nanmean(win > 0, axis=0)
    # 无有效数据的因子 NaN
    valid = np.isfinite(mean)
    mean[~valid], std[~valid], pos_ratio[~valid] = np.nan, np.nan, np.nan
    n_valid[~valid] = 0
    win_stat[m] = (mean, std, pos_ratio, n_valid)

# ---------- 3. 价格 fwd 收益 (复用漏斗脚本) ----------
price_frames = []
for y in range(2014, 2027):
    p = PROJ / f"data/factor_values/{y}.parquet"
    if p.exists():
        price_frames.append(pl.read_parquet(p, columns=["symbol", "date", "open", "close"]))
px = pl.concat(price_frames).sort(["symbol", "date"])
px_by_sym = {}
for s, dd, oo, cc in px.iter_rows():
    px_by_sym.setdefault(s, [[], [], []])
    px_by_sym[s][0].append(dd)
    px_by_sym[s][1].append(oo)
    px_by_sym[s][2].append(cc)
print(f"价格表: {len(px_by_sym)} 股, {time.time()-t0:.0f}s", flush=True)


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


# ---------- 4. 候选标准 ----------
THRS = THRS_OVERRIDE if THRS_OVERRIDE else [0.00, 0.02, 0.03, 0.04, 0.05]
KS = KS_OVERRIDE if KS_OVERRIDE else [6, 9, 12, 15, 20]
RANKS = ["ic", "icir"]
STABS = [0.0, 0.6]
cands = []
for thr in THRS:
    for k in KS:
        for rank in RANKS:
            for stab in STABS:
                cands.append((thr, k, rank, stab))
print(f"候选标准: {len(cands)}", flush=True)

# ---------- 5. 加载 lbL 库 (按年读取, 处理完释放) ----------

# 预取每个决策月的数据行 (symbol, date + 所有因子), 缓存截面矩阵 (float32 省内存)
# ⚠️ 必须只取当月末"决策日"单个交易日截面, 否则 rank 引入整月(含未来)数据 = 前视偏差
# 每年只读一次 parquet, 提取完该年所有决策月后立即释放, 避免整年 DataFrame 常驻 (单年约 715MB)
month_rows = {}   # month -> (symbols[], values matrix [n_sym, nF] float32, date)
for y in sorted(set(int(m[:4]) for m in dec_months)):
    p = LB_DIR / str(y) / f"lb{L}.parquet"
    if not p.exists():
        continue
    df = pl.read_parquet(p)
    ym = [m for m in dec_months if int(m[:4]) == y]
    for m in ym:
        sub_all = df.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))
        if sub_all.is_empty():
            continue
        d_first = sub_all["date"].min()          # 当月第 1 个交易日 = 决策日
        sub = sub_all.filter(pl.col("date") == d_first)
        syms = sub["symbol"].to_list()
        mat = np.full((len(syms), nF), np.nan, dtype=np.float32)
        have = set(sub.columns)
        for j, f in enumerate(F):
            if f in have:
                mat[:, j] = sub[f].to_numpy().astype(np.float32)
        month_rows[m] = (syms, mat, d_first)
    del df
print(f"预取决策月截面: {len(month_rows)} 个月, {time.time()-t0:.0f}s", flush=True)

# 跨月 fwd 缓存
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

# ---------- 6. 扫描 ----------
results = []
for ci, (thr, k, rank, stab) in enumerate(cands):
    chain = 1.0
    fwd_all = []
    hit = []
    n_success = 0
    for m in dec_months:
        if m not in month_rows:
            continue
        syms, mat, d0 = month_rows[m]
        mean, std, pr, nw = win_stat[m]
        if rank == "ic":
            score_f = np.abs(mean)
        else:
            score_f = np.abs(mean) / np.maximum(std, 1e-6)
        # 候选: 阈值 + 稳定性 + 有效月数门槛 (防稀疏因子 ICIR 爆表)
        ok = np.isfinite(score_f) & np.isfinite(mean) & (nw >= L // 2)
        if thr > 0:
            ok &= (np.abs(mean) >= thr)
        if stab > 0:
            ok &= (pr >= stab)
        if ok.sum() == 0:
            fwd_all.append(0.0)
            continue
        order = np.argsort(-score_f)
        picked = [q for q in order if ok[q]][:k]
        if not picked:
            fwd_all.append(0.0)
            continue
        # 打分: 方向修正截面百分位
        dirs = np.where(mean[picked] > 0, 1.0, -1.0)
        sub_mat = mat[:, picked]
        n_sym = sub_mat.shape[0]
        scores = np.zeros(n_sym)
        cnts = np.zeros(n_sym)
        for j, fi in enumerate(picked):
            col = sub_mat[:, j]
            valid = np.isfinite(col)
            if not valid.any():
                continue
            ranks_v = np.zeros(valid.sum())
            order_v = np.argsort(col[valid])
            ranks_v[order_v] = np.arange(valid.sum())
            pct = np.full(n_sym, np.nan)
            pct[valid] = ranks_v / max(valid.sum() - 1, 1)
            good = np.isfinite(pct)
            scores[good] += dirs[j] * pct[good]
            cnts[good] += 1
        with_cnt = cnts > 0
        sc = np.where(with_cnt, scores / np.maximum(cnts, 1), -999)
        top_idx = np.argsort(-sc)[:TOP_N]
        top_syms = [syms[i] for i in top_idx if sc[i] > -998]
        if not top_syms:
            fwd_all.append(0.0)
            continue
        rets = fwd_many(top_syms, d0)
        if len(rets):
            mv = float(np.mean(rets))
            fwd_all.append(mv)
            hit.append(float(np.mean(rets > 0)))
            n_success += 1
        else:
            fwd_all.append(0.0)
    arr = np.array(fwd_all)
    if len(arr) == 0:
        continue
    chain = float(np.prod(1.0 + arr))
    n = len(arr)
    ann = chain ** (12.0 / n) - 1
    # 回撤: 月度 NAV 曲线 (prepend 1.0), 峰值回撤
    nav = np.concatenate(([1.0], np.cumprod(1.0 + arr)))
    peak = np.maximum.accumulate(nav)
    dd = nav / peak - 1.0
    max_dd = float(dd.min())
    calmar = ann / abs(max_dd) if max_dd < 0 else float("nan")
    results.append({
        "L": L, "thr": thr, "K": k, "rank": rank, "stab": stab,
        "n_months": n, "chain": round(chain - 1, 4),
        "ann": round(ann, 4), "mean_fwd": round(float(arr.mean()), 5),
        "median_fwd": round(float(np.median(arr)), 5),
        "max_dd": round(max_dd, 4), "calmar": round(calmar, 4),
        "hit_rate": round(float(np.mean(hit)), 4) if hit else 0.0,
        "pos_months": int((arr > 0).sum()),
    })
    if (ci + 1) % 20 == 0 or ci == len(cands) - 1:
        print(f"  {ci+1}/{len(cands)}: L={L} 完成, {time.time()-t0:.0f}s", flush=True)

res_df = pl.DataFrame(results).sort(["thr", "K", "rank", "stab"])
out_csv = OUT_DIR / f"admission_sweep_L{L}.csv"
res_df.write_csv(out_csv)
print(f"\n=== L{L} 入选标准扫描完成: {len(results)} 组合 → {out_csv} ===", flush=True)
# top 10
top = res_df.sort("ann", descending=True).head(10)
print(top.select(["thr", "K", "rank", "stab", "ann", "chain", "mean_fwd", "hit_rate", "pos_months"]), flush=True)
print(f"耗时 {time.time()-t0:.0f}s", flush=True)