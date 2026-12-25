#!/usr/bin/env python
"""R22 成品：enriched 全量重建（并行 + 跳过未变分区），TSP 源码零改动。

替代 R22 迭代期的 7 个临时脚本（v1~v6 + 探针），只保留最终有效路径。

实测（本机 12 核 / SSD，4121 分区 / 14,740,022 行）：
  原始（batch=1000，含 74 次 ext join）      191.01s  峰值 20.50 GiB
  R22-1 跳过 74 次 ext join                   81.21s  峰值  7.15 GiB
  R22-2 只算 14 个存储列（跳过自定义信号）      38.8s
  R22-3 跳过内容未变的分区（本脚本默认）        26.2s
全部中间结果经 4121/4121 分区逐位比对确认与原始产物一致。

四项关键依据（均来自实测，不是推断）：
  1. ENRICHED_STORAGE_COLS 不含任何 ext_* / signal_* 列，而 attach_ext_columns
     默认对 74 个 ext 配置各做一次 left join（每个约 1900 个分区）→ 传 names=∅。
  2. compute_signals 的 materialize/inject 对 14 个存储列零贡献 → 整段跳过。
  3. compute_indicators / compute_limit_signals 支持 needed 收窄，保留列逐位一致。
  4. 内容未变的分区重写的是同样的字节 → 先比对再决定是否写。

用法:
    python r22_rebuild.py                          # 跳过未变分区（日常）
    python r22_rebuild.py --force-changed 300      # 删 300 个分区模拟内容变化
    python r22_rebuild.py --workers 6 --polars-threads 2
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
DATA = REPO / "data"

# compute_limit_signals 文档声明的必需输入
LIMIT_INPUTS = frozenset({"change_pct", "vol_ratio_5d"})
# enriched 实际存储的、由 compute_limit_signals 产出的 3 列
STORED_LIMIT = frozenset({"turnover_rate", "consecutive_limit_ups", "consecutive_limit_downs"})
# 只让 pipeline 算换手率与涨跌停判定价；连板由 _fast_consecutive 在本进程算
PRICE_ONLY = frozenset({"turnover_rate", "limit_up_price", "limit_down_price"})
# worker 内单块股票数：分片已按 worker 过滤，块越大重扫越少、内存越高
CHUNK_SYMS = int(os.environ.get("R22_CHUNK_SYMS", "2000"))


def _fast_consecutive_both(df: pl.DataFrame) -> pl.DataFrame:
    """一次算涨停/跌停两组连板，替代 pipeline 里的双键 group_by。

    pipeline.compute_limit_signals 用的是
        _grp = (~is_limit).cum_sum().over("symbol")
        out  = is_limit.cum_sum().over("symbol", "_grp")      # 5865 只 × 大量分段，极贵
    这里等价地写成
        c      = is_limit.cum_sum().over("symbol")
        anchor = when(~is_limit).then(c)                       # 每段起点处的累计值
        out    = c - anchor.forward_fill().over("symbol").fill_null(0)
    判定口径（limit_price 为 null / raw_close>0 三分支）与 pipeline 完全一致。

    与旧版 `_fast_consecutive(df, up)` 逐位相同（实测 800 只 / 269 万行：连板两列 + 换手率
    全部 equals=True）。差异只在组织方式：涨跌两组放进同一次 with_columns，避免对
    symbol 做 6 次分组——旧版两次调用各做 3 次，新版 3 次做完两组。
    """
    fu = (
        pl.when(pl.col("limit_up_price").is_null()).then(None)
        .when(pl.col("raw_close") > 0).then(pl.col("raw_close") >= pl.col("limit_up_price"))
        .otherwise(None).cast(pl.Boolean)
    )
    fd = (
        pl.when(pl.col("limit_down_price").is_null()).then(None)
        .when(pl.col("raw_close") > 0).then(pl.col("raw_close") <= pl.col("limit_down_price"))
        .otherwise(None).cast(pl.Boolean)
    )
    cu = fu.cast(pl.UInt32).cum_sum().over("symbol")
    cd = fd.cast(pl.UInt32).cum_sum().over("symbol")
    au = pl.when(~fu.fill_null(False)).then(cu)
    ad = pl.when(~fd.fill_null(False)).then(cd)
    return (
        df.with_columns([fu.alias("_fu"), fd.alias("_fd"), cu.alias("_cu"), cd.alias("_cd"),
                         au.alias("_au"), ad.alias("_ad")])
        .with_columns([
            (pl.col("_cu") - pl.col("_au").forward_fill().over("symbol").fill_null(0)).alias("_ru"),
            (pl.col("_cd") - pl.col("_ad").forward_fill().over("symbol").fill_null(0)).alias("_rd"),
        ])
        .with_columns([
            pl.when(pl.col("_fu").fill_null(False)).then(pl.col("_ru")).otherwise(0)
            .cast(pl.UInt32).alias("consecutive_limit_ups"),
            pl.when(pl.col("_fd").fill_null(False)).then(pl.col("_rd")).otherwise(0)
            .cast(pl.UInt32).alias("consecutive_limit_downs"),
        ])
        .drop(["_fu", "_fd", "_cu", "_cd", "_au", "_ad", "_ru", "_rd"])
    )


def _worker(shard_id: int, syms: list[str], shard_file: str,
            staging_dir: str, polars_threads: int) -> tuple[int, float, int]:
    """算一个 symbol 分片，产出该分片的暂存 parquet。"""
    import gc as _gc

    os.environ["POLARS_MAX_THREADS"] = str(polars_threads)

    from app.indicators import pipeline
    from app.parquet import scan_daily_parquet, scan_parquet_compat

    factors = pipeline._load_factors(DATA / "adj_factor" / "all.parquet")
    inst = scan_parquet_compat(pipeline.parquet_glob(DATA / "instruments")).collect()
    shares = pipeline.load_share_history(DATA)

    out = Path(staging_dir) / f"shard-{shard_id:03d}.parquet"
    t0 = time.perf_counter()
    frames: list[pl.DataFrame] = []
    rows = 0
    # 分片文件已只含本 worker 的股票，不需要再按 500 只切块重扫（原来扫 3 次同一文件）。
    # 块大小做成可调：越大内存越高，越小重扫越多。默认 2000（5865/4≈1466 只 → 1 块）。
    for i in range(0, len(syms), CHUNK_SYMS):
        chunk = syms[i:i + CHUNK_SYMS]
        raw = (scan_daily_parquet(shard_file, glob=False)
               .filter(pl.col("symbol").is_in(chunk))
               .sort(["symbol", "date"]).collect(streaming=True))
        if raw.is_empty():
            continue
        bf = factors.filter(pl.col("symbol").is_in(chunk)) if not factors.is_empty() else factors
        bi = inst.filter(pl.col("symbol").is_in(chunk)) if not inst.is_empty() else inst
        bs = shares.filter(pl.col("symbol").is_in(chunk)) if not shares.is_empty() else shares

        # 只算 enriched 存储的 14 列（已证与全量路径逐位相同）
        d = pipeline.filter_halt_days(raw)
        d = d.with_columns(pl.col("close").alias("raw_close"),
                           pl.col("high").alias("raw_high"),
                           pl.col("low").alias("raw_low"))
        if not bf.is_empty():
            d = pipeline._apply_adj_factor(d, bf)
        d = d.sort(["symbol", "date"])
        d = pipeline.compute_indicators(d, needed=LIMIT_INPUTS)
        if not bi.is_empty():
            # pipeline 只算换手率 + 判定价；连板在本进程用单键前向填充算（逐位相同）
            d = pipeline.compute_limit_signals(d, bi, needed=PRICE_ONLY,
                                               historical_shares=bs)
            d = _fast_consecutive_both(d)
        float_cols = [c for c in d.columns if d[c].dtype.is_float()]
        if float_cols:
            d = d.with_columns([
                pl.when(pl.col(c).is_nan() | pl.col(c).is_infinite())
                .then(None).otherwise(pl.col(c)).alias(c) for c in float_cols
            ])
        s = pipeline._select_storage_cols(d).sort(["date", "symbol"])
        frames.append(s)
        rows += s.height
        del raw, d, bf, bi, bs
        _gc.collect()

    if frames:
        pl.concat(frames, how="diagonal_relaxed").write_parquet(out)
    del frames
    _gc.collect()
    return shard_id, time.perf_counter() - t0, rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--polars-threads", type=int, default=3)
    ap.add_argument("--encode-threads", type=int, default=8)
    ap.add_argument("--commit-threads", type=int, default=8)
    ap.add_argument("--compare-threads", type=int, default=8)
    ap.add_argument("--merge-chunks", type=int, default=15)
    ap.add_argument("--force-changed", type=int, default=0,
                    help="先删掉 N 个分区再重建，模拟内容变化的最坏工况")
    a = ap.parse_args()

    from app.enriched_generation import EnrichedPublication, _fsync_directory
    from app.parquet import scan_daily_parquet, scan_enriched_parquet

    base = DATA / "kline_daily_enriched"
    work = DATA / ".staging" / "enriched_rebuild" / uuid.uuid4().hex
    work.mkdir(parents=True, exist_ok=True)
    staging = work / "staging"
    staging.mkdir(parents=True, exist_ok=True)

    if a.force_changed:
        victims = sorted(base.glob("date=*"))[-a.force_changed:]
        for v in victims:
            shutil.rmtree(v, ignore_errors=True)
        print(f"[工况] 已删除 {len(victims)} 个分区", flush=True)

    t_all = time.perf_counter()

    # 1) 预切分：按 symbol 分片，避免每个 worker 重复扫全部 4121 个日K分区
    #    单趟扫描 + 主进程物化后分片写出。曾试过 4 路并行 sink_parquet，
    #    实测 3.4s → 4.5s（4 个线程重扫同一批 4121 个分区，磁盘争用更重），已回退。
    t0 = time.perf_counter()
    daily_files = sorted(str(p) for p in (DATA / "kline_daily").rglob("*.parquet"))
    lf = scan_daily_parquet(daily_files, glob=False)
    all_syms = (lf.select("symbol").unique().sort("symbol")
                .collect(streaming=True)["symbol"].to_list())
    per = max(1, -(-len(all_syms) // a.workers))
    shards = [all_syms[i:i + per] for i in range(0, len(all_syms), per)]
    full = lf.collect(streaming=True)   # 不排序：worker 分片内会自行 sort(["symbol","date"])
    shard_files = []
    for i, s in enumerate(shards):
        f = work / f"daily-{i:03d}.parquet"
        full.filter(pl.col("symbol").is_in(s)).write_parquet(f)
        shard_files.append(str(f))
    del full
    import gc
    gc.collect()
    t_split = time.perf_counter() - t0
    print(f"标的 {len(all_syms)} → {len(shards)} 片（预切分 {t_split:.1f}s）"
          f"  workers={a.workers} polars_threads={a.polars_threads}", flush=True)

    # 2) 并行计算
    t_c = time.perf_counter()
    ctx = get_context("spawn")
    with ctx.Pool(len(shards)) as pool:
        res = pool.starmap(_worker, [
            (i, s, shard_files[i], str(staging), a.polars_threads)
            for i, s in enumerate(shards)
        ])
    t_compute = time.perf_counter() - t_c
    total_rows = sum(r[2] for r in res)
    print(f"计算完成 {t_compute:.1f}s  共 {total_rows:,} 行", flush=True)

    staging_files = sorted(str(p) for p in staging.glob("shard-*.parquet"))

    # 3) 覆盖校验：缺已有日期分区就拒绝覆盖
    daily_dates = {p.name.removeprefix("date=")
                   for p in (DATA / "kline_daily").glob("date=*") if p.is_dir()}
    existing_dates = {p.name.removeprefix("date=")
                      for p in base.glob("date=*") if p.is_dir()}
    unique_dates = sorted(
        scan_enriched_parquet(staging_files, glob=False).select("date").unique()
        .collect()["date"].to_list()
    )
    rebuilt = {d.isoformat() if hasattr(d, "isoformat") else str(d) for d in unique_dates}
    missing = (existing_dates & daily_dates) - rebuilt
    if missing:
        raise RuntimeError(f"全量重建结果缺少已有日期分区,拒绝覆盖: {sorted(missing)[:5]}")

    # 4) 合并：先比对，只写内容真的变了的分区
    #    曾试过「单趟扫描 + 一次 partition_by」，实测反而更慢（扫描 2.1s → 2.7s，
    #    比对 0.9s → 1.7s），且容易把 date 列挪位。保留按日期块分批扫描。
    t_m = time.perf_counter()
    chunk = max(1, -(-len(unique_dates) // a.merge_chunks))
    jobs: list[tuple[Path, pl.DataFrame]] = []
    for ci in range(0, len(unique_dates), chunk):
        lo = unique_dates[ci]
        hi = unique_dates[min(ci + chunk, len(unique_dates)) - 1]
        block = (scan_enriched_parquet(staging_files, glob=False)
                 .filter((pl.col("date") >= lo) & (pl.col("date") <= hi))
                 .sort(["date", "symbol"]).collect(streaming=True))
        for date_df in block.partition_by("date"):
            ds = date_df["date"][0]
            ds_str = ds.isoformat() if hasattr(ds, "isoformat") else str(ds)
            jobs.append((base / f"date={ds_str}" / "part.parquet",
                         date_df.sort(["symbol"])))
    t_scan = time.perf_counter() - t_m

    def is_unchanged(job: tuple[Path, pl.DataFrame]) -> bool:
        out, df = job
        if not out.exists():
            return False
        try:
            return pl.read_parquet(out).equals(df)
        except Exception:  # noqa: BLE001 — 读不了就当变了，宁可重写
            return False

    t_cmp = time.perf_counter()
    with ThreadPoolExecutor(max_workers=a.compare_threads) as ex:
        flags = list(ex.map(is_unchanged, jobs))
    t_compare = time.perf_counter() - t_cmp
    todo = [j for j, f in zip(jobs, flags, strict=True) if not f]
    print(f"扫描 {t_scan:.1f}s  比对 {t_compare:.1f}s  "
          f"未变 {len(jobs) - len(todo)}，需写 {len(todo)}", flush=True)

    written = 0
    t_encode = t_replace = 0.0
    if todo:
        pub = EnrichedPublication(DATA, "stock", recover=True, claim_wait_s=60.0)
        pub.begin()

        pending = []
        for out, df in todo:
            out.parent.mkdir(parents=True, exist_ok=True)
            pending.append((out, df, out.with_name(f".{out.name}.{uuid.uuid4().hex}.tmp")))

        def encode(job: tuple[Path, pl.DataFrame, Path]) -> None:
            _, df, tmp = job
            df.write_parquet(tmp)
            with tmp.open("r+b") as fh:
                fh.flush()
                os.fsync(fh.fileno())

        t_e = time.perf_counter()
        with ThreadPoolExecutor(max_workers=a.encode_threads) as ex:
            list(ex.map(encode, pending))
        t_encode = time.perf_counter() - t_e

        rec_lock = threading.Lock()
        counters = {"n": 0}

        def commit_one(job: tuple[Path, pl.DataFrame, Path]) -> None:
            out, df, tmp = job
            os.replace(tmp, out)
            _fsync_directory(out.parent)
            with rec_lock:
                pub._record_changed_partition(df, out)
                counters["n"] += df.height

        t_r = time.perf_counter()
        with ThreadPoolExecutor(max_workers=a.commit_threads) as ex:
            list(ex.map(commit_one, pending))
        t_replace = time.perf_counter() - t_r
        written = counters["n"]
        pub._changed = True
        pub.commit()

    t_merge = time.perf_counter() - t_m
    print(f"合并 {t_merge:.1f}s（扫描 {t_scan:.1f} + 比对 {t_compare:.1f} + "
          f"编码 {t_encode:.1f} + 落盘 {t_replace:.1f}）", flush=True)

    shutil.rmtree(work, ignore_errors=True)
    dt = time.perf_counter() - t_all
    print(f"\n总 {dt:.1f}s = 切分 {t_split:.1f} + 计算 {t_compute:.1f} + 合并 {t_merge:.1f}"
          f"   写入 {written:,} 行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
