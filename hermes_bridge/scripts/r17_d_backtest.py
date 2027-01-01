"""R17-3：D 回测 —— 2010-2018 面板重建后，用与 2019-2026 完全相同的参数跑完整回测。

口径（与 scripts/build_score.py + scripts/audit_r7.py 的 R5 定稿一致，不改判据）：
  - 打分：248 个 w20 变体因子 → trailing 平均 |IC|（L=120, lag=21）取 top-25 →
    |IC| 加权横截面分位 rank 复合分；候选宇宙 = 全市场 log_float_mv 最小 150 只（有 mv 的日子）
  - 持仓：M=50、逆波动权重（vol 60 日）、20 日换仓、5 个 offset 取均值
  - 闸门：w = min(breadth20 阶梯 [0.65/0.20→1.0, 0.3, 0], mom60 阶梯 [0.00/-0.10→1.0, 0.3, 0])
  - 成本：0.0014 往返
数据轴：factor_values 2010-2026 并集（日期 ~4120, 标的 1862）。
面板：2010-2018 = out/d_panel_w20（本轮重建）；2019-2026 = 既有 window_variants_20261212/panel_w20。

用法: ../backend/.venv/bin/python scripts/r17_d_backtest.py
"""
from __future__ import annotations

import json
import sys
import time
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
PROJECT = BRIDGE.parent
sys.path.insert(0, str(BRIDGE / "scripts"))

FV = PROJECT / "data" / "factor_values"
D_PANEL = BRIDGE / "out" / "d_panel_w20"
REF_PANEL = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"
OUT = BRIDGE / "out"

YEARS = list(range(2010, 2027))
K_FAC, IC_L, LAG = 25, 120, 21
UNIV, M_POS, HOLD, COST = 150, 50, 20, 0.0014
OFFSETS = (0, 1, 2, 3, 4)
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
DSEG = ("2010-01-01", "2018-12-31")
REF_SEG = ("2019-12-11", "2026-12-16")
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10


def rank_block(x: np.ndarray) -> np.ndarray:
    order = np.argsort(np.where(np.isnan(x), np.inf, x), axis=0)
    n = x.shape[0]
    ranks = np.empty_like(order, dtype=np.float32)
    ranks[order, np.arange(x.shape[1])[None, :]] = np.arange(n)[:, None]
    ranks = ranks / max(n - 1, 1)
    return np.where(np.isnan(x), np.nan, ranks)


def load_axes():
    dates: set[str] = set()
    syms: set[str] = set()
    for y in YEARS:
        df = pl.read_parquet(FV / f"{y}.parquet", columns=["date", "symbol"])
        dates |= set(df["date"].cast(pl.Utf8).unique().to_list())
        syms |= set(df["symbol"].unique().to_list())
    return np.array(sorted(dates)), sorted(syms)


def load_matrices(dates: np.ndarray, symbols: list[str]):
    ny, ns = len(dates), len(symbols)
    close = np.full((ny, ns), np.nan)
    mv = np.full((ny, ns), np.nan)
    di = pl.DataFrame({"date": dates, "di": np.arange(ny)})
    si = pl.DataFrame({"symbol": symbols, "si": np.arange(ns)})
    for y in YEARS:
        df = pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date", "close", "log_float_mv"])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).join(di, on="date").join(si, on="symbol")
        r = df["di"].to_numpy()
        c = df["si"].to_numpy()
        close[r, c] = df["close"].to_numpy().astype(np.float64)
        mv[r, c] = df["log_float_mv"].to_numpy().astype(np.float64)
    return close, mv


def panel_files() -> list[Path]:
    out = sorted(D_PANEL.glob("*.parquet")) + sorted(REF_PANEL.glob("*.parquet"))
    return [p for p in out if p.stem.isdigit() and 2010 <= int(p.stem) <= 2026]


