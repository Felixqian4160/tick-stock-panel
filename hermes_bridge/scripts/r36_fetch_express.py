#!/usr/bin/env python
"""R36 外部数据路线：拉取 Tushare `express`（业绩快报）→ data/research/r36_express/。

用途：goal 的「外部数据路线」第三条（`express` 已探明可用；`forecast` 0 行疑似无权限；
      分钟数据无数据；估值路线 R35 已全否证）。

落盘：data/research/r36_express/part.parquet（单文件，全部季度）
字段（原样 + 派生）：
  - 原样：ts_code / ann_date / end_date / revenue / operate_profit / total_profit /
          n_income / total_assets / total_hldr_eqy_exc_min_int / diluted_eps /
          diluted_roe / yoy_net_profit / bps / perf_summary / update_flag
  - 派生：symbol (= ts_code)、ann_date(已 cast Date)、period_end
口径说明：Tushare express 的 `yoy_net_profit` 不是「同比百分比」而是
          「**去年同期修正后净利润**」（实测 002051.SZ 2024 报：n_income 3.6065e8 /
          yoy_net_profit 3.6052e8）→ 同比 = n_income / yoy_net_profit - 1。

用法（系统 python 有 tushare SDK）：
  /usr/bin/python3.14 hermes_bridge/scripts/r36_fetch_express.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r36_express"
BACKEND = PROJECT / "backend"

# 季度末（含 2018 以便 2019 年同比可用）
PERIODS = []
for y in range(2018, 2027):
    for md in ("0331", "0630", "0930", "1231"):
        PERIODS.append(f"{y}{md}")


def get_pro():
    sys.path.insert(0, str(BACKEND))
    from app import secrets_store
    k = secrets_store.get_env_backed_secret("tushare_api_key", "TUSHARE_API_KEY")
    import tushare as ts
    return ts.pro_api(k)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / "part.parquet"
    pro = get_pro()

    frames = []
    stats = {}
    for p in PERIODS:
        got = []
        offset = 0
        while True:
            try:
                df = pro.express(period=p, offset=offset)
            except Exception as e:  # noqa: BLE001
                print(f"  {p} err offset={offset}: {str(e)[:100]}", flush=True)
                break
            if len(df) == 0:
                break
            got.append(df)
            if len(df) < 2000:     # 不满一页 → 到末尾
                break
            offset += 2000
        n = sum(len(x) for x in got) if got else 0
        stats[p] = n
        if n:
            frames.extend(got)
            print(f"  {p}: rows={n}", flush=True)

    if not frames:
        print("no express data")
        return 1

    full = pl.from_pandas(__import__("pandas").concat(frames, ignore_index=True))
    full = full.with_columns(
        pl.col("ann_date").str.to_date("%Y%m%d").alias("ann_date_d"),
        pl.col("end_date").str.to_date("%Y%m%d").alias("end_date_d"),
        pl.col("ts_code").alias("symbol"),
    )
    full = full.unique(subset=["symbol", "end_date_d", "ann_date_d"], keep="last")
    full = full.sort(["symbol", "end_date_d", "ann_date_d"])
    full.write_parquet(out)
    (OUTDIR / "_manifest.json").write_text(json.dumps(
        {"rows": full.height, "periods": stats, "cols": list(full.columns)},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"WROTE {out} rows={full.height} cols={len(full.columns)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())