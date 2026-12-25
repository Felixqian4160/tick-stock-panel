"""构建时点成分股 (point-in-time universe) —— 消除幸存者偏差。

问题: universe_813.json 是 2026 年的 HS300∪CSI500 名单。
      用它过滤 2010 年的数据, 只会留下"活到今天且今天仍是大盘股"的股票,
      当年已退市/被调出的股票全被剔除 → 回测收益被系统性高估。

方案: 每月拉一次 HS300(000300.SH) + CSI500(000905.SH) 成分股,
      生成 date → 成分股集合 的映射。
      回测在 t 日只用 t 日之前的最近一次快照, 严格时点正确。

产物: data/universe_pit/constituents.parquet
      列: snapshot_date, symbol, index_code, weight
用法: python build_pit_universe.py [--start 20100101]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import polars as pl

ROOT = Path("/media/felix/f/quant/tsp/tick-stock-panel")
sys.path.insert(0, str(ROOT / "backend"))

from app.plugins.tushare.provider import TushareProvider  # noqa: E402

OUT = ROOT / "data/universe_pit"
INDICES = ("000300.SH", "000905.SH")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="20100101")
    ap.add_argument("--end", default="20261211")
    ap.add_argument("--sleep", type=float, default=0.4)
    args = ap.parse_args()

    provider = TushareProvider()
    pro = provider._client()
    OUT.mkdir(parents=True, exist_ok=True)

    # index_weight 单次区间查询有 7000 行上限 (≈23 个月 × 300 只),
    # 一次拉 2010-2026 会被静默截断成只剩最近两年 —— 必须按年分段拉。
    y0, y1 = int(args.start[:4]), int(args.end[:4])
    all_frames: list[pl.DataFrame] = []
    for code in INDICES:
        print(f"拉取 {code} {y0}~{y1} (按年分段) ...", flush=True)
        got = 0
        for y in range(y0, y1 + 1):
            s = f"{y}0101" if y > y0 else args.start
            e = f"{y}1231" if y < y1 else args.end
            try:
                raw = pro.index_weight(index_code=code, start_date=s, end_date=e)
            except Exception as exc:  # noqa: BLE001
                print(f"  {code} {y} 失败: {type(exc).__name__}: {exc}", flush=True)
                time.sleep(1.0)
                continue
            if raw is None or len(raw) == 0:
                time.sleep(args.sleep)
                continue
            df = pl.from_pandas(raw.rename(columns={"con_code": "symbol"}))
            df = df.with_columns(pl.col("trade_date").cast(pl.Utf8).alias("snapshot_date"))
            df = df.select(["snapshot_date", "symbol", "index_code", "weight"])
            all_frames.append(df)
            got += len(df)
            time.sleep(args.sleep)
        print(f"  完成: {got:,} 行", flush=True)

    if not all_frames:
        print("无数据")
        return

    merged = pl.concat(all_frames, how="diagonal_relaxed")
    merged = merged.unique(subset=["snapshot_date", "symbol", "index_code"], keep="last")
    merged = merged.sort(["snapshot_date", "symbol"])

    dest = OUT / "constituents.parquet"
    merged.write_parquet(dest)

    print(f"\n写入 {dest}")
    print(f"  总行数 {merged.height:,}")
    print(f"  快照日期 {merged['snapshot_date'].n_unique()} 个: "
          f"{merged['snapshot_date'].min()} ~ {merged['snapshot_date'].max()}")
    print(f"  覆盖股票 {merged['symbol'].n_unique():,} 只")

    # 逐年规模
    print("\n  各年成分股数 (HS300 ∪ CSI500):")
    by_year = (
        merged.with_columns(pl.col("snapshot_date").str.slice(0, 4).alias("year"))
        .group_by("year")
        .agg([
            pl.col("snapshot_date").n_unique().alias("快照数"),
            pl.col("symbol").n_unique().alias("股票数"),
        ])
        .sort("year")
    )
    for r in by_year.to_dicts():
        print(f"    {r['year']}: {r['股票数']:>4d} 只 / {r['快照数']} 个快照")


if __name__ == "__main__":
    main()
