#!/usr/bin/env python3
"""多周期漏斗研究 — 3/6/9/12 月回看 × K 3/6/9/12 选股重叠 + 收益

数据源(全部固定落盘):
  - IC:  data/research/monthly_ic/monthly_ic_2015_2026.parquet
  - 因子值库: data/research/factor_matrix_lb/{year}/lb{3,6,9,12}.parquet
            (因子值 = 原始日因子经 L 个月滚动均值平滑)

流程(严格因果):
  1. 决策月 t: 用已结算 IC 窗口 [t-L, t) 的均值 |IC| 选 top-K 因子(方向=均值符号)
  2. 打分: 用 lbL 库在 t 月末最后交易日的因子值, 每因子横截面百分位,
     方向校正后取均值 -> score
  3. 选 top-20 股票
  4. 前向收益: close[d+21]/open[d+1] - 1 - 0.005(往返成本)
  5. 跨回看重叠率(resonance) + 收益对比

输出: data/research/multiperiod_funnel_20261121/
"""
import json
import time
from bisect import bisect_left
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
ICF = PROJ / "data/research/monthly_ic/monthly_ic_2015_2026.parquet"
LB_DIR = PROJ / "data/research/factor_matrix_lb"
OUT = PROJ / "data/research/multiperiod_funnel_20261121"
LBS = [3, 6, 9, 12]
KS = [3, 6, 9, 12]
TOP_N = 20
COST = 0.005
DEC_MONTHS_START = "2017-01"   # 需要 L=12 回看 -> IC 最低 2016-01
DEC_MONTHS_END = "2026-06"

t_all = time.time()

# ---- 1. IC 表 ----
ic = pl.read_parquet(ICF, columns=["factor", "month", "ic"])
icc = (ic.group_by(["factor", "month"]).agg(pl.col("ic").mean().alias("ic"))
         .sort(["month", "factor"]))
months = icc["month"].unique().sort().to_list()
wide = (icc.pivot(on="factor", index="month", values="ic", aggregate_function="first",
                  sort_columns=True).sort("month"))
F = [c for c in wide.columns if c != "month"]
M = wide.select(F).to_numpy().astype(float)
MON = np.array(months)
midx = {m: i for i, m in enumerate(MON)}
n_months = len(MON)
print(f"IC: {len(F)} 因子 x {n_months} 月 ({MON[0]}~{MON[-1]})", flush=True)

# 决策月列表 (当月 IC 已结算与否不影响: 用 [t-L,t) 窗口, 不含 t)
dec_months = [m for m in MON if DEC_MONTHS_START <= m <= DEC_MONTHS_END]
print(f"决策月: {len(dec_months)} ({dec_months[0]}~{dec_months[-1]})", flush=True)

# ---- 2. 因子值库的因子集合 ----
lib3 = pl.read_parquet(LB_DIR / "2025/lb3.parquet", columns=["symbol", "date"])
lib_factors = sorted(c for c in
                     pl.read_parquet(LB_DIR / "2025/lb3.parquet",
                                     n_rows=1).columns if c not in ("symbol", "date"))
lib_fset = set(lib_factors)
use_factors = [f for f in F if f in lib_fset]
print(f"IC∩库 因子: {len(use_factors)} / {len(lib_factors)}", flush=True)
F_idx = {f: i for i, f in enumerate(F)}

# ---- 3. 预选因子: 对每个决策月 x 每个 L 的 top-K 因子名(仅 name, 不碰库) ----
# selections[(L,K)]: {month: [(factor, direction), ...]}
selections: dict = {}
for L in LBS:
    for K in KS:
        sel = {}
        for m in dec_months:
            ti = midx[m]
            lo = max(0, ti - L)
            win = M[lo:ti]
            if len([x for x in win if np.isfinite(x).any()]) < 3:
                continue
            mean = np.nanmean(win, axis=0)
            valid = np.isfinite(mean) & (np.abs(mean) > 0)
            # 只能选可用因子
            mask = np.array([f in lib_fset for f in F], dtype=bool)
            valid &= mask
            if valid.sum() == 0:
                continue
            order = np.argsort(-np.abs(mean))
            picked = []
            for i in order:
                if not valid[i]:
                    continue
                picked.append((F[i], "high" if mean[i] > 0 else "low"))
                if len(picked) >= K:
                    break
            sel[m] = picked
        selections[(L, K)] = sel
        print(f"  L{L} K{K}: {len(sel)} 决策月有选池", flush=True)

# ---- 4. 逐年前向收益表 + 月末日期 ----
# 从 factor_values 建价格表 (symbol, date -> open, close)
price_frames = []
for y in range(2015, 2027):
    p = PROJ / f"data/factor_values/{y}.parquet"
    if not p.exists():
        continue
    price_frames.append(pl.read_parquet(p, columns=["symbol", "date", "open", "close"]))
px = pl.concat(price_frames).sort(["symbol", "date"])
px_syms = px["symbol"].unique().to_list()
px_by_sym = {
    s: (px.filter(pl.col("symbol") == s).select("date").to_series().to_list(),
        px.filter(pl.col("symbol") == s).select("open").to_series().to_list(),
        px.filter(pl.col("symbol") == s).select("close").to_series().to_list())
    for s in px_syms
}
del price_frames, px
print(f"价格表: {len(px_syms)} 股票", flush=True)


def fwd_ret(symbol, d):
    """close[d+21]/open[d+1] - 1 - cost; 无数据返回 None"""
    row = px_by_sym.get(symbol)
    if row is None:
        return None
    dates, opens, closes = row
    i = bisect_left(dates, d)
    if i >= len(dates) - 1:
        return None
    # d 必须恰好是建仓日 (非停牌), 否则 bisect 落到下一交易日 -> 建仓日错
    if dates[i] != d:
        return None
    o1 = opens[i + 1]
    c21 = closes[i + 21] if i + 21 < len(dates) else None
    if o1 is None or c21 is None or o1 <= 0 or c21 <= 0:
        return None
    return c21 / o1 - 1.0 - COST


