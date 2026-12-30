#!/usr/bin/env python3
"""R77 — 拉取沪深 300（000300.SH）日线收盘，供候选净值曲线做同轴基准。

为什么不用 TSP 的 kline_index_daily：它只从 2025-08-04 起，覆盖不了 IS（2020–2024）。
本脚本用 TSP 自己的 tushare 凭据（secrets_store，不落盘明文）直取 index_daily。

用法（cwd 必须是 backend/）：../.venv/bin/python ../hermes_bridge/scripts/r77_hs300_fetch.py
产物：hermes_bridge/out/r77_hs300.csv（date,close）
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import tushare as ts  # noqa: E402

from app.plugins.tushare.creds import CRED_ENV, CRED_FIELD  # noqa: E402
from app.secrets_store import get_env_backed_secret  # noqa: E402


def main() -> int:
    tok = get_env_backed_secret(CRED_FIELD, CRED_ENV)
    if not tok:
        print("no tushare credential available", file=sys.stderr)
        return 2
    pro = ts.pro_api(tok)
    frames = []
    for s, e in (("20190101", "20211231"), ("20220101", "20261231")):
        df = pro.index_daily(ts_code="000300.SH", start_date=s, end_date=e)
        print(s, e, 0 if df is None else len(df), flush=True)
        if df is not None and len(df):
            frames.append(df)
    if not frames:
        print("empty index_daily", file=sys.stderr)
        return 3
    import pandas as pd

    out = pd.concat(frames)
    out["date"] = out["trade_date"].apply(lambda s: f"{s[:4]}-{s[4:6]}-{s[6:]}")
    out = out.sort_values("date")[["date", "close"]].drop_duplicates("date")
    p = HERE / "out" / "r77_hs300.csv"
    out.to_csv(p, index=False)
    print(f"WROTE {p} rows={len(out)} range={out['date'].iloc[0]}..{out['date'].iloc[-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
