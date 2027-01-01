#!/usr/bin/env python3
"""R97b —— 回补 `data/kline_daily_raw/`（源站原样层）缺失的交易日分区。

背景（GAP-D14）：`kline_daily_raw` 最新分区停在 2026-12-14（4115），
`kline_daily` 到 2026-12-30（4127）→ 落后 12 个交易日。
原因：raw sink（`app.plugins.tushare.provider.set_raw_sink`）在本仓库**无调用点**，
raw 层是 2026-12 的 4114 日一次性回填的快照，之后没被日常管道维护。

本脚本：用**现有 Tushare 凭据**（`app.secrets_store`）取缺日期的 `pro.daily(trade_date=)`
，按 raw 现有 schema 原样写入（ts_code/trade_date/open/high/low/close/pre_close/change/pct_chg/vol/amount）。
只补缺失分区，不覆盖已有（写前若已存在则跳过）。源站原样：**不做任何换算**。
用法：../backend/.venv/bin/python scripts/r97b_backfill_raw.py [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
RAW = PROJECT / "data" / "kline_daily_raw"
DAILY = PROJECT / "data" / "kline_daily"
COLS = ["ts_code", "trade_date", "open", "high", "low", "close", "pre_close",
        "change", "pct_chg", "vol", "amount"]


def _dates(d: Path) -> set[str]:
    return {p.name.split("=", 1)[1] for p in d.iterdir() if p.is_dir() and p.name.startswith("date=")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    missing = sorted(_dates(DAILY) - _dates(RAW))
    if not missing:
        print("无缺失分区")
        return 0
    print(f"缺失 {len(missing)} 个交易日: {missing[0]} .. {missing[-1]}")

    sys.path.insert(0, str(PROJECT / "backend"))
    import tushare as ts
    from app.plugins.tushare.creds import CRED_ENV, CRED_FIELD
    from app.secrets_store import get_env_backed_secret

    pro = ts.pro_api(get_env_backed_secret(CRED_FIELD, CRED_ENV))
    for day in missing:
        tushare_day = day.replace("-", "")
        d = pro.daily(trade_date=tushare_day)
        if d is None or d.empty:
            print(f"  {day}: Tushare 返回空，跳过")
            continue
        df = pl.from_pandas(d[COLS]).with_columns(
            pl.col("trade_date").str.strptime(pl.Date, "%Y%m%d", strict=False)
              .alias("trade_date"))
        if a.dry_run:
            print(f"  [dry] {day}: rows={df.height}")
            continue
        out = RAW / f"date={day}"
        out.mkdir(parents=True, exist_ok=True)
        df.write_parquet(out / "part.parquet")
        print(f"  {day}: rows={df.height} -> {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())