# ---- 5. 逐月打分选股 (每年加载一次 lbL, 复用) ----
# 收集每 (L,K) 每月的 picks + 收益
results: dict = {}
for L in LBS:
    for K in KS:
        results[(L, K)] = {"months": [], "picks": {}, "fwd": []}

dec_by_year = {}
for m in dec_months:
    dec_by_year.setdefault(int(m[:4]), []).append(m)

for year in sorted(dec_by_year):
    # 加载该年 L 库 (四档分别加载; 只保留决策月当天行)
    yl = {}
    for L in LBS:
        libp = LB_DIR / str(year) / f"lb{L}.parquet"
        if not libp.exists():
            continue
        df = pl.read_parquet(libp)
        yl[L] = df
    # 每个决策月
    for m in dec_by_year[year]:
        # 月末最后交易日 = 当月最大 date (从库中取)
        for L in LBS:
            if L not in yl:
                continue
            dfy = yl[L]
            m_dates = dfy.filter(pl.col("date").dt.strftime("%Y-%m").eq(m))["date"].unique()
            if m_dates.is_empty():
                continue
            d = max(m_dates.to_list())
            day = dfy.filter(pl.col("date").eq(d))
            if day.is_empty():
                continue
            for K in KS:
                sel = selections[(L, K)].get(m)
                if not sel:
                    continue
                facs = [f for f, _ in sel]
                dirs = [1.0 if s == "high" else -1.0 for _, s in sel]
                # 每因子先做横截面百分位(0-1), 方向校正后再平均
                # 直接平均原值会令大数值因子(如 gtja_150=376)吞掉小数值因子
                sub = day.select(["symbol"] + facs).drop_nulls(subset=facs)
                if sub.is_empty():
                    continue
                syms = sub["symbol"].to_list()
                n_sym = len(syms)
                # 一次性向量化计算每个选中因子的横截面百分位
                pct_scores = []
                for f, dsign in zip(facs, dirs):
                    col = sub[f].to_numpy()
                    valid = np.isfinite(col)
                    order = np.argsort(col[valid])
                    ranks = np.empty(valid.sum(), dtype=float)
                    ranks[order] = np.arange(valid.sum())
                    pct_full = np.full(n_sym, np.nan)
                    pct_full[valid] = ranks / max(valid.sum() - 1, 1)
                    pct_scores.append(dsign * pct_full)
                mat = np.vstack(pct_scores)
                scores_arr = np.nanmean(mat, axis=0)
                score_map = dict(zip(syms, scores_arr))
                ranked = sorted(score_map.items(), key=lambda kv: -kv[1])[:TOP_N]
                picks = [s for s, _ in ranked]
                # 前向收益 (逐股)
                rets = [fwd_ret(s, d) for s in picks]
                rets = [r for r in rets if r is not None]
                results[(L, K)]["months"].append(m)
                results[(L, K)]["picks"][m] = picks
                if rets:
                    results[(L, K)]["fwd"].append((m, float(np.mean(rets)), float(np.median(rets)),
                                                   float(np.mean(np.array(rets) > 0))))
    # 每年结束释放
    for L in LBS:
        if L in yl:
            del yl[L]
    print(f"  {year}: 完成 ({time.time()-t_all:.0f}s)", flush=True)

# ---- 6. 汇总 ----
OUT.mkdir(parents=True, exist_ok=True)
combo_rows = []
for L in LBS:
    for K in KS:
        r = results[(L, K)]
        fwd = r["fwd"]
        if not fwd:
            continue
        arr = np.array([x[1] for x in fwd])
        hit = np.mean(np.array([x[3] for x in fwd]))
        combo_rows.append({
            "L": L, "K": K, "n_months": len(fwd),
            "mean_fwd": round(float(arr.mean()), 4),
            "median_fwd": round(float(np.median(arr)), 4),
            "hit_rate": round(float(hit), 4),
            "pos_months": int((arr > 0).sum()),
        })
combo_df = pl.DataFrame(combo_rows).sort(["L", "K"])
combo_df.write_csv(OUT / "combo_returns.csv")
print("\n=== 组合前向收益 (月均值, 扣0.5%) ===")
print(combo_df)

# 7. 共振: 同 K 不同 L 的 picks 重叠 (连续公共决策月)
resonance = {}
for K in KS:
    mat = {}
    for L1 in LBS:
        for L2 in LBS:
            if L1 >= L2:
                continue
            p1 = results[(L1, K)]["picks"]
            p2 = results[(L2, K)]["picks"]
            common = sorted(set(p1) & set(p2))
            if not common:
                continue
            ov = np.mean([len(set(p1[m]) & set(p2[m])) / TOP_N for m in common])
            mat[f"L{L1}vL{L2}"] = round(float(ov), 3)
    resonance[f"K{K}"] = mat
print("\n=== 跨回看重叠率 (同K, picks∩picks/N) ===")
for K, mat in resonance.items():
    print(f"  {K}: {mat}")

json.dump({"combo_returns": combo_rows, "resonance": resonance},
          open(OUT / "summary.json", "w"), ensure_ascii=False, indent=1)
# picks 也存 (供后续复用)
picks_out = {f"L{L}_K{K}": results[(L, K)]["picks"] for L in LBS for K in KS}
json.dump(picks_out, open(OUT / "monthly_picks.json", "w"), ensure_ascii=False)
print(f"\n全部完成, 总耗时 {time.time()-t_all:.0f}s -> {OUT}")