"""A2 诊断: K12 池内因子冗余度 (每年 12 因子的截面相关性聚类).

只读分析, 不跑真机. 输出:
  1. 每年 K12 池的 12×12 截面相关矩阵 (按调仓日采样)
  2. 层次聚类, |r|>=THR 归为同一簇, 统计"有效独立因子数"
  3. 若独立数 < 12, 给出可去冗余后的候选子集 (K8/K10)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
MP = PROJ / "data/research/multiperiod_funnel_20261121"
FV = PROJ / "data/factor_values"
POOLS = MP / "l3_opt_thr07_k12_pools_2014_2026_full_data.json"

THR = 0.85          # |r| >= THR 视为冗余
MIN_STOCKS = 50     # 单日最少股票数
SAMPLE_DAYS = 40    # 每年采样多少个交易日算相关
START_YEAR, END_YEAR = 2015, 2026


def cluster_by_corr(corr: np.ndarray, thr: float) -> list[list[int]]:
    """简单单一链接聚类: |corr|>=thr 的因子归入同一簇."""
    n = corr.shape[0]
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            if abs(corr[i, j]) >= thr:
                union(i, j)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=len, reverse=True)


def year_corr(year: int, factors: list[str]) -> tuple[np.ndarray, int] | None:
    path = FV / f"{year}.parquet"
    if not path.exists():
        return None
    cols = ["symbol", "date"] + [f for f in factors]
    try:
        df = pl.read_parquet(path, columns=cols)
    except Exception as e:
        print(f"  {year}: 读取失败 {type(e).__name__}: {e}")
        return None
    missing = [f for f in factors if f not in df.columns]
    if missing:
        print(f"  {year}: 缺列 {missing[:3]}")
        return None

    dates = df["date"].unique().sort().to_list()
    if len(dates) > SAMPLE_DAYS:
        idx = np.linspace(0, len(dates) - 1, SAMPLE_DAYS).astype(int)
        dates = [dates[i] for i in idx]

    accum = np.zeros((len(factors), len(factors)))
    pair_cnt = np.zeros((len(factors), len(factors)))
    cnt = 0
    for d in dates:
        sub = df.filter(pl.col("date") == d)
        if sub.height < MIN_STOCKS:
            continue
        arr = sub.select(factors).to_numpy().astype(float)
        # 逐列清洗: inf→nan (单因子缺值不应拖垮整对相关)
        arr[~np.isfinite(arr)] = np.nan
        # 只在"该日有值"的行上做截面 rank (nan 保持 nan)
        rk = np.full_like(arr, np.nan)
        for j in range(arr.shape[1]):
            col = arr[:, j]
            ok = ~np.isnan(col)
            if ok.sum() < MIN_STOCKS:
                continue
            order = np.argsort(np.argsort(col[ok])).astype(float)
            rk[ok, j] = order / max(ok.sum() - 1, 1)
        # 逐对计算相关 (pairwise complete)
        c = np.zeros((len(factors), len(factors)))
        for a in range(len(factors)):
            for b in range(a, len(factors)):
                m = ~np.isnan(rk[:, a]) & ~np.isnan(rk[:, b])
                if m.sum() < MIN_STOCKS:
                    continue
                x, y2 = rk[m, a], rk[m, b]
                if x.std() == 0 or y2.std() == 0:
                    continue
                r = float(np.corrcoef(x, y2)[0, 1])
                if np.isfinite(r):
                    c[a, b] = c[b, a] = r
                    pair_cnt[a, b] += 1
                    if a != b:
                        pair_cnt[b, a] += 1
        accum += c
        cnt += 1
    if cnt == 0:
        return None
    # 只对"有效配对次数 >= 半数"的位置求均值, 否则置 0
    valid = pair_cnt >= max(cnt // 2, 1)
    out = np.where(valid, accum / np.maximum(pair_cnt, 1), 0.0)
    np.fill_diagonal(out, 1.0)
    return out, cnt


def main() -> None:
    pools = json.loads(POOLS.read_text())
    out = {"threshold": THR, "min_stocks": MIN_STOCKS,
           "sample_days": SAMPLE_DAYS, "years": {}}

    print(f"{'年':6s} {'因子':4s} {'有效日':6s} {'独立簇':6s} {'最大簇':6s} 最大|r|")
    print("-" * 62)
    for y in range(START_YEAR, END_YEAR + 1):
        p = pools.get(str(y))
        if not p:
            continue
        factors = list(p.keys())
        res = year_corr(y, factors)
        if res is None:
            print(f"{y:<6d} {len(factors):<4d} —  无法计算")
            continue
        corr, ndays = res
        groups = cluster_by_corr(corr, THR)
        off = corr - np.eye(corr.shape[0])
        max_abs = float(np.abs(off).max())
        biggest = groups[0]
        print(f"{y:<6d} {len(factors):<4d} {ndays:<6d} {len(groups):<6d} "
              f"{len(biggest):<6d} {max_abs:.3f}")

        out["years"][str(y)] = {
            "factors": factors,
            "n_days": ndays,
            "n_independent": len(groups),
            "max_abs_r": round(max_abs, 4),
            "clusters": [[factors[i] for i in g] for g in groups],
        }

    # 汇总
    ns = [v["n_independent"] for v in out["years"].values()]
    if ns:
        out["summary"] = {
            "mean_independent": round(float(np.mean(ns)), 2),
            "min_independent": int(min(ns)),
            "max_independent": int(max(ns)),
            "n_years": len(ns),
            "years_below_12": sum(1 for v in ns if v < 12),
        }
        print("-" * 62)
        print(f"平均独立簇: {np.mean(ns):.2f}  (min {min(ns)} / max {max(ns)})")
        print(f"低于 12 的年份: {sum(1 for v in ns if v < 12)}/{len(ns)}")

    outp = MP / "Z_A2_factor_redundancy.json"
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"\n已写 {outp}")


if __name__ == "__main__":
    main()
