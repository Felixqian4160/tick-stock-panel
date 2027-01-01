#!/usr/bin/env python3
"""R87 —— 跨资产 ETF 动量轮动（预注册 PREREG_R87_CROSS_ASSET.md）。

数据：Tushare fund_daily 6 只 ETF（2019-01-02~2026-12-30）→ data/research/r87_etf_daily.parquet
策略：每 20 日调仓，取过去 L 日动量最高的 1 只（动量<0 → 现金）；成本 0.0014 往返
对照：买入持有 510300；等权 6 只每月再平衡

用法：../backend/.venv/bin/python scripts/r87_cross_asset.py
产物：out/r87_cross_asset.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
OUT = HERE / "out"
CACHE = ROOT / "data" / "research" / "r87_etf_daily.parquet"

ETFS = ["510300.SH", "510500.SH", "159915.SZ", "511260.SH", "518880.SH", "510880.SH"]
LOOKBACKS = [20, 60, 120]
HOLD = 20
COST = 0.0014
WINDOWS = {"is_2020_2024": ("2020-01-01", "2024-12-31"),
           "oos_2025_2026": ("2025-01-01", "2026-12-30")}


def fetch() -> pl.DataFrame:
    if CACHE.is_file():
        return pl.read_parquet(CACHE)
    sys.path.insert(0, str(ROOT / "backend"))
    import tushare as ts
    from app.plugins.tushare.creds import CRED_ENV, CRED_FIELD
    from app.secrets_store import get_env_backed_secret

    tok = get_env_backed_secret(CRED_FIELD, CRED_ENV)
    pro = ts.pro_api(tok)
    frames = []
    for c in ETFS:
        d = pro.fund_daily(ts_code=c, start_date="20190101", end_date="20261231")
        d = d.rename(columns={"ts_code": "symbol", "trade_date": "date"})
        d["date"] = d["date"].astype(str).str[:4] + "-" + d["date"].astype(str).str[4:6] + "-" + \
            d["date"].astype(str).str[6:]
        frames.append(pl.from_pandas(d[["symbol", "date", "close"]]))
    df = pl.concat(frames)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(CACHE)
    return df


def metrics(d: np.ndarray) -> dict:
    nav = np.r_[1.0, np.cumprod(1 + d)]
    years = len(d) / 242.0
    cagr = nav[-1] ** (1 / years) - 1 if nav[-1] > 0 else float("nan")
    peak = np.maximum.accumulate(nav)
    mdd = float((nav / peak - 1).min())
    sd = d.std(ddof=1)
    sharpe = d.mean() / sd * np.sqrt(242) if sd > 0 else float("nan")
    return {"cagr": round(float(cagr), 4), "mdd": round(mdd, 4),
            "sharpe": round(float(sharpe), 3),
            "calmar": round(float(cagr / abs(mdd)), 3) if mdd < 0 else float("nan")}


def main() -> int:
    df = fetch()
    wide = df.pivot(index="date", on="symbol", values="close").sort("date")
    dates = wide["date"].to_list()
    px = wide.select(ETFS).to_numpy()
    ret = np.full_like(px, np.nan)
    ret[1:] = px[1:] / px[:-1] - 1

    def run(lk: int) -> np.ndarray:
        out = np.zeros(len(dates))
        for t in range(lk, len(dates) - 1):
            if (t - 0) % HOLD != 0:
                continue
            mom = px[t] / px[t - lk] - 1
            j = int(np.nanargmax(mom))
            if not np.isfinite(mom[j]) or mom[j] <= 0:
                continue
            out[t + 1: min(t + 1 + HOLD, len(dates))] = np.nan_to_num(
                ret[t + 1: min(t + 1 + HOLD, len(dates)), j])
            out[t + 1] -= COST
        return out

    bh = np.nan_to_num(ret[:, ETFS.index("510300.SH")])
    ew = np.nanmean(ret, axis=1)

    res = {"round": "R87", "prereg": "PREREG_R87_CROSS_ASSET.md",
           "etfs": ETFS, "lookbacks": LOOKBACKS, "hold": HOLD, "cost": COST,
           "benchmarks": {}, "candidates": {}}
    for w, (a, b) in WINDOWS.items():
        m = np.array([a <= d <= b for d in dates])
        res["benchmarks"][w] = {"buy_hold_510300": metrics(bh[m]), "equal_weight": metrics(ew[m])}
    for lk in LOOKBACKS:
        r = run(lk)
        res["candidates"][f"L{lk}"] = {w: metrics(r[np.array([a <= d <= b for d in dates])])
                                      for w, (a, b) in WINDOWS.items()}

    (OUT / "r87_cross_asset.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    for w in WINDOWS:
        print(w, "buy&hold", res["benchmarks"][w]["buy_hold_510300"],
              "| ew", res["benchmarks"][w]["equal_weight"])
        for lk in LOOKBACKS:
            print("   ", f"L{lk}", res["candidates"][f"L{lk}"][w])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
