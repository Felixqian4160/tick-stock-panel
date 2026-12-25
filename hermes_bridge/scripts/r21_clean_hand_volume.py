#!/usr/bin/env python3
"""R21 / 污染清理：删除 fuyao 写入的「手」单位行，保留「股」单位行。

背景（R21 实测）：
  fuyao provider 的 _kline_rows 把源站 volume(手) 再 floor(/100) → 量级小约 100 倍，
  违反 field_contract（volume=股）。切换 provider 到 fuyao 后：
    - data/kline_daily/date=2026-12-18/part.parquet：2314 行(股) + 3263 行(手) 混合
    - data/kline_daily/date=2026-12-22/part.parquet：5575 行全部(手)
  判别式：ratio = amount / (volume * close)
    ratio ≈ 1   → volume 是「股」（正确）
    ratio ≈ 100 → volume 是「手」（污染，需删）

用法:
  ../backend/.venv/bin/python scripts/r21_clean_hand_volume.py --date 2026-12-18
  ../backend/.venv/bin/python scripts/r21_clean_hand_volume.py --date 2026-12-22
  ../backend/.venv/bin/python scripts/r21_clean_hand_volume.py --scan 2026-12-01 2026-12-22

**必须停 tsp.service**（write_parquet 非原子，避免后端读到半截文件）。
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import date as _date
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"
BACKUP = DATA / "_archive" / "r21_hand_volume_cleanup"

RATIO_THRESHOLD = 5.0  # ratio>5 判为「手」；干净边界在 1 vs 100，取 5 留足余量


def _audit_day(day: str, verbose: bool = True) -> dict:
    import polars as pl

    p = DATA / "kline_daily" / f"date={day}" / "part.parquet"
    if not p.is_file():
        return {"date": day, "exists": False}
    df = pl.read_parquet(p, columns=["symbol", "close", "volume", "amount"])
    r = df["amount"] / (df["volume"] * df["close"])
    r = r.fill_nan(None)
    n_hand = int((r > RATIO_THRESHOLD).sum())
    n_share = int((r <= RATIO_THRESHOLD).sum()) - int(r.null_count())
    res = {
        "date": day, "exists": True, "rows": df.height,
        "ratio_median": float(r.median()) if r.len() else None,
        "n_share": n_share, "n_hand": n_hand,
        "contaminated": n_hand > 0,
    }
    if verbose:
        tag = "污染" if n_hand else "干净"
        print(f"[audit] {day}: {df.height} 行 | ratio中位 {res['ratio_median']:.2f} "
              f"| 股={n_share} 手={n_hand} → {tag}")
    return res


def _clean_day(day: str, apply: bool) -> dict:
    import polars as pl

    p = DATA / "kline_daily" / f"date={day}" / "part.parquet"
    if not p.is_file():
        return {"date": day, "ok": False, "reason": "分区不存在"}
    df = pl.read_parquet(p)
    r = df["amount"] / (df["volume"] * df["close"])
    keep = df.filter(~(r > RATIO_THRESHOLD))
    dropped = df.height - keep.height
    info = {"date": day, "rows_before": df.height, "rows_after": keep.height, "dropped": dropped}
    if not apply:
        print(f"[dry-run] {day}: 将删除 {dropped} 行（保留 {keep.height}）")
        return info
    # 备份原文件
    BACKUP.mkdir(parents=True, exist_ok=True)
    bak = BACKUP / f"{day}.parquet"
    if not bak.is_file():
        shutil.copy2(p, bak)
        print(f"[backup] {bak}")
    if keep.height == 0:
        print(f"[clean] {day}: 全部是手单位，删除整个分区")
        shutil.rmtree(p.parent)
        info["partition_removed"] = True
    else:
        keep.write_parquet(p)
        print(f"[clean] {day}: 删除 {dropped} 行，保留 {keep.height} 行")
        info["partition_removed"] = False
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="处理单日 YYYY-MM-DD")
    ap.add_argument("--scan", nargs=2, metavar=("START", "END"), help="扫描区间（只审计）")
    ap.add_argument("--apply", action="store_true", help="真正写入（默认 dry-run）")
    a = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    rep = {"round": "R21", "item": "清理 fuyao「手」单位污染", "apply": a.apply}

    if a.scan:
        s, e = (_date.fromisoformat(x) for x in a.scan)
        days, d = [], s
        while d <= e:
            days.append(_audit_day(d.isoformat()))
            d += timedelta(days=1)
        rep["scan"] = days
        bad = [x["date"] for x in days if x.get("contaminated")]
        rep["contaminated_dates"] = bad
        print(f"\n[summary] 污染日期 {len(bad)} 个: {bad}")
        (OUT / "r21_hand_volume_scan.json").write_text(
            json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    if a.date:
        _audit_day(a.date)
        rep["clean"] = _clean_day(a.date, a.apply)
        _audit_day(a.date)
        (OUT / f"r21_clean_{a.date.replace('-', '')}.json").write_text(
            json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    ap.error("需要 --date 或 --scan")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
