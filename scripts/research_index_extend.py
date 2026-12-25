#!/usr/bin/env python3
"""一次性指数历史补全脚本 — 调用 TSP 原生服务函数 sync_and_persist_index_daily。

不改任何 TSP 代码，仅复用项目自带的数据同步服务（与盘后管道同一路径）。
用法:
  冒烟(单指数): python scripts/research_index_extend.py --symbol 000300.SH --start 2010-01-01
  全量(全部):   python scripts/research_index_extend.py --start 2010-01-01
"""
import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
sys.path.insert(0, str(PROJ / "backend"))

argp = argparse.ArgumentParser()
argp.add_argument("--symbol", default=None, help="仅补这一只(冒烟)")
argp.add_argument("--start", default="2010-01-01", help="补全起始日")
argp.add_argument("--end", default="2026-11-20", help="补全截止日")
argp.add_argument("--days", type=int, default=None, help="向前N天(与start互斥)")
args = argp.parse_args()


async def main() -> None:
    from app.config import settings
    from app.tickflow.repository import DataStore, KlineRepository
    from app.tickflow.capabilities import Cap
    from app.tickflow.policy import detect_capabilities
    from app.services import index_sync

    store = DataStore()
    repo = KlineRepository(store)
    capset = detect_capabilities()
    print(f"data_dir={settings.data_dir}", flush=True)
    print(f"KLINE_DAILY_BATCH={capset.has(Cap.KLINE_DAILY_BATCH)}", flush=True)

    if args.days:
        end_date = datetime.strptime(args.end, "%Y-%m-%d")
        start_date = end_date - timedelta(days=args.days)
    else:
        start_date = datetime.strptime(args.start, "%Y-%m-%d")
        end_date = datetime.strptime(args.end, "%Y-%m-%d")

    symbols_override = [args.symbol] if args.symbol else None
    written = index_sync.sync_and_persist_index_daily(
        repo,
        capset,
        start_date=start_date,
        end_date=end_date,
        symbols_override=symbols_override,
    )
    print(f"WRITTEN_ROWS={written}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())