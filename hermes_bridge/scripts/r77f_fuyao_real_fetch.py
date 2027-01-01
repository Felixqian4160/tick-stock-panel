#!/usr/bin/env python3
"""R77f —— ㉙：fuyao 真实凭据下的 daily 真实取数验证（不是 dummy key）。

背景：R71 用 dummy FUYAO_API_KEY 只证明了「tushare 不可用 → 台账降到 fuyao」这条
**通路**；fuyao 的**真实取数**从未验证。本脚本用 TSP 自己的 secrets_store 拿真实凭据
（不落盘明文），直接调 FuyaoProvider.get_daily 取若干标的一段日线，并与 TSP 生产
`data/kline_daily` 的 (date, symbol, raw_close) 逐行对拍。

用法（cwd=backend）：../backend/.venv/bin/python ../hermes_bridge/scripts/r77f_fuyao_real_fetch.py
产物：hermes_bridge/out/r77f_fuyao_real_fetch.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

SYMBOLS = ["600519.SH", "000001.SZ", "000002.SZ"]
START = datetime(2026, 12, 1)
END = datetime(2026, 12, 5)


def main() -> int:
    import polars as pl
    from app.plugins.fuyao import provider as fuyao_provider
    from app.plugins.fuyao.provider import FuyaoProvider

    key = fuyao_provider.get_api_key()
    out: dict = {"has_key": bool(key), "symbols": SYMBOLS,
                 "window": [START.date().isoformat(), END.date().isoformat()]}
    if not key:
        out["ok"] = False
        out["error"] = "no fuyao credential (secrets_store/.env)"
        (HERE / "out" / "r77f_fuyao_real_fetch.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))
        return 2

    avail, why = fuyao_provider.availability()
    out["availability"] = {"available": avail, "reason": why}

    prov = FuyaoProvider()
    df = prov.get_daily(SYMBOLS, START, END, asset_type="stock")
    out["rows"] = df.height
    out["columns"] = list(df.columns)
    if df.is_empty():
        out["ok"] = False
        out["error"] = "get_daily returned 0 rows"
        (HERE / "out" / "r77f_fuyao_real_fetch.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False)[:500])
        return 3

    df = df.with_columns(pl.col("date").cast(pl.Utf8).alias("ds"))
    fx = df.select(["ds", "symbol", "close"]).rename({"close": "fuyao_close"})

    # TSP 生产 kline_daily 同期同标的（原始价 raw_close）
    tsp = (pl.scan_parquet(str(HERE.parent / "data" / "kline_daily" / "*" / "*.parquet"),
                           extra_columns="ignore")
           .filter(pl.col("symbol").is_in(SYMBOLS))
           .filter(pl.col("date") >= pl.lit(START.date()))
           .filter(pl.col("date") <= pl.lit(END.date()))
           .select([pl.col("date").cast(pl.Utf8).alias("ds"), "symbol",
                    pl.col("close").alias("tsp_raw_close")])
           .collect())

    j = fx.join(tsp, on=["ds", "symbol"], how="left")
    j = j.with_columns((pl.col("fuyao_close") - pl.col("tsp_raw_close")).abs().alias("abs_diff"))
    n_ok = int(j.filter(pl.col("abs_diff") < 1e-6).height)
    n_tot = j.height
    out["n_compared"] = n_tot
    out["n_exact_match"] = n_ok
    out["max_abs_diff"] = float(j["abs_diff"].max()) if n_tot else None
    out["sample"] = j.head(6).to_dicts()
    out["ok"] = (n_tot > 0 and n_ok == n_tot)

    p = HERE / "out" / "r77f_fuyao_real_fetch.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("has_key", "availability", "rows", "n_compared",
                                          "n_exact_match", "max_abs_diff", "ok")},
                     ensure_ascii=False))
    return 0 if out["ok"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
