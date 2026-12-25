"""按契约口径重新拉取 ETF 日K + enriched。

背景: provider(fuyao) 内部把源站「股」floor(/100) 成「手」, 个股由
normalizer.derive_daily_contract() 再 ×100 还原; ETF 走 index_sync._persist_etf_frame
直接落盘, 早先漏了这一步 ⇒ volume 停在手、amount 已是元, amount/(volume*price)≈100。
index_sync 已在落盘前调用 _contract_volume() 修正。

本脚本直接调用生产同步函数(无独立 HTTP 入口, 生产上由 daily_pipeline 调用)。

用法: backend/.venv/bin/python scripts/resync_etf_contract.py [--days 500]
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=500)
    args = ap.parse_args()

    from app.data_providers import custom as custom_sources
    from app.repository import DataStore, KlineRepository
    from app.services import index_sync
    from app.tickflow.policy import detect_capabilities

    try:
        custom_sources.load_all()
    except Exception as exc:  # noqa: BLE001
        print(f"自定义源加载失败(继续): {exc}")

    store = DataStore()
    repo = KlineRepository(store)
    capset = detect_capabilities()
    print(f"capabilities: {len(capset.all())}")

    end = datetime.now()
    start = end - timedelta(days=args.days)
    print(f"ETF 日K 拉取窗口: {start:%Y-%m-%d} ~ {end:%Y-%m-%d}")

    def _chunk(cur: int, tot: int) -> None:
        if cur == tot or cur % 20 == 0:
            print(f"  批次 {cur}/{tot}", flush=True)

    t0 = time.time()
    rows = index_sync.sync_and_persist_etf_daily(
        repo, capset,
        start_date=start,
        end_date=end,
        on_chunk_done=_chunk,
    )
    print(f"\n完成: {rows:,} 行, 耗时 {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