def compute_ic_score(dates: np.ndarray, symbols: list[str], close: np.ndarray, mv: np.ndarray):
    ny, ns = len(dates), len(symbols)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(symbols)}
    fwd = np.full_like(close, np.nan)
    fwd[:-20] = close[20:] / close[:-20] - 1.0

    files = panel_files()
    factors: list[str] = []
    ic = None
    n_days_used = 0
    for f in files:
        df = pl.read_parquet(f)
        if not factors:
            factors = [c for c in df.columns if c.startswith("uf_")]
            ic = np.full((ny, len(factors)), np.nan)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.Utf8).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            block = arr[x:y][ok]
            yy = fwd[i][idx[ok]]
            good = ~np.isnan(yy)
            if good.sum() < 30:
                continue
            rb = rank_block(block[good])
            ry = rank_block(yy[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            den = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic[i] = np.where(den > 0, np.nansum(rb * ry[:, None], axis=0) / den, np.nan)
            n_days_used += 1

    absic = np.abs(np.nan_to_num(ic, nan=0.0))
    cs = np.cumsum(absic, axis=0)
    trail = np.full_like(absic, np.nan)
    for t in range(ny):
        end = t - LAG
        if end <= 0:
            continue
        start = max(0, end - IC_L)
        trail[t] = (cs[end - 1] - (cs[start - 1] if start > 0 else 0.0)) / max(end - start, 1)

    score = np.full((ny, ns), np.nan)
    for f in files:
        df = pl.read_parquet(f)
        sub = df.select(["symbol", "date", *factors]).sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.Utf8).to_numpy()
        scol = sub["symbol"].to_numpy()
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for x, y in pairwise(bounds):
            i = di.get(str(dcol[x]))
            if i is None:
                continue
            idx = np.array([si.get(s, -1) for s in scol[x:y]])
            ok = idx >= 0
            if ok.sum() < 30:
                continue
            jj = idx[ok]
            good = ~np.isnan(close[i][jj]) & ~np.isnan(arr[x:y][ok]).all(axis=1)
            if good.sum() < 30:
                continue
            jj = jj[good]
            w = trail[i]
            if np.all(np.isnan(w)):
                sel = np.arange(len(factors))
                ww = np.ones(len(factors))
            else:
                sel = np.argsort(-np.nan_to_num(w, nan=0.0))[:K_FAC]
                ww = w[sel]
            wsum = float(np.nansum(ww))
            if wsum <= 0:
                continue
            rb = rank_block(arr[x:y][ok][good])
            rb = rb - np.nanmean(rb, axis=0)
            sc = np.nansum(rb[:, sel] * ww[None, :], axis=1) / wsum
            col = mv[i]
            m = ~np.isnan(col)
            if m.sum() > UNIV:
                thr = np.partition(col[m], UNIV - 1)[UNIV - 1]
                keep = ~(col[jj] > thr) & ~np.isnan(col[jj])
                sc = np.where(keep, sc, np.nan)
            score[i, jj] = sc
    return score, factors, n_days_used


def load_gate(dates: np.ndarray):
    """breadth_raw（close>ma20 占比）与 mom60（mkt_ret_1d 净值 60 日动量），按日期对齐。"""
    acc: dict[str, list[float]] = {}
    ret_acc: dict[str, float] = {}
    for y in YEARS:
        df = pl.read_parquet(FV / f"{y}.parquet", columns=["date", "close", "ma20", "mkt_ret_1d"])
        df = df.with_columns(pl.col("date").cast(pl.Utf8))
        g = (df.group_by("date")
             .agg([(pl.col("close") > pl.col("ma20")).mean().alias("br"),
                   pl.col("mkt_ret_1d").first().alias("r")])
             .sort("date"))
        for d, br, r in g.iter_rows():
            if br is not None:
                acc.setdefault(str(d), []).append(float(br))
            if r is not None:
                ret_acc[str(d)] = float(r)
    br = np.array([float(np.mean(acc[str(d)])) if str(d) in acc else np.nan for d in dates])
    r = np.array([ret_acc.get(str(d), np.nan) for d in dates])
    nav = np.cumprod(1.0 + np.nan_to_num(r))
    mom = np.full(r.size, np.nan)
    for t in range(61, r.size):
        mom[t] = nav[t - 1] / nav[t - 61] - 1.0
    return br, mom


def gate_w(br: np.ndarray, mom: np.ndarray) -> np.ndarray:
    ny = br.size
    b20 = np.full(ny, np.nan)
    for t in range(ny):
        a = max(0, t - 19)
        seg = br[a:t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    b20 = np.r_[np.nan, b20[:-1]]
    mm = np.r_[np.nan, mom[:-1]]
    gb = np.where(b20 > B_HI, 1.0, np.where(b20 > B_LO, L1, 0.0))
    gm = np.where(mm > M_HI, 1.0, np.where(mm > M_LO, L1, 0.0))
    return np.minimum(gb, gm)


def stock_vol(ret: np.ndarray, n: int = 60) -> np.ndarray:
    ny, ns = ret.shape
    x = np.nan_to_num(ret, nan=0.0)
    cs = np.cumsum(np.r_[np.zeros((1, ns)), x], axis=0)
    cs2 = np.cumsum(np.r_[np.zeros((1, ns)), x * x], axis=0)
    out = np.full((ny, ns), np.nan)
    for t in range(n + 1, ny):
        s1 = cs[t] - cs[t - n]
        s2 = cs2[t] - cs2[t - n]
        var = (s2 - s1 * s1 / n) / (n - 1)
        sd = np.sqrt(np.maximum(var, 0.0))
        out[t] = np.where(sd > 0, sd, np.nan)
    return np.r_[np.full((1, ns), np.nan), out[:-1]]


def build_weight(score: np.ndarray, offset: int, m_pos: int, vol: np.ndarray):
    ny, ns = score.shape
    wmat = np.zeros((ny, ns))
    cost_days = np.zeros(ny, dtype=bool)
    for t in range(0, ny - 1):
        if (t - offset) % HOLD != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        v = vol[t][top]
        w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
        if not np.isfinite(w).any():
            w = np.ones(top.size)
        w = np.where(np.isfinite(w), w, np.nanmedian(w))
        w = w / w.sum()
        end = min(t + 1 + HOLD, ny)
        wmat[t + 1:end, top] = w
        cost_days[t + 1] = True
    return wmat, cost_days


def metrics(p: np.ndarray, dates: np.ndarray, start: str, end: str) -> dict:
    x = p[(dates >= start) & (dates <= end)]
    if not np.isfinite(x).all() or x.size < 20:
        return {"cagr": None, "mdd": None, "sharpe": None, "calmar": None}
    nav = np.empty(x.size + 1)
    nav[0] = 1.0
    np.cumprod(1.0 + x, out=nav[1:])
    mdd = float((nav / np.maximum.accumulate(nav) - 1.0).min())
    yrs = x.size / 252.0
    cagr = float(nav[-1] ** (1.0 / yrs) - 1.0) if nav[-1] > 0 else None
    sd = float(np.std(x, ddof=1))
    sharpe = float(np.mean(x) / sd * np.sqrt(252)) if sd > 0 else None
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe,
            "calmar": (cagr / abs(mdd)) if (cagr is not None and mdd) else None}


def agg(ms: list[dict]) -> dict:
    o = {f: float(np.mean([m[f] for m in ms if m[f] is not None])) for f in ("cagr", "mdd", "sharpe")}
    o["calmar"] = (o["cagr"] / abs(o["mdd"])) if (o["cagr"] and o["mdd"]) else None
    return o


def main() -> int:
    t0 = time.time()
    dates, symbols = load_axes()
    ny, ns = len(dates), len(symbols)
    print(f"[d] axis {ny} days x {ns} symbols", flush=True)
    close, mv = load_matrices(dates, symbols)
    print(f"[d] matrices loaded {round(time.time()-t0,1)}s", flush=True)

    score, factors, n_ic = compute_ic_score(dates, symbols, close, mv)
    print(f"[d] score built {round(time.time()-t0,1)}s factors={len(factors)} ic_days={n_ic}", flush=True)
    np.save(OUT / "_d_score_icw_w20_ext.npy", score)
    (OUT / "_d_score_icw_w20_ext.meta.json").write_text(json.dumps({
        "dates": [str(x) for x in dates], "symbols": symbols,
        "k": K_FAC, "l": IC_L, "lag": LAG, "universe": UNIV,
        "n_days_ic_used": n_ic,
    }, ensure_ascii=False), encoding="utf-8")

    br, mom = load_gate(dates)
    w = gate_w(br, mom)

    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    vol = stock_vol(ret, 60)
    xret = np.where(np.isnan(ret), 0.0, ret)

    per = {k: [] for k in ("dseg", "is", "oos", "ref", "full")}
    for k in OFFSETS:
        wmat, cd = build_weight(score, k, M_POS, vol)
        port = (wmat * xret).sum(axis=1)
        port[cd] -= COST
        out = np.zeros_like(port)
        out[1:] = port[1:] * w[:-1]
        dw = np.abs(np.diff(np.r_[1.0, w]))
        out = out - COST * dw
        per["dseg"].append(metrics(out, dates, *DSEG))
        per["is"].append(metrics(out, dates, *IS))
        per["oos"].append(metrics(out, dates, *OOS))
        per["ref"].append(metrics(out, dates, *REF_SEG))
        per["full"].append(metrics(out, dates, "2010-01-01", "2026-12-16"))

    res = {
        "round": "R17", "item": "3 D 回测（2010-2018 重建后，与 2019-2026 同参数）",
        "axis": {"n_dates": int(ny), "n_symbols": int(ns), "n_factors": len(factors),
                 "date_min": str(dates[0]), "date_max": str(dates[-1])},
        "segments": {k: agg(v) for k, v in per.items()},
        "per_offset": {k: [{kk: m[kk] for kk in ("cagr", "mdd", "sharpe")} for m in v]
                       for k, v in per.items()},
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "r17_d_backtest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res["segments"], ensure_ascii=False), flush=True)
    print("[d] done", res["seconds"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
