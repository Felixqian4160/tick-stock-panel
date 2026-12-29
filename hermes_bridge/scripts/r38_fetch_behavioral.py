#!/usr/bin/env python
# ruff: noqa: B007, SIM113
"""R38 行为数据抓取：龙虎榜 / 机构席位 / 两融 / 大宗交易（全部免费档）。

按接口特性分两种拉取策略（实测决定，不是猜的）：
  - `top_list` / `top_inst`：**只接受 trade_date**（按 ts_code 报「必填参数, trade_date」）
    → 按交易日 × 1927 天
  - `margin_detail` / `block_trade`：**支持 ts_code + 日期区间**
    → 按 ts_code 拉**一次全历史**（2019-2026），再按年切片；不要每年重拉（会 8 倍浪费）

调用量：1927×2 + 1337×2 ≈ 6.5 千次；全局限速 2.8 次/秒 → 约 40 分钟。

设计要点（R37 §9 教训直接落地）：
  - **失败不落盘**：任一年分块有失败 → 不写 year=YYYY.parquet，重跑自动重试；
  - **并发 + 全局限速**：4 线程 + 全局令牌桶（接口上限 200 次/分钟）；
  - **断点续跑**：ts_code 源先落 cache/ 再切片，year= 存在则跳过；
  - **原样保留**：源字段名不改，只追加 symbol / date 派生列（TSP 字段契约）。

用法：
  /usr/bin/python3.14 hermes_bridge/scripts/r38_fetch_behavioral.py
  /usr/bin/python3.14 hermes_bridge/scripts/r38_fetch_behavioral.py --only 2025
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r38_behavioral"
CACHE = OUTDIR / "cache"
BACKEND = PROJECT / "backend"

START = "20190101"
END = "20261231"
BY_CODE = ("margin_detail", "block_trade")   # 支持 ts_code + 区间
BY_DATE = ("top_list", "top_inst")           # 只接受 trade_date


class RateLimiter:
    """全局令牌桶：跨线程的总调用速率不超过 rate 次/秒。"""

    def __init__(self, rate: float) -> None:
        self.interval = 1.0 / rate
        self.lock = threading.Lock()
        self.next_at = 0.0

    def acquire(self) -> None:
        with self.lock:
            now = time.monotonic()
            wait = max(0.0, self.next_at - now)
            self.next_at = max(now, self.next_at) + self.interval
        if wait > 0:
            time.sleep(wait)


def get_pro():
    sys.path.insert(0, str(BACKEND))
    from app import secrets_store
    k = secrets_store.get_env_backed_secret("tushare_api_key", "TUSHARE_API_KEY")
    import tushare as ts
    return ts.pro_api(k)


def trade_dates() -> list[str]:
    """用研究面板的交易日轴（与收益矩阵严格对齐），转成 YYYYMMDD。"""
    d = np.load(HERE / "out" / "_cache_dates.npy").astype(str)
    return [x.replace("-", "") for x in d]


def _call(pro, limiter: RateLimiter, meth: str, **kw) -> pd.DataFrame | None:
    """限速 + 重试一次；彻底失败返回 None（调用方据此判定不落盘）。"""
    for attempt in (1, 2):
        limiter.acquire()
        try:
            return getattr(pro, meth)(**kw)
        except Exception as e:  # noqa: BLE001
            print(f"    {meth} {kw} err(#{attempt}) {str(e)[:70]}", flush=True)
            time.sleep(1.0 * attempt)
    return None


def fetch_by_code(pro, limiter, syms, workers: int) -> dict[str, pl.DataFrame] | None:
    """拉 ts_code 源的全历史（只拉一次）；失败返回 None。"""
    CACHE.mkdir(parents=True, exist_ok=True)
    out: dict[str, pl.DataFrame] = {}
    for meth in BY_CODE:
        target = CACHE / f"{meth}.parquet"
        if target.exists():
            out[meth] = pl.read_parquet(target)
            print(f"[cache] {meth} rows={out[meth].height}", flush=True)
            continue
        frames, fails = [], 0
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_call, pro, limiter, meth, ts_code=s,
                              start_date=START, end_date=END): s for s in syms}
            done = 0
            for fut, s in futs.items():
                r = fut.result()
                done += 1
                if r is None:
                    fails += 1
                elif len(r):
                    frames.append(r)
                if done % 300 == 0:
                    print(f"    {meth} {done}/{len(syms)} fails={fails}", flush=True)
        if fails:
            print(f"[incomplete] {meth} fails={fails} → 不落 cache，需重跑", flush=True)
            return None
        df = pl.from_pandas(pd.concat(frames, ignore_index=True)) if frames else pl.DataFrame()
        df.write_parquet(target)
        out[meth] = df
        print(f"[done] {meth} rows={df.height} cols={len(df.columns)}", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--rate", type=float, default=2.8, help="全局调用速率上限（次/秒）")
    ap.add_argument("--only", type=int, default=None)
    args = ap.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    dates = trade_dates()
    print(f"交易日 {len(dates)} 天：{dates[0]} → {dates[-1]}", flush=True)
    pro = get_pro()
    limiter = RateLimiter(args.rate)
    syms = [str(s) for s in np.load(HERE / "out" / "_cache_symbols.npy")]

    # ── 阶段 A：ts_code 源（两融 / 大宗）全历史，一次 ──────────────
    print("=== 阶段 A：按 ts_code 拉全历史（两融 / 大宗）===", flush=True)
    code_data = fetch_by_code(pro, limiter, syms, args.workers)
    if code_data is None:
        print("阶段 A 失败：不生成任何 year= 文件", flush=True)
        return 1

    by_year: dict[str, list[str]] = {}
    for d in dates:
        by_year.setdefault(d[:4], []).append(d)

    # ── 阶段 B：按年切片 + 拉 trade_date 源（龙虎榜 / 机构席位）──
    for year, ds in sorted(by_year.items()):
        yi = int(year)
        if args.only is not None and yi != args.only:
            continue
        target = OUTDIR / f"year={year}.parquet"
        if target.exists() and args.only is None:
            print(f"[skip] {target.name}", flush=True)
            continue
        print(f"[year {year}] {len(ds)} 交易日", flush=True)

        panels: list[pl.DataFrame] = []

        # ① trade_date 源
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {}
            for meth in BY_DATE:
                for d in ds:
                    futs[ex.submit(_call, pro, limiter, meth, trade_date=d)] = (meth, d)
            frames: dict[str, list] = {m: [] for m in BY_DATE}
            fails = 0
            done = 0
            for fut in futs:
                meth, d = futs[fut]
                r = fut.result()
                done += 1
                if r is None:
                    fails += 1
                elif len(r):
                    frames[meth].append(r)
                if done % 400 == 0:
                    print(f"    {done}/{len(futs)} fails={fails}", flush=True)
        if fails:
            print(f"[incomplete] {year} fails={fails} → 不落盘，需重跑 --only {year}",
                  flush=True)
            continue

        for meth in BY_DATE:
            if not frames[meth]:
                print(f"  {meth}: 0 行", flush=True)
                continue
            df = pl.from_pandas(pd.concat(frames[meth], ignore_index=True)).with_columns(
                pl.col("trade_date").str.to_date("%Y%m%d").alias("date"),
                pl.col("ts_code").alias("symbol"))
            if meth == "top_list":
                agg = df.group_by(["date", "symbol"]).agg(
                    pl.col("net_rate").last().alias("lhb_net_rate"),
                    pl.col("net_amount").last().alias("lhb_net_amount"),
                    pl.col("amount").last().alias("lhb_amount"),
                    pl.lit(1.0).alias("lhb_flag"))
            else:  # top_inst
                agg = df.group_by(["date", "symbol"]).agg(
                    pl.col("net_buy").sum().alias("inst_net"),
                    pl.col("buy").sum().alias("inst_buy"),
                    pl.col("sell").sum().alias("inst_sell"))
            panels.append(agg)
            print(f"  {meth}: {df.height} 行 → {agg.height} 组", flush=True)

        # ② ts_code 源：按年切片
        for meth in BY_CODE:
            df = code_data[meth]
            if df.height == 0:
                print(f"  {meth}: 全历史 0 行", flush=True)
                continue
            sub = df.with_columns(
                pl.col("trade_date").str.to_date("%Y%m%d").alias("date"),
                pl.col("ts_code").alias("symbol"))
            sub = sub.filter((pl.col("date") >= pl.date(yi, 1, 1))
                             & (pl.col("date") <= pl.date(yi, 12, 31)))
            if sub.height == 0:
                print(f"  {meth}: 该年 0 行", flush=True)
                continue
            if meth == "margin_detail":
                agg = sub.group_by(["date", "symbol"]).agg(
                    pl.col("rzye").last().alias("mg_rzye"),
                    pl.col("rzmre").last().alias("mg_rzmre"),
                    pl.col("rqye").last().alias("mg_rqye"),
                    pl.col("rzrqye").last().alias("mg_rzrqye"))
            else:  # block_trade：金额加权均价
                agg = sub.group_by(["date", "symbol"]).agg(
                    (pl.col("price") * pl.col("amount")).sum().alias("_amt_px"),
                    pl.col("amount").sum().alias("blk_amount"),
                    pl.col("vol").sum().alias("blk_vol"))
                agg = agg.with_columns(
                    (pl.col("_amt_px") / pl.col("blk_amount")).alias("blk_vwap")
                ).drop("_amt_px")
            panels.append(agg)
            print(f"  {meth}: {sub.height} 行 → {agg.height} 组", flush=True)

        if not panels:
            print(f"[warn] {year} 无任何面板，跳过", flush=True)
            continue

        wide = panels[0]
        for pnl in panels[1:]:
            wide = wide.join(pnl, on=["date", "symbol"], how="full", coalesce=True)
        wide = wide.sort(["date", "symbol"])
        wide.write_parquet(target)
        print(f"[done] {target.name} rows={wide.height} cols={len(wide.columns)}", flush=True)

    files = sorted(OUTDIR.glob("year=*.parquet"))
    if files:
        full = pl.concat([pl.read_parquet(f) for f in files], how="diagonal_relaxed")
        full.write_parquet(OUTDIR / "part.parquet")
        (OUTDIR / "_manifest.json").write_text(json.dumps(
            {"years": len(files), "rows": full.height, "cols": list(full.columns)},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"WROTE part.parquet rows={full.height} cols={len(full.columns)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
