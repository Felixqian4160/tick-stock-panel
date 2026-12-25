#!/usr/bin/env python3
"""根因诊断 2: IC 的可持续性 —— 动态选因子的根本前提。

动态选因子的假设: 过去 L 期的 IC 能预测未来一期的 IC。
若 corr(trailing IC, future IC) <= 0, 则"按过去 IC 选因子"等于按噪声选。

输出:
  1. 433 个因子在全期的 mean IC / IR 分布 (有多少真的有效)
  2. IC 自相关: corr(mean IC over [t-L, t), mean IC over [t, t+H))  对多个 L/H
  3. 被选中 top-K 因子在下一期的实际 IC vs 全体均值
  4. 全池等权 score 的 rank IC (诚实基准)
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


def main() -> int:
    ic = pl.read_parquet(IC_PATH).sort("date")
    facs = [c for c in ic.columns if c != "date"]
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    n_rows, n_f = ic_np.shape
    print(f"IC 矩阵 {n_rows} 行 × {n_f} 因子\n")

    # ── 1. 单因子全期表现 ─────────────────────────────
    with np.errstate(all="ignore"):
        mu = np.nanmean(ic_np, axis=0)
        sd = np.nanstd(ic_np, axis=0)
    ir = mu / sd
    ok = np.isfinite(mu) & np.isfinite(ir)
    print("=== 1. 单因子全期 IC 分布 ===")
    print(f"  mean|IC|  中位 {np.nanmedian(np.abs(mu[ok])):.4f}  90分位 {np.nanpercentile(np.abs(mu[ok]),90):.4f}")
    print(f"  |IR|      中位 {np.nanmedian(np.abs(ir[ok])):.3f}  90分位 {np.nanpercentile(np.abs(ir[ok]),90):.3f}")
    for th in (0.02, 0.03, 0.05):
        print(f"  |mean IC| > {th}: {(np.abs(mu[ok])>th).sum()}/{ok.sum()} 个因子")
    print(f"  |IR| > 2.0: {(np.abs(ir[ok])>2).sum()}/{ok.sum()} 个")

    # ── 2. IC 可持续性: 过去 L 行能否预测未来 H 行 ────
    print("\n=== 2. IC 自相关 (动态选因子的根本前提) ===")
    print(f"  {'L':>4}{'H':>4}{'横截面corr':>14}{'t统计量':>12}{'结论':>12}")
    for L in (10, 20, 60, 120):
        for H in (1, 20):
            past, fut = [], []
            for t in range(L, n_rows - H):
                a = np.nanmean(ic_np[t - L:t], axis=0)
                b = np.nanmean(ic_np[t:t + H], axis=0)
                m = np.isfinite(a) & np.isfinite(b)
                if m.sum() < 30:
                    continue
                past.append(a[m]); fut.append(b[m])
            # 逐期横截面相关, 再取均值
            cors = [np.corrcoef(p, f)[0, 1] for p, f in zip(past, fut)
                    if len(p) > 10 and np.std(p) > 0 and np.std(f) > 0]
            cors = np.array(cors)
            t = cors.mean() / (cors.std(ddof=1) / np.sqrt(len(cors))) if len(cors) > 2 else np.nan
            verdict = "可预测" if t > 2 else ("反向" if t < -2 else "无预测力")
            print(f"  {L:>4}{H:>4}{cors.mean():>+14.4f}{t:>12.2f}{verdict:>12}")

    # ── 3. 被选中 vs 未被选中, 下一期真实 IC ──────────
    print("\n=== 3. 按过去 IC 选 top15, 它们在下一期的真实 IC ===")
    for L in (10, 60):
        sel_ic, all_ic = [], []
        for t in range(L, n_rows - 1):
            a = np.nanmean(ic_np[t - L:t], axis=0)
            m = np.isfinite(a)
            if m.sum() < 30:
                continue
            idx = np.argsort(-np.abs(a))[:15]
            nxt = ic_np[t]
            v = nxt[idx]
            v = v[np.isfinite(v)]
            if len(v) == 0:
                continue
            sel_ic.append(np.mean(np.abs(v)))
            av = nxt[np.isfinite(nxt)]
            all_ic.append(np.mean(np.abs(av)))
        print(f"  L={L}: 选中 top15 下期 |IC| {np.mean(sel_ic):.4f}  vs  全体 {np.mean(all_ic):.4f}  "
              f"→ {'优于' if np.mean(sel_ic)>np.mean(all_ic) else '不优于'}全体")

    # ── 4. 全池等权 score 基准 ────────────────────────
    print("\n=== 4. 全池等权(433因子 rank 平均) score 的 rank IC ===")
    frames = []
    for y in range(2019, 2027):
        p = PANEL / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        df = df.with_columns(
            (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd"))
        df = df.drop_nulls("fwd")
        if df.height == 0:
            continue
        rk = df.select(["date", "symbol", "fwd", *facs]).with_columns([
            (pl.col(c).rank().over("date") / pl.col(c).count().over("date")).alias(c) for c in facs])
        rk = rk.with_columns(pl.mean_horizontal([pl.col(c) for c in facs]).alias("eqscore"))
        g = (rk.with_columns([
                pl.col("eqscore").rank().over("date").alias("rs"),
                pl.col("fwd").rank().over("date").alias("rf")])
              .group_by("date").agg(pl.corr("rs", "rf").alias("ic")).drop_nulls("ic"))
        frames.append(g)
    eq = pl.concat(frames)["ic"].to_numpy()
    print(f"  等权全池 rank IC: 均值 {eq.mean():+.4f}  中位 {np.median(eq):+.4f}  "
          f"IR {eq.mean()/eq.std():.3f}  正比例 {(eq>0).mean():.1%}  天数 {len(eq)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
