#!/usr/bin/env python
"""R30-4：扩展轴上的诚实基准对照（判断 32% 年化里有多少是小市值 beta）。

为什么必须做这一步
------------------
`_score_icw_ext` 的候选宇宙是「全市场 log_float_mv 最小的 150 只」。
2010-2016 的 A 股微盘股本身涨幅巨大，所以**先要证明策略跑赢的是「同样大小的
随机篮子」，而不是把 size beta 当成 alpha**。没有这一步，32% 年化没有意义。

四个对照（全部同一轴、同一成本、同 5 offset）
1. `pool_eq`     全池等权（每日再平衡）—— 最诚实的「什么也不做」锚
2. `size150_eq`  log_float_mv 最小 150 只等权 —— 纯 size beta
3. `score_nogate` 本策略但**去掉暴露闸门**（满仓）
4. `score_gate`   本策略含闸门（与 r30_expand_backtest 一致）

用法: ../backend/.venv/bin/python scripts/r30_benchmarks.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r5_weights import stock_vol  # noqa: E402
from r29_candidates import (  # noqa: E402
    COST_RATE,
    OFFSETS,
    causal_ladder,
    metrics_from_daily,
    simulate,
)

OUT = HERE / "out"
FV = HERE.parent / "data" / "factor_values"
YEARS = list(range(2010, 2027))


def size_matrix(dates, symbols) -> np.ndarray:
    """log_float_mv 矩阵（与分数构建同一口径）。"""
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    mv = np.full((len(dates), len(symbols)), np.nan)
    for y in YEARS:
        p = FV / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "log_float_mv"])
        for s, d, m in zip(df["symbol"].to_list(),
                           df["date"].cast(pl.String).to_list(),
                           df["log_float_mv"].to_list(), strict=False):
            i, j = di.get(d), si.get(s)
            if i is not None and j is not None and m is not None:
                mv[i, j] = float(m)
    return mv


def eq_weight_daily(ret: np.ndarray) -> np.ndarray:
    """每日等权持有全池（当日有收益的标的），**不扣成本**的锚。

    历史教训（本轮实测）：早期版本在这里每天扣一次完整往返成本 COST_RATE，
    17 年累计约 0.0014×4122 ≈ 5.77 个对数点 → 净值被削到 0.3%，
    基准显示 CAGR −26.19% / MDD −99.47%，完全是成本口径造出来的假象。
    每日等权再平衡的换手主要来自权重漂移，不是整仓换股，不能按整仓收费。
    这里作为「什么也不做」的无成本锚；带成本的对照见 size150_eq 与策略线。
    """
    ny = ret.shape[0]
    out = np.zeros(ny)
    for t in range(ny):
        row = ret[t]
        ok = np.isfinite(row)
        if ok.sum() == 0:
            continue
        out[t] = float(row[ok].mean())
    return out


def size150_daily(ret, mv, hold=20) -> np.ndarray:
    """每天持有 log_float_mv 最小的 150 只等权（每 20 日换仓，5 offset 均值）。"""
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    for off in OFFSETS:
        for t in range(off, ny - 1, hold):
            col = mv[t]
            ok = np.flatnonzero(np.isfinite(col))
            if ok.size < 150:
                continue
            top = ok[np.argsort(col[ok])[:150]]
            w = np.ones(top.size) / top.size
            end = min(t + 1 + hold, ny)
            acc[t + 1:end] += (x[t + 1:end][:, top] @ w)
            cnt[t + 1:end] += 1
            acc[t + 1] -= COST_RATE
    return np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)


def main() -> int:
    ret = np.load(OUT / "_cache_ret_ext.npy")
    dates = np.array([str(d) for d in np.load(OUT / "_cache_dates_ext.npy")])
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols_ext.npy")]
    breadth = np.load(OUT / "_cache_breadth_ext.npy")
    mom60 = np.load(OUT / "_cache_mom60_ext.npy")
    score = np.load(OUT / "_score_icw_ext.npy")
    mv = size_matrix(dates, symbols)
    vol = stock_vol(ret, 60)

    exp_dual = np.minimum(
        causal_ladder(breadth, 0.65, 0.20),
        causal_ladder(mom60, 0.00, -0.10),
    )
    full = np.ones(ret.shape[0])

    rows: dict[str, dict] = {}

    rows["pool_eq"] = metrics_from_daily(eq_weight_daily(ret))
    rows["size150_eq"] = metrics_from_daily(size150_daily(ret, mv))

    for name, expo in (("score_nogate", full), ("score_gate", exp_dual)):
        runs = [simulate(ret, score, vol, off, 20, 50, "invvol", expo, 1.0) for off in OFFSETS]
        daily = np.mean(runs, axis=0)
        rows[name] = metrics_from_daily(daily)
        rows[name]["avg_exposure"] = float(np.nanmean(expo))

    print(f"{'对照':14s} {'CAGR':>8s} {'MDD':>8s} {'Sharpe':>8s} {'Calmar':>8s}")
    for k, v in rows.items():
        print(f"{k:14s} {v['cagr']*100:7.2f}% {v['mdd']*100:7.2f}% "
              f"{v['sharpe']:8.3f} {v['calmar']:8.3f}")

    # 2019-2026 子区间：与 R29 口径的因子池差异量化
    m19 = dates >= "2019-01-01"
    sub = {}
    for name, expo in (("score_nogate", full), ("score_gate", exp_dual)):
        runs = [simulate(ret, score, vol, off, 20, 50, "invvol", expo, 1.0) for off in OFFSETS]
        daily = np.mean(runs, axis=0)[m19]
        sub[name] = {k: float(v) for k, v in metrics_from_daily(daily).items()}
    sub["pool_eq"] = {k: float(v) for k, v in metrics_from_daily(eq_weight_daily(ret)[m19]).items()}
    sub["size150_eq"] = {k: float(v) for k, v in metrics_from_daily(size150_daily(ret, mv)[m19]).items()}

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "axis": {"n_dates": len(dates), "start": dates[0], "end": dates[-1]},
        "protocol": {"offsets": list(OFFSETS), "cost_roundtrip": COST_RATE},
        "full_2010_2026": {k: {kk: float(vv) for kk, vv in v.items()} for k, v in rows.items()},
        "sub_2019_2026": sub,
        "interpretation": (
            "size150_eq 是「纯小市值」beta。若 score_nogate 只略高于它，"
            "则 32% 年化主要来自 size beta 而非选股 alpha。"
        ),
    }
    (OUT / "r30_benchmarks.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/r30_benchmarks.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
