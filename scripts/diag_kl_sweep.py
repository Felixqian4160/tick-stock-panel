#!/usr/bin/env python3
"""根因诊断 3: 修正口径(LAG=21)下, K/L 对 score 预测力的影响。

不做回测, 直接量 score 的 rank IC —— 便宜且直指根因。
对每个 (K, L): 在调仓日按 [r-LAG-L, r-LAG) 的 mean IC 选 top-K,
带符号 IC 加权, 算当日 score, 再与该日 fwd20 求 rank IC。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
IC_PATH = RES / "ic_matrix_w60_433.parquet"
PANEL = RES / "panel_w60"
FWD = 20
LAG = 21
REBAL = 20


def main() -> int:
    ic = pl.read_parquet(IC_PATH).sort("date")
    facs = [c for c in ic.columns if c != "date"]
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    ic_dates = ic["date"].cast(pl.Utf8).to_list()
    n_rows = ic_np.shape[0]

    # 预读面板(只保留调仓日附近的因子值 + fwd20)
    all_rows = []
    for y in range(2019, 2027):
        p = PANEL / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        df = df.with_columns(
            (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd"))
        all_rows.append(df.drop_nulls("fwd"))
    px = pl.concat(all_rows)
    date_set = set(px["date"].unique().to_list())
    # 只保留同时出现在 IC 矩阵里的日期
    px = px.filter(pl.col("date").is_in(ic_dates))
    dates = sorted(px["date"].unique().to_list())
    print(f"可用调仓日 {len(dates)} 个, 面板 {px.height:,} 行\n")

    print(f"{'K':>4}{'L':>5}{'rank IC':>10}{'IR':>8}{'正比例':>8}{'top30超额':>11}{'选中因子数':>10}")
    for L in (10, 20, 60, 120, 250):
        for K in (10, 15, 30, 50):
            ics, exs, ns = [], [], []
            for d in dates[::REBAL]:
                r = ic_dates.index(d) if d in ic_dates else -1
                if r < 0 or r - LAG - L < 0:
                    continue
                win = ic_np[r - LAG - L: r - LAG]
                with np.errstate(all="ignore"):
                    mu = np.nanmean(win, axis=0)
                valid = np.isfinite(mu)
                if valid.sum() < K:
                    continue
                idx = np.argsort(-np.where(valid, np.abs(mu), -np.inf))[:K]
                idx = idx[np.isfinite(mu[idx])]
                if len(idx) == 0:
                    continue
                w = mu[idx]
                den = np.abs(w).sum()
                if den <= 0:
                    continue
                w = w / den
                sub = px.filter(pl.col("date") == d)
                if sub.height < 30:
                    continue
                sel = [facs[i] for i in idx]
                mat = sub.select(sel).to_numpy().astype(np.float64)
                mat = np.where(np.isfinite(mat), mat, 0.5)
                sc = mat @ w
                fwd = sub["fwd"].to_numpy().astype(np.float64)
                rs = np.argsort(np.argsort(sc)).astype(float)
                rf = np.argsort(np.argsort(fwd)).astype(float)
                if rs.std() == 0 or rf.std() == 0:
                    continue
                ics.append(np.corrcoef(rs, rf)[0, 1])
                ns.append(len(idx))
                # top30 超额
                k30 = np.argsort(-sc)[:30]
                exs.append(fwd[k30].mean() - fwd.mean())
            if not ics:
                print(f"{K:>4}{L:>5}   样本不足")
                continue
            a = np.array(ics)
            print(f"{K:>4}{L:>5}{a.mean():>+10.4f}{a.mean()/a.std():>8.3f}"
                  f"{(a>0).mean():>8.1%}{np.mean(exs)*100:>10.3f}%{np.mean(ns):>10.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
