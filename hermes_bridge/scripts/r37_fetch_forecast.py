#!/usr/bin/env python
"""R37 外部数据路线：拉取 Tushare `forecast`（业绩预告）→ data/research/r37_forecast/。

重要更正：R35/R36 预注册里写的「forecast 疑无权限」是**错的**——
之前两次 0 行是因为参数选错（20250131 落在春节休市期；002415.SZ 本身无预告）。
实测 ann_date=20240131 → 1,104 行；ts_code=002456.SZ → 3 行。接口可用。

抓取策略：按 ts_code 逐只拉（start_date=20180101, end_date=20261231），
覆盖 `_cache_symbols` 的 1337 只 → 每只一次调用（约 0.3s）。
可断点续跑：已有 chunk 文件则跳过。

用法：
  /usr/bin/python3.14 hermes_bridge/scripts/r37_fetch_forecast.py [--chunks 10]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r37_forecast"
BACKEND = PROJECT / "backend"


def get_pro():
    sys.path.insert(0, str(BACKEND))
    from app import secrets_store
    k = secrets_store.get_env_backed_secret("tushare_api_key", "TUSHARE_API_KEY")
    import tushare as ts
    return ts.pro_api(k)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks", type=int, default=10)
    ap.add_argument("--start", default="20180101")
    ap.add_argument("--end", default="20261231")
    ap.add_argument("--sleep", type=float, default=0.36,
                    help="每次调用后休眠秒数；接口上限 200 次/分钟 → 0.36s≈167 次/分钟")
    ap.add_argument("--only", type=int, default=None, help="只重跑指定 chunk（重试失败分块）")
    args = ap.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    syms = [str(s) for s in np.load(HERE / "out" / "_cache_symbols.npy")]
    pro = get_pro()
    n = len(syms)
    size = (n + args.chunks - 1) // args.chunks
    print(f"symbols={n} chunks={args.chunks} size={size}", flush=True)

    for ci in range(args.chunks):
        if args.only is not None and ci != args.only:
            continue
        part = OUTDIR / f"chunk={ci:02d}.parquet"
        if part.exists() and args.only is None:
            print(f"[skip] {part.name}", flush=True)
            continue
        seg = syms[ci * size:(ci + 1) * size]
        frames, fails = [], 0
        for s in seg:
            try:
                d = pro.forecast(ts_code=s, start_date=args.start, end_date=args.end)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print(f"  {s} ERR {str(e)[:80]}", flush=True)
                time.sleep(1.0)
                continue
            if len(d):
                frames.append(d)
            time.sleep(args.sleep)
        # 有失败则不落盘（下次可重试）；避免把「限频空分块」当成完成
        if fails:
            print(f"[incomplete] {part.name} fails={fails} → 不落盘，需重跑 "
                  f"--only {ci}", flush=True)
            continue
        if frames:
            df = pl.from_pandas(__import__("pandas").concat(frames, ignore_index=True))
            df.write_parquet(part)
            print(f"[done] {part.name} rows={df.height}", flush=True)
        else:
            pl.DataFrame({"ts_code": []}).write_parquet(part)
            print(f"[done] {part.name} rows=0", flush=True)

    files = sorted(OUTDIR.glob("chunk=*.parquet"))
    full = pl.concat([pl.read_parquet(f) for f in files], how="diagonal_relaxed")
    if full.height:
        full = full.with_columns(
            pl.col("ann_date").str.to_date("%Y%m%d").alias("ann_date_d"),
            pl.col("end_date").str.to_date("%Y%m%d").alias("end_date_d"),
            pl.col("ts_code").alias("symbol"),
        )
        full = full.unique(subset=["symbol", "end_date_d", "ann_date_d"], keep="last")
        full = full.sort(["symbol", "ann_date_d"])
    full.write_parquet(OUTDIR / "part.parquet")
    (OUTDIR / "_manifest.json").write_text(json.dumps(
        {"rows": full.height, "chunks": len(files), "cols": list(full.columns)},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"WROTE {OUTDIR/'part.parquet'} rows={full.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())