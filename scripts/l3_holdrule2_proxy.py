#!/usr/bin/env python3
"""L3 续持规则对比 v2 — 修复版连续调仓模拟 (quant_33 / top10 / score加权 / 21日持有)

修复 v1 的两个 bug:
  1. 新买入股票当期收益计入 (组合 = 当期全部持仓 picks, 从决策日次日开盘持有)
  2. 买卖价口径统一: 决策日 d0 收盘算因子 → d0 后第1个交易日开盘买入
     → 下一决策日 d1 后第1个交易日开盘卖出/继续持有

对比:
  reroll : 每期全部换新 (买入10全新股, 卖旧10) — 付 2×COST
  hold   : 上期入选且本期仍入选 → 不卖继续持有 (0成本);
            未入选→卖(付COST), 新入选→买(付COST)
输出: data/research/multiperiod_funnel_20261121/l3_holdrule2_proxy.json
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
COST = 0.0025  # 单边 0.25%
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

# ---- 价格: symbol -> {date: (open_next_avail_idx...)} 不在这, 用列表 ----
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


def open_at_excl(symbol, d):
    """d 之后第一个有数据的交易日的开盘价 (买入/卖出执行价); 无则 None"""
    row = px_by_sym.get(symbol)
    if row is None:
        return None
    dates = row[0]
    i = bisect_left(dates, d)
    if i >= len(dates):   # 严格 > d
        return None
    if dates[i] == d:
        i += 1
    if i >= len(dates):
        return None
    return row[1][i]


def hold_ret_openopen(symbol, d0, d1):
    """d0 决策日 → 次日开盘买入, d1 决策日 → 次日开盘卖出/再持有基准价"""
    b = open_at_excl(symbol, d0)
    s = open_at_excl(symbol, d1)
    if b is None or s is None or b <= 0 or s <= 0:
        return None
    return s / b - 1.0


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
    ti = M_IDX[m]
    win = MAT[ti - L:ti]
    nw = np.sum(np.isfinite(win), axis=0)
    mean = np.nanmean(win, axis=0)
    std = np.nanstd(win, axis=0)
    icir = np.abs(mean) / np.maximum(std, 1e-6)
    ok = np.isfinite(icir) & (nw >= 1)
    aic = np.abs(mean)
    vals = np.sort(aic[ok])
    if len(vals) == 0:
        return []
    cut = vals[max(int(len(vals) * (1 - QUANT) - 1), 0)]
    keep = ok & (aic >= cut)
    order = np.argsort(-icir)
    picked = []
    dirs = []
    for i in order:
        if not keep[i]:
            continue
        picked.append(i)
        dirs.append(1.0 if mean[i] > 0 else -1.0)
        if len(picked) >= K:
            break
    if not picked:
        return []
    ns = mat.shape[0]
    scores = np.zeros(ns)
    cnts = np.zeros(ns)
    for j, fi in enumerate(picked):
        col = mat[:, fi]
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
    order2 = np.argsort(-sc)
    out = []
    for i in order2:
        if sc[i] > -998:
            out.append(syms[i])
        if len(out) >= TOPN:
            break
    return out


dm = [m for m in months if "2015-01" <= m <= "2026-06" and m in month_rows]
print(f"决策月 {len(dm)}, {time.time()-t0:.0f}s", flush=True)


def run_sim(rule):
    """连续模拟: 每期决策日 d0 收盘选股 → 次日开盘执行; 收益期 [exec(d0), exec(d1))"""
    prev_picks = []
    nav = 1.0
    rets_period = []
    for idx in range(len(dm) - 1):
        m0, m1 = dm[idx], dm[idx + 1]
        d0 = month_rows[m0][2]
        d1 = month_rows[m1][2]
        picks = top_picks(m0)
        if not picks:
            # 空仓期: 上期持仓仍需按老价格退出 (卖 10)
            if prev_picks:
                r = [hold_ret_openopen(s, d0, d1) for s in prev_picks]
                r = [x for x in r if x is not None]
                if r:
                    nav *= (1 + np.mean(r) - COST)   # 卖出成本
                    rets_period.append(np.mean(r) - COST)
            prev_picks = []
            continue

        # 组合 = 本期全部持仓 picks (上期入选且仍入选的 = 续持; 新入选 = 新买)
        rets = [hold_ret_openopen(s, d0, d1) for s in picks]
        rets = [x for x in rets if x is not None]
        if not rets:
            prev_picks = list(picks)
            continue
        gross = float(np.mean(rets))

        if rule == 'reroll':
            cost = COST * 2   # 全量卖出+全量买入 (近似: 10/10 换手)
        else:  # hold
            kept = len([s for s in prev_picks if s in picks])
            sold = len(prev_picks) - kept
            new = len(picks) - kept
            total = max(len(picks), 1)
            cost = COST * (sold + new) / total   # 单边成本 × 换手比例
        nav *= (1 + gross - cost)
        rets_period.append(gross - cost)
        prev_picks = list(picks)
    return nav, np.array(rets_period)


navs = {}
for rule in ['reroll', 'hold']:
    nav, arr = run_sim(rule)
    n = len(arr)
    chain = nav - 1
    ann = nav ** (12.0 / n) - 1 if nav > 0 else -1
    navs[rule] = {"nav": nav, "ann": ann, "chain": chain, "n": n, "rets": arr.tolist()}
    print(f"{rule}: NAV {nav:.3f} 年化 {ann*100:+.1f}%  chain {chain*100:+.0f}%", flush=True)

outf = OUT_DIR / "l3_holdrule2_proxy.json"
outf.write_text(json.dumps(navs, indent=2, ensure_ascii=False))
print(f"→ {outf} ({time.time()-t0:.0f}s)", flush=True)