#!/usr/bin/env python
"""R39 分析师研报路线：拉取 akshare `stock_research_report_em` → data/research/r39_analyst/。

数据源：东方财富公开研报列表（akshare 封装），免费、无需采购，历史 2017-01 → 今。

两个必须区分的异常：
  - `KeyError: 'infoCode'` = **该股无研报**（实测 000009/000010/000011）→ 按「空」处理，
    记入 no_data 清单，**不计失败**。若把它当失败，整个抓取会永久无法落盘。
  - 其它异常（网络/解析）= 真失败 → 该分块不落盘，须 `--only` 重跑（R37 教训）。

用法：
  TQDM_DISABLE=1 /usr/bin/python3.14 hermes_bridge/scripts/r39_fetch_analyst.py [--chunks 10] [--only N]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUTDIR = PROJECT / "data" / "research" / "r39_analyst"

KEEP = ["symbol", "date", "rating", "inst", "report_name", "industry"]


def fetch_one(sym: str):
    """sym 为 TSP 口径 `000001.SZ`；接口只要 6 位代码。返回 (df|None, 是否无数据, 错误|None)。"""
    import akshare as ak
    code = sym.split(".")[0]
    try:
        d = ak.stock_research_report_em(symbol=code)
    except KeyError as e:  # 无研报：底层 json 缺 infoCode 字段
        if "infoCode" in str(e):
            return None, True, None
        return None, False, f"KeyError {e}"
    except Exception as e:  # noqa: BLE001
        return None, False, f"{type(e).__name__}: {str(e)[:80]}"
    if d is None or len(d) == 0:
        return None, True, None
    out = pl.DataFrame({
        "date": d["日期"].astype(str).tolist(),
        "rating": d["东财评级"].astype(str).tolist(),
        "inst": d["机构"].astype(str).tolist(),
        "report_name": d["报告名称"].astype(str).tolist(),
        "industry": d["行业"].astype(str).tolist() if "行业" in d.columns else [""] * len(d),
    }).with_columns(pl.lit(sym).alias("symbol"))
    return out.select(KEEP), False, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks", type=int, default=10)
    ap.add_argument("--sleep", type=float, default=0.45, help="每次调用后休眠秒数（礼貌限速）")
    ap.add_argument("--only", type=int, default=None, help="只重跑指定 chunk")
    ap.add_argument("--limit", type=int, default=None, help="只跑前 N 只（冒烟测试）")
    args = ap.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    syms = [str(s) for s in np.load(HERE / "out" / "_cache_symbols.npy")]
    if args.limit:
        syms = syms[: args.limit]
    n = len(syms)
    size = (n + args.chunks - 1) // args.chunks
    print(f"symbols={n} chunks={args.chunks} size={size}", flush=True)

    no_data_all: list[str] = []
    for ci in range(args.chunks):
        if args.only is not None and ci != args.only:
            continue
        part = OUTDIR / f"chunk={ci:02d}.parquet"
        if part.exists() and args.only is None:
            print(f"[skip] {part.name}", flush=True)
            continue
        seg = syms[ci * size:(ci + 1) * size]
        frames, fails, no_data = [], 0, []
        t0 = time.time()
        for s in seg:
            df, empty, err = fetch_one(s)
            if err:
                fails += 1
                print(f"  {s} ERR {err}", flush=True)
                time.sleep(1.0)
                continue
            if empty:
                no_data.append(s)
            else:
                frames.append(df)
            time.sleep(args.sleep)
        if fails:
            print(f"[incomplete] {part.name} fails={fails} → 不落盘，需重跑 --only {ci}", flush=True)
            continue
        if frames:
            pl.concat(frames, how="diagonal_relaxed").write_parquet(part)
            rows = sum(len(f) for f in frames)
            print(f"[done] {part.name} rows={rows} have={len(frames)} nodata={len(no_data)} "
                  f"({time.time()-t0:.0f}s)", flush=True)
        else:
            print(f"[done] {part.name} rows=0 nodata={len(no_data)} ({time.time()-t0:.0f}s)", flush=True)
        no_data_all.extend(no_data)

    # 汇总
    parts = sorted(OUTDIR.glob("chunk=*.parquet"))
    if not parts:
        print("[warn] 无分块产物", flush=True)
        return 1
    df = pl.concat([pl.read_parquet(p) for p in parts], how="diagonal_relaxed")
    df.write_parquet(OUTDIR / "part.parquet")
    meta = {
        "source": "akshare.stock_research_report_em (东方财富研报列表)",
        "rows": df.height,
        "symbols": df["symbol"].n_unique(),
        "chunks": len(parts),
        "date_min": df["date"].min(),
        "date_max": df["date"].max(),
        "no_data_symbols": len(no_data_all),
        "no_data_sample": sorted(no_data_all)[:20],
        "excluded_columns": [
            "2026/2027/2028-盈利预测-收益|市盈率（绝对年份命名；8.3% 非空；旧研报全 NaN → 不可用于历史）",
            "近一月个股研报数（抓取时快照，恒为 0 → 不可用于历史）",
        ],
        "note": "part.parquet 为全量合并；chunk=*.parquet 保留以便断点续跑。",
    }
    (OUTDIR / "_manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[all] rows={meta['rows']} symbols={meta['symbols']} nodata={meta['no_data_symbols']} "
          f"date={meta['date_min']}..{meta['date_max']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
