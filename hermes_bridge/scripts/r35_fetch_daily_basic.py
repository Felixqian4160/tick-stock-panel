#!/usr/bin/env python
"""R35 外部数据路线：拉取 Tushare `daily_basic`（估值 / 市值 / 换手）→ 本地分批文件。

用途：goal 的「外部数据路线」第二条（估值数据）。分钟数据无数据；
      该接口在 Tushare 免费档可用（2026-12-26 实测 0.3–0.5 s/日，3.5k–5.6k 行/日）。

落盘：data/research/r35_daily_basic/year=YYYY.parquet
字段契约（保持原样 + 派生）：
  - 原样列：ts_code / trade_date / close / turnover_rate / turnover_rate_f /
            volume_ratio / pe / pe_ttm / pb / ps / ps_ttm / dv_ratio / dv_ttm /
            total_share / float_share / free_share / total_mv / circ_mv
  - 派生列：symbol (= ts_code)、date (= trade_date 的 YYYY-MM-DD)
可断点续跑：已存在的 year=YYYY.parquet 直接跳过。

用法（用系统 python —— 它装了 tushare SDK）：
  /usr/bin/python3.14 hermes_bridge/scripts/r35_fetch_daily_basic.py
  /usr/bin/python3.14 hermes_bridge/scripts/r35_fetch_daily_basic.py --years 2025 2026
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r35_daily_basic"
BACKEND = PROJECT / "backend"


def get_pro():
    sys.path.insert(0, str(BACKEND))
    from app import secrets_store
    k = secrets_store.get_env_backed_secret("tushare_api_key", "TUSHARE_API_KEY")
    import tushare as ts
    return ts.pro_api(k)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=None)
    args = ap.parse_args()

    dates = [str(x) for x in np.load(HERE / "out" / "_cache_dates.npy")]
    years = sorted({int(d[:4]) for d in dates})
    if args.years:
        years = [y for y in years if y in args.years]

    OUTDIR.mkdir(parents=True, exist_ok=True)
    pro = get_pro()
    print(f"years={years} | dates={len(dates)}", flush=True)

    for y in years:
        out = OUTDIR / f"year={y}.parquet"
        if out.exists():
            print(f"[skip] {y} exists", flush=True)
            continue
        ds = [d for d in dates if d.startswith(str(y))]
        frames = []
        n_fail = 0
        t0 = time.time()
        for i, d in enumerate(ds):
            td = d.replace("-", "")
            df = None
            for attempt in range(3):
                try:
                    df = pro.daily_basic(trade_date=td)
                    break
                except Exception as e:  # noqa: BLE001
                    n_fail += 1
                    print(f"  {td} err({attempt+1}): {str(e)[:120]}", flush=True)
                    time.sleep(2.0 * (attempt + 1))
            if df is None:
                continue
            if len(df) == 0:
                continue
            df = df.copy()
            df["date"] = d
            df["symbol"] = df["ts_code"]
            frames.append(df)
            time.sleep(0.12)
            if (i + 1) % 50 == 0:
                print(f"  {y}: {i+1}/{len(ds)} dates | {time.time()-t0:.0f}s", flush=True)
        if not frames:
            print(f"[warn] {y} no data", flush=True)
            continue
        # 只保留 TSP 需要的 + 原样列
        full = pl.from_pandas(pd_concat(frames))
        full = full.with_columns(pl.col("date").cast(pl.String))
        # 去重（同 symbol+date 取最后）
        full = full.unique(subset=["symbol", "date"], keep="last")
        full = full.sort(["date", "symbol"])
        full.write_parquet(out)
        print(f"[done] {y} rows={full.height} cols={len(full.columns)} "
              f"{time.time()-t0:.0f}s fails={n_fail}", flush=True)

    # manifest（不含时钟字段）
    files = sorted(OUTDIR.glob("year=*.parquet"))
    tot = 0
    rows = {}
    for f in files:
        n = pl.read_parquet(f).height
        rows[f.stem] = n
        tot += n
    import json
    (OUTDIR / "_manifest.json").write_text(json.dumps(
        {"files": [f.name for f in files], "rows_by_year": rows, "total_rows": tot},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"WROTE {OUTDIR} total_rows={tot}", flush=True)
    return 0


def pd_concat(frames):
    import pandas as pd
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    raise SystemExit(main())
