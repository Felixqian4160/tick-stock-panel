#!/usr/bin/env python3
"""构建每年 3/6/9/12 月回看因子值库 — data/research/factor_matrix_lb/{year}/lb{3,6,9,12}.parquet

语义: 每个库 = 当前可用因子(排除中间/ext/含virtual) × 全部股票 × 当年交易日 的逐日因子值,
      其中每个因子值 = 该日往前 N 个月滚动窗口的均值 (rolling mean, 方向敏感),
      N ∈ {3,6,9,12} => 每库 495 因子。

关键: 12 月回看窗口 = 252 交易日 > 单年 243 日, 必须用前一年作为 warmup,
      滚动计算后再裁剪出当年, 否则 9/12 月回看全年为 null。
用法: python3 scripts/build_lookback_value_libs.py <year> [--lb "3,6,9,12"] [--wpm 21]
"""
import argparse
import json
import time
from pathlib import Path

import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
VAL_DIR = PROJ / "data/factor_values"
OUT_DIR = PROJ / "data/research/factor_matrix_lb"
LIST_FILE = PROJ / "data/research/factor_matrix/usable_factors_495.json"


def list_usable_factors() -> list[str]:
    """当前可用因子 = 非中间(uf_mid_/uf_csr_/uf_rank_)/非ext/含virtual。"""
    import json as _json
    import urllib.request
    r = _json.loads(urllib.request.urlopen(
        urllib.request.Request("http://127.0.0.1:3018/api/factors"), timeout=60).read())
    items = r if isinstance(r, list) else r.get("factors", r.get("items", []))
    avail = [it["id"] for it in items
             if not it["id"].startswith(("uf_mid_", "uf_csr_", "uf_rank_", "ext_"))]
    return sorted(avail)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("--lb", default="3,6,9,12")
    ap.add_argument("--wpm", type=int, default=21, help="每月交易日数")
    args = ap.parse_args()
    year = args.year

    usable = list_usable_factors()
    print(f"当前可用因子(含virtual): {len(usable)}", flush=True)
    LIST_FILE.parent.mkdir(parents=True, exist_ok=True)
    LIST_FILE.write_text(json.dumps(usable, ensure_ascii=False, indent=1))

    # 输入: 当前年 + 前一年 (warmup)。2015 无前一年 -> 跳过。
    src_y = VAL_DIR / f"{year}.parquet"
    src_p = VAL_DIR / f"{year-1}.parquet"
    if not src_y.exists():
        print(f"缺面板: {src_y}")
        return 1
    if not src_p.exists():
        print(f"⚠️ 缺前一年 {src_p}, 无法构造 {year} 的 9/12 月回看, 跳过")
        return 2
    t0 = time.time()
    dfy = pl.read_parquet(src_y)
    dfp = pl.read_parquet(src_p, columns=dfy.columns)  # 同列集
    df = pl.concat([dfp, dfy], how="vertical_relaxed")
    have = set(df.columns)
    usable_ok = [f for f in usable if f in have]
    print(f"面板内可用因子: {len(usable_ok)} (输入 {df.shape} = 前年+当年)", flush=True)

    base_cols = ["symbol", "date"] + [c for c in ("open", "high", "low", "close", "volume", "amount")
                                      if c in df.columns]
    df = df.select(base_cols + usable_ok).sort(["symbol", "date"])

    # 当年日期集合 (裁剪用)
    year_dates = set(dfy["date"].unique().to_list())

    for lb_s in args.lb.split(","):
        lb = int(lb_s)
        W = lb * args.wpm
        # 容忍窗口内少量缺失: min_samples = 70% 窗口, 避免冷启动 null(如 252 日因子
        # 每年初需 2 年 warmup, 只有 1 年时年初 9 天 null) 让整列滚动变 null
        MS = max(1, int(W * 0.7))
        t0 = time.time()
        exprs = [pl.col(f).rolling_mean(window_size=W, min_samples=MS).alias(f)
                 for f in usable_ok]
        out = (df.group_by("symbol", maintain_order=True)
                 .agg([pl.col("date"), *exprs])
                 .explode(["date", *usable_ok]))
        # 裁剪出当年
        out = out.filter(pl.col("date").is_in(year_dates)).sort(["symbol", "date"])
        ydir = OUT_DIR / str(year)
        ydir.mkdir(parents=True, exist_ok=True)
        fp = ydir / f"lb{lb}.parquet"
        out.write_parquet(fp)
        nulls = out.null_count().to_series().sum() if out.height else 0
        print(f"lb{lb}: {out.shape}, nulls={nulls} -> {fp} ({fp.stat().st_size/1e6:.0f}MB, {time.time()-t0:.1f}s)",
              flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())