"""重建扩展表 ext_regime_score —— 市场环境评分（market_level 时序表）。

来源: data/regime_history/part.parquet 的 score 列（0-100）。
产物: data/ext_data/ext_regime_score/timeseries/date=YYYY-MM-DD/part.parquet
      每个分区一行 (market_level: 无 symbol 列, 消费端按日期对齐)。

背景: 该表在 2026-12-12 的「0 消费者」清理中被删除, 但 3 个自定义信号
      (signal_regime_exit_weak / _leanweak / _range) 仍在引用
      ext_ext_regime_score_regime_score, 删除判断是错的, 此处重建。

用法: backend/.venv/bin/python scripts/rebuild_ext_regime_score.py [--start 2010-01-01]
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "regime_history" / "part.parquet"
OUT = ROOT / "data" / "ext_data" / "ext_regime_score" / "timeseries"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2010-01-01")
    args = ap.parse_args()

    if not SRC.exists():
        print(f"缺源文件: {SRC}")
        return 1

    df = pl.read_parquet(SRC, columns=["date", "state", "score"])
    df = df.filter(pl.col("date") >= pl.lit(args.start).str.to_date())
    df = df.filter(pl.col("score").is_not_null()).sort("date")
    print(f"源: {SRC.name} | 待写 {df.height} 个交易日 ({df['date'].min()} ~ {df['date'].max()})")

    # 旧分区清空重写 —— 同一目录下残留旧日期会让抽样帧出现重复行
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    rows = df.to_dicts()
    for i, r in enumerate(rows, 1):
        day = r["date"]
        part = pl.DataFrame({
            "regime_score": [float(r["score"])],
            "regime_state": [r["state"]],
        })
        d = OUT / f"date={day.isoformat()}"
        d.mkdir(parents=True, exist_ok=True)
        part.write_parquet(d / "part.parquet")
        if i % 1000 == 0:
            print(f"  {i}/{len(rows)} ...", flush=True)

    print(f"完成: {len(rows)} 个分区, 耗时 {time.time() - t0:.1f}s")
    print(f"产物: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
