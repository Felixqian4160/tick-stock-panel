#!/usr/bin/env python3
"""R79 —— 双模式框架（有主线跟趋势 / 无主线抓反弹）。预注册 PREREG_R79_DUALMODE.md。

四条（单变量）：
  D1 只有趋势腿（M>=0 才持，否则空仓）
  D2 只有修复腿（连续 >=20 日无主线且中证全指<MA60 才持，暴露 0.5）
  D3 双模式互斥（有主线 1.0 / 修复 1.0 / 其他空仓）
  D4 双模式 + 暴露阶梯（有主线 1.0 / 修复 0.5 / 其他空仓）  ← 主候选

用法：../backend/.venv/bin/python scripts/r79_dualmode.py
产物：out/r79_dualmode.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    COST_RATE,
    IS_RANGE,
    OOS_RANGE,
    bh_fdr,
    load,
    metrics_from_daily,
    vol_matrix,
    window_mask,
)
from r78_structural import simulate2  # noqa: E402

OUT = HERE / "out"


def _align_amount(dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    """factor_values.amount → [T, N] 矩阵（缺失 NaN）。"""
    am = pl.concat([pl.read_parquet(ROOT / "data" / "factor_values" / f"{y}.parquet",
                                    columns=["symbol", "date", "amount"])
                    for y in range(2019, 2027)])
    am = am.with_columns(pl.col("date").cast(pl.Utf8))
    piv = am.pivot(index="date", on="symbol", values="amount", aggregate_function="first")
    cols = [c for c in piv.columns if c != "date"]
    order = [c for c in symbols if c in cols]
    mat = piv.select(["date", *order]).to_numpy()
    dmap = {str(r[0]): i for i, r in enumerate(mat)}
    amt = np.full((dates.size, symbols.size), np.nan)
    sidx = {s: i for i, s in enumerate(symbols.tolist())}
    for i, d in enumerate(dates):
        j = dmap.get(d)
        if j is None:
            continue
        row = mat[j][1:]
        for k, s in enumerate(order):
            amt[i, sidx[s]] = float(row[k]) if row[k] is not None else np.nan
    return amt


def _concentration(amt: np.ndarray) -> np.ndarray:
    """C(t) = 当日成交额前 10% 标的的成交额占比。"""
    n_rows = amt.shape[0]
    out = np.full(n_rows, np.nan)
    for t in range(n_rows):
        a = amt[t]
        ok = np.isfinite(a) & (a > 0)
        if ok.sum() < 20:
            continue
        v = np.sort(a[ok])[::-1]
        k = max(1, int(v.size * 0.10))
        out[t] = v[:k].sum() / v.sum()
    return out


def _extend(ret: np.ndarray, n: int) -> np.ndarray:
    """过去 n 日累计收益（含 t，因果）。"""
    lr = np.log1p(np.nan_to_num(ret, nan=0.0))
    valid = np.isfinite(ret)
    cs = np.cumsum(lr, axis=0)
    cv = np.cumsum(valid, axis=0)
    out = np.full_like(ret, np.nan)
    for t in range(n, ret.shape[0]):
        ok = cv[t] - cv[t - n] == n
        if ok.any():
            out[t][ok] = np.exp(cs[t] - cs[t - n])[ok] - 1.0
    return out


def _sustain(ret: np.ndarray, r5: np.ndarray, top: float = 0.10) -> np.ndarray:
    """S(t) = t-1 日「前 5 日涨幅前 10%」的标的在 t 日的平均收益（滚动 20 日均值）。"""
    n_rows = ret.shape[0]
    raw = np.full(n_rows, np.nan)
    for t in range(1, n_rows):
        pc = r5[t - 1]
        ok = np.isfinite(pc)
        if ok.sum() < 30:
            continue
        thr = np.nanquantile(pc[ok], 1 - top)
        m = ok & (pc >= thr) & np.isfinite(ret[t])
        if m.sum() >= 5:
            raw[t] = float(ret[t][m].mean())
    out = np.full(n_rows, np.nan)
    for t in range(20, n_rows):
        seg = raw[t - 20:t]
        seg = seg[np.isfinite(seg)]
        if seg.size >= 5:
            out[t] = float(seg.mean())
    return out


def _rollz(v: np.ndarray, win: int = 250) -> np.ndarray:
    """滚动 z-score（滞后 1 日使用）。"""
    z = np.full(v.size, np.nan)
    for t in range(1, v.size):
        seg = v[max(0, t - win):t]
        seg = seg[np.isfinite(seg)]
        if seg.size < 60:
            continue
        mu, sd = seg.mean(), seg.std(ddof=1)
        if sd > 0 and np.isfinite(v[t]):
            z[t] = (v[t] - mu) / sd
    return z


def _index_weak(dates: np.ndarray) -> np.ndarray:
    """中证全指 000985.SH 收盘 < MA60（因果，滞后 1 日）。"""
    fs = sorted((ROOT / "data" / "kline_index_daily").glob("*/part.parquet"))
    df = pl.concat([pl.read_parquet(f, columns=["symbol", "date", "close"])
                    for f in fs]).filter(pl.col("symbol") == "000985.SH")
    if df.height == 0:
        return np.zeros(dates.size, dtype=bool)
    df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort("date")
    close = dict(zip(df["date"].to_list(), df["close"].to_list(), strict=True))
    c = np.array([close.get(d, np.nan) for d in dates], dtype=float)
    ma60 = np.full(c.size, np.nan)
    for t in range(60, c.size):
        seg = c[t - 59:t + 1]
        if np.isfinite(seg).all():
            ma60[t] = seg.mean()
    weak = np.zeros(c.size, dtype=bool)
    for t in range(1, c.size):
        if np.isfinite(c[t - 1]) and np.isfinite(ma60[t - 1]):
            weak[t] = c[t - 1] < ma60[t - 1]
    return weak


def main() -> int:
    data = load()
    ret, dates, vol = data["ret"], data["dates"], vol_matrix(data["ret"], 60)
    symbols = np.array([str(s) for s in np.load(OUT / "_cache_symbols.npy")])
    base_score, breadth = data["score"], data["breadth"]
    mom60 = data["mom60"]
    from r29_candidates import causal_ladder

    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))

    amt = _align_amount(dates, symbols)
    conc = _concentration(amt)
    r5 = _extend(ret, 5)
    sust = _sustain(ret, r5)
    z = np.vstack([_rollz(conc), _rollz(sust), _rollz(breadth)])
    with np.errstate(invalid="ignore"):
        mline = np.nanmean(z, axis=0)
    mainline = np.isfinite(mline) & (mline >= 0)
    weak = _index_weak(dates)

    # 状态机：连续无主线天数
    streak = np.zeros(dates.size, dtype=int)
    s = 0
    for t in range(dates.size):
        s = 0 if mainline[t] else s + 1
        streak[t] = s
    repair = (streak >= 20) & weak

    mom20 = _extend(ret, 20)
    repair_score = -mom20

    # 【因果】用 t 日信息算出的状态只能作用在 t+1 及之后的收益上（闸门/状态必须滞后 1 日）。
    # 未滞后时实测 D1 22.37% / D3 36.69% / D4 29.16% —— 典型的「先看当天收盘再决定当天
    # 要不要持」前视指纹（与 test_r30_causal::test_ladder_must_be_lagged 同类）。
    mainline_lag = np.roll(mainline, 1)
    mainline_lag[0] = False
    repair_lag = np.roll(repair, 1)
    repair_lag[0] = False

    def _mix_score(t):
        return base_score[t] if mainline_lag[t] else repair_score[t]

    def _sel(row):
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            return np.array([], dtype="int64")
        return ok[np.argsort(-row[ok])][:50]

    def _winv(t, top):
        v = vol[t][top]
        w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
        med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
        return np.where(np.isfinite(w), w, med)

    exp_d1 = np.where(mainline_lag, 1.0, 0.0)
    exp_d2 = np.where(repair_lag, 0.5, 0.0)
    exp_d3 = np.where(mainline_lag, 1.0, np.where(repair_lag, 1.0, 0.0))
    exp_d4 = np.where(mainline_lag, 1.0, np.where(repair_lag, 0.5, 0.0))

    cands = [
        ("C00_baseline", "基线：ICW + 逆波动 + 双闸门", base_score, exp_dual),
        ("D1_trend_only", "只有趋势腿（有主线持，否则空仓）", base_score, exp_d1),
        ("D2_repair_only", "只有修复腿（修复模式暴露 0.5）", repair_score, exp_d2),
        ("D3_dual", "双模式互斥（有主线 1.0 / 修复 1.0 / 空仓）", None, exp_d3),
        ("D4_dual_ladder", "双模式 + 暴露阶梯（1.0 / 0.5 / 0）", None, exp_d4),
    ]

    out = {"round": "R79", "prereg": "PREREG_R79_DUALMODE.md", "hold": 20, "m_pos": 50,
           "cost_rt": COST_RATE, "candidates": [],
           "state": {"mainline_days": int(mainline.sum()), "repair_days": int(repair.sum()),
                     "trend_days": int((mainline & np.isfinite(mline)).sum()),
                     "M_median": float(np.nanmedian(mline)),
                     "conc_median": float(np.nanmedian(conc)),
                     "sust_median": float(np.nanmedian(sust))}}

    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    base_oos = None
    for name, desc, _sc, ex in cands:
        use_sc = base_score if (name.startswith("C00") or name.startswith("D1")) else \
            (repair_score if name.startswith("D2") else None)
        is_r, oos_r, oos_daily = [], [], []
        for off in (0, 1, 2, 3, 4):
            if name.startswith("D3") or name.startswith("D4"):
                sel = lambda t: _sel(_mix_score(t))  # noqa: E731
            else:
                sel = lambda t, _s=use_sc: _sel(_s[t])  # noqa: E731
            d = simulate2(ret, ex, sel, _winv, off)
            is_r.append(metrics_from_daily(d[is_m]))
            oos_r.append(metrics_from_daily(d[oos_m]))
            oos_daily.append(d[oos_m])
        r = {"name": name, "desc": desc,
             "is_mean": {k: float(np.mean([x[k] for x in is_r])) for k in is_r[0]},
             "oos_mean": {k: float(np.mean([x[k] for x in oos_r])) for k in oos_r[0]}}
        if name == "C00_baseline":
            base_oos = oos_daily
        else:
            b = np.concatenate(base_oos)
            a = np.concatenate(oos_daily)
            diff = a - b
            sd = diff.std(ddof=1)
            r["vs_base_oos_t"] = float(diff.mean() / (sd / np.sqrt(diff.size))) if sd > 0 else float("nan")
            tt = abs(r["vs_base_oos_t"])
            r["p"] = float(math.erfc(tt / math.sqrt(2.0)))
        out["candidates"].append(r)

    pv = [r["p"] for r in out["candidates"][1:]]
    out["bh"] = {"method": "Benjamini-Hochberg FDR", "q": 0.10, "n": len(pv),
                 "names": [r["name"] for r in out["candidates"][1:]], "p": pv,
                 "rejected": bh_fdr(pv, 0.10)}

    OUT.joinpath("r79_dualmode.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in out["candidates"]:
        o, i = r["oos_mean"], r["is_mean"]
        print(f"{r['name']:20s} OOS cagr {o['cagr']*100:6.2f}% mdd {o['mdd']*100:7.2f}% "
              f"sharpe {o['sharpe']:5.2f} calmar {o['calmar']:5.2f} | IS calmar {i['calmar']:5.2f} "
              f"| t={r.get('vs_base_oos_t', 0):6.2f}")
    print("state:", json.dumps(out["state"], ensure_ascii=False))
    print("BH:", json.dumps(out["bh"], ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
