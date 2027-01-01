#!/usr/bin/env python3
"""根因诊断 4: 在 TSP 真实候选池口径下, 各方案 score 的预测力对比。

方案:
  A 全池等权          score = mean(所有因子 rank)
  B 全池等权反向       score = -A          (因子池整体反向预测的检验)
  C ICW K=15 L=250    修正口径下最好的 ICW 配置
  D ICW K=15 L=10     修正口径下的短窗配置

均施加 TSP basic_filter 近似: close∈[3,300], amount>=0.5e8, 剔除次新30日。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = PROJ / "data/research/window_panels_20261215"
IC_PATH = RES / "ic_matrix_w60_433.parquet"
PANEL = RES / "panel_w60"
FWD, LAG, REBAL = 20, 21, 20


def main() -> int:
    ic = pl.read_parquet(IC_PATH).sort("date")
    facs = [c for c in ic.columns if c != "date"]
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    ic_dates = ic["date"].cast(pl.Utf8).to_list()

    rows = []
    for y in range(2019, 2027):
        p = PANEL / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", "amount", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        df = df.with_columns(pl.int_range(pl.len()).over("symbol").alias("_bar"))
        df = df.with_columns(
            (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd"))
        df = df.filter(
            (pl.col("close") >= 3) & (pl.col("close") <= 300)
            & (pl.col("amount") >= 0.5e8) & (pl.col("_bar") >= 30)
        ).drop_nulls("fwd")
        rows.append(df)
    px = pl.concat(rows).filter(pl.col("date").is_in(ic_dates))
    dates = sorted(px["date"].unique().to_list())
    print(f"候选池 {px.height:,} 行 / {len(dates)} 日, 单日中位 {int(px.group_by('date').len()['len'].median())} 只\n")

    # 预算因子 rank
    rk = px.with_columns([
        (pl.col(c).rank().over("date") / pl.col(c).count().over("date")).alias(c) for c in facs])

    def eval_score(scores: np.ndarray, fwd: np.ndarray, label: str):
        rs = np.argsort(np.argsort(scores)).astype(float)
        rf = np.argsort(np.argsort(fwd)).astype(float)
        icv = np.corrcoef(rs, rf)[0, 1]
        k30 = np.argsort(-scores)[:30]
        return icv, fwd[k30].mean() - fwd.mean()

    out = {"A 全池等权": [], "B 全池等权反向": [], "C ICW K15 L250": [], "D ICW K15 L10": []}
    for d in dates[::REBAL]:
        sub = rk.filter(pl.col("date") == d)
        if sub.height < 50:
            continue
        fwd = sub["fwd"].to_numpy().astype(np.float64)
        mat = sub.select(facs).to_numpy().astype(np.float64)
        mat = np.where(np.isfinite(mat), mat, 0.5)
        eq = mat.mean(axis=1)
        out["A 全池等权"].append(eval_score(eq, fwd, "A"))
        out["B 全池等权反向"].append(eval_score(-eq, fwd, "B"))
        r = ic_dates.index(d)
        for K, L, key in ((15, 250, "C ICW K15 L250"), (15, 10, "D ICW K15 L10")):
            if r - LAG - L < 0:
                continue
            win = ic_np[r - LAG - L: r - LAG]
            with np.errstate(all="ignore"):
                mu = np.nanmean(win, axis=0)
            valid = np.isfinite(mu)
            if valid.sum() < K:
                continue
            idx = np.argsort(-np.where(valid, np.abs(mu), -np.inf))[:K]
            idx = idx[np.isfinite(mu[idx])]
            w = mu[idx]
            den = np.abs(w).sum()
            if den <= 0:
                continue
            sc = mat[:, idx] @ (w / den)
            out[key].append(eval_score(sc, fwd, key))

    print(f"{'方案':<20}{'rank IC':>10}{'IR':>8}{'正比例':>8}{'top30超额':>11}")
    for k, v in out.items():
        if not v:
            print(f"{k:<20}   样本不足")
            continue
        a = np.array([x[0] for x in v]); e = np.array([x[1] for x in v])
        print(f"{k:<20}{a.mean():>+10.4f}{a.mean()/a.std():>8.3f}{(a>0).mean():>8.1%}{e.mean()*100:>10.3f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
