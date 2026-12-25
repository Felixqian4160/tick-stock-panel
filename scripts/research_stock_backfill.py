#!/usr/bin/env python3
"""一次性 A股日线历史缺口补全 — 调用 TSP 原生 sync_and_persist_daily_batch。

背景 (2026-11-23 审计):
  - kline_daily 中 922 只股票 2005-2009 年整段缺失 (约 466 万行);
  - free-api 数据源有该段数据, 本地未拉取;
  - 抽样 30 只: 2004 年 30/30 有数据, 2005 年 0/30 -> 缺口边界约 2004-06 ~ 2010-01。

用法:
  冒烟(单股票): python scripts/research_stock_backfill.py --symbol 600000.SH --start 2004-06-01 --end 2010-01-01
  全量:        python scripts/research_stock_backfill.py --start 2004-06-01 --end 2010-01-01
"""
import argparse
import asyncio
import sys
from datetime import datetime
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
sys.path.insert(0, str(PROJ / "backend"))

argp = argparse.ArgumentParser()
argp.add_argument("--symbol", default=None, help="仅补这一只(冒烟)")
argp.add_argument("--start", default="2004-06-01", help="补全起始日")
argp.add_argument("--end", default="2010-01-01", help="补全截止日")
args = argp.parse_args()


async def main() -> None:
    from app.config import settings
    from app.tickflow.repository import DataStore, KlineRepository
    from app.tickflow.policy import detect_capabilities
    from app.services import kline_sync

    store = DataStore()
    repo = KlineRepository(store)
    capset = detect_capabilities()
    print(f"data_dir={settings.data_dir}", flush=True)

    start_date = datetime.strptime(args.start, "%Y-%m-%d")
    end_date = datetime.strptime(args.end, "%Y-%m-%d")

    if args.symbol:
        symbols = [args.symbol]
    else:
        # 从缺失审计清单读取目标股 (避免枚举 bug 只取前 100 分区)
        import json
        # 合并两个清单: 旧 2005-2009 断档 + 新 2010-2025 中间段
        all_syms = []
        for manifest_path in [Path("/tmp/backfill_targets.json"), Path("/tmp/backfill_mid_gap.json")]:
            if manifest_path.exists():
                manifest = json.loads(manifest_path.read_text())
                all_syms.extend(manifest.get("all", manifest.get("symbols", [])))
        symbols = list(dict.fromkeys(all_syms))
        print(f"从两个清单读取 {len(symbols)} 只目标股", flush=True)
        if not symbols:
            # 兜底: 从现有 kline_daily 提取全部 symbol
            import polars as pl
            base = settings.data_dir
            parts = sorted(Path(base).glob("kline_daily/date=*"))
            if not parts:
                print("无 kline_daily 分区, 无法枚举股票", flush=True)
                return
            syms = (pl.scan_parquet([str(p) for p in parts[:100]])
                    .select("symbol").unique().collect()["symbol"].to_list())
            print(f"兜底枚举到 {len(syms)} 只股票", flush=True)
            symbols = syms

    failed: list[str] = []
    written = kline_sync.sync_and_persist_daily_batch(
        symbols,
        repo,
        capset,
        start_date=start_date,
        end_date=end_date,
        zero_row_out=None,
        failed_out=failed,
    )
    print(f"WRITTEN_ROWS={written}", flush=True)
    print(f"FAILED={len(failed)}  {failed[:10]}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())