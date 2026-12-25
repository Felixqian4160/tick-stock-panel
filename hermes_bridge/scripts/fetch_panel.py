"""B1 前置：把全池历史 + 124 个 `signal_*` 列缓存到本地 parquet。

只读 GET `/api/kline/daily`（TSP 服务端已算好信号列），不调用任何写盘接口。
缓存命中即跳过（`--force` 强制重抓），供 5-offset 回测反复复用。

运行（backend venv，需要 polars）:
    ../backend/.venv/bin/python scripts/fetch_panel.py [--max-symbols N] [--workers 8] [--force]
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE))

import polars as pl  # noqa: E402

from bridge.runner import load_pool  # noqa: E402
from bridge.tsp_client import TspClient, TspError  # noqa: E402

OUT = BRIDGE / "out"
CACHE = OUT / "cache" / "signal_panel.parquet"
KEEP_EXTRA = ("date", "symbol", "close", "open", "volume", "amount")


def _fetch_one(client: TspClient, symbol: str) -> list[dict] | None:
    for attempt in (1, 2):
        try:
            rows = client.daily(symbol, days=2000)
        except TspError:
            if attempt == 2:
                return None
            continue
        if not rows:
            return None
        sig_cols = [k for k in rows[-1] if k.startswith("signal_")]
        keep = [k for k in KEEP_EXTRA if k in rows[-1]] + sig_cols
        return [{k: r.get(k) for k in keep} for r in rows]
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-symbols", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    if CACHE.is_file() and not a.force:
        df = pl.read_parquet(CACHE)
        print(f"[cache] {CACHE.name}: {df.height} 行 / {df.width} 列 / "
              f"{df['symbol'].n_unique()} 标的 — 已存在，跳过抓取（--force 重抓）")
        return 0

    symbols = load_pool()
    if a.max_symbols:
        symbols = symbols[: a.max_symbols]
    print(f"[fetch] {len(symbols)} 只 × days=2000, workers={a.workers}", flush=True)

    client = TspClient(timeout=90)
    frames: list[pl.DataFrame] = []
    failed: list[str] = []
    t0 = time.time()

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(_fetch_one, client, s): s for s in symbols}
        for i, fut in enumerate(as_completed(futs), 1):
            sym = futs[fut]
            rows = fut.result()
            if not rows:
                failed.append(sym)
                continue
            frames.append(pl.DataFrame(rows))
            if i % 50 == 0 or i == len(symbols):
                el = time.time() - t0
                print(f"  {i}/{len(symbols)} 完成 | 失败 {len(failed)} | {el:.0f}s "
                      f"| ETA {el / i * (len(symbols) - i):.0f}s", flush=True)

    if not frames:
        print("[error] 无任何数据返回", file=sys.stderr)
        return 1

    df = pl.concat(frames, how="diagonal_relaxed").sort(["date", "symbol"])
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(CACHE)
    sig_n = len([c for c in df.columns if c.startswith("signal_")])
    print(f"[done] {df.height} 行 × {df.width} 列（signal {sig_n}）| "
          f"{df['symbol'].n_unique()} 标的 | {df['date'].min()} ~ {df['date'].max()} | "
          f"失败 {len(failed)} | 写入 {CACHE}")
    if failed:
        (OUT / "cache" / "fetch_failed.txt").write_text("\n".join(failed), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
