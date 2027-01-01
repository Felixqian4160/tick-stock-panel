#!/usr/bin/env python3
"""R21 / 补数：按「某日缺失标的」精准回补 kline_daily（不动其他日期、不重拉盘中）。

⚠️ 已降级为「诊断用」，日常请用 scripts/r21_daily_refresh.py 或 POST /api/kline/repair_daily。
   原因（R21 实测）：本脚本绕过了 repair_daily 的单位校验链，直接用
   sync_and_persist_daily_batch 落盘。当 daily_data_provider 是 fuyao/tickflow 时
   （这两个 provider 不做 手→股 ×100），会写入手单位污染数据（12-18 曾因此 3263 行被污染）。
   TSP 官方 repair_daily 走 tushare 时单位正确，优先用它。

背景（R20 实测）：2026-12-18 15:35 盘后管道 sync_adj 失败 → kline_daily/date=2026-12-18
只有 2314 行（应 5577），3263 只标的缺这一天。sync_batch 的 days 参数按「最近 N 天」拉，
会连带重拉盘中数据；这里直接调 sync_and_persist_daily_batch(start_date=end_date=当日)。

用法:
  cd hermes_bridge
  ../backend/.venv/bin/python scripts/r21_backfill_day.py --date 2026-12-18
  ../backend/.venv/bin/python scripts/r21_backfill_day.py --date 2026-12-18 --dry-run
  ../backend/.venv/bin/python scripts/r21_backfill_day.py --date 2026-12-18 --limit 50

**必须先确认 tsp.service 处于可写状态**（写 parquet 非原子）；脚本会检查同进程写冲突。
**必须先确认 daily_data_provider == tushare**，否则写入的是手单位。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "backend"))
sys.path.insert(0, str(HERE / "scripts"))

OUT = HERE / "out"


def _kline_symbols(data_dir: Path, day: str) -> set[str]:
    import polars as pl

    p = data_dir / "kline_daily" / f"date={day}" / "part.parquet"
    if not p.is_file():
        return set()
    return set(pl.read_parquet(p, columns=["symbol"])["symbol"].to_list())


def _reference_symbols(data_dir: Path, day: str) -> set[str]:
    """用相邻交易日（后一日优先）的标的集合作为「应该有什么」的参照。"""
    import polars as pl

    # 取 kline_daily 下最接近 day 的其它分区
    base = data_dir / "kline_daily"
    days = sorted(d.name[5:] for d in base.glob("date=*") if d.is_dir())
    if day in days:
        i = days.index(day)
        for j in (i + 1, i - 1, i + 2, i - 2):
            if 0 <= j < len(days):
                p = base / f"date={days[j]}" / "part.parquet"
                if p.is_file():
                    s = set(pl.read_parquet(p, columns=["symbol"])["symbol"].to_list())
                    if len(s) > 1000:
                        return s, days[j]
    return set(), ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="要补的交易日 YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true", help="只报告缺口，不拉数据")
    ap.add_argument("--limit", type=int, default=0, help="只补前 N 只（调试用）")
    ap.add_argument("--report", default=None, help="输出 JSON 路径")
    a = ap.parse_args()

    data_dir = PROJECT / "data"
    have = _kline_symbols(data_dir, a.date)
    ref, ref_day = _reference_symbols(data_dir, a.date)
    if not ref:
        print(f"[abort] 找不到 {a.date} 的参照交易日（相邻分区都为空）")
        return 2
    missing = sorted(ref - have)
    print(f"[gap] {a.date}: 已有 {len(have)} / 参照 {ref_day} 有 {len(ref)} / 缺失 {len(missing)}")
    if a.limit:
        missing = missing[: a.limit]
        print(f"[limit] 只补前 {len(missing)} 只")

    rep = {"round": "R21", "item": f"补 kline_daily {a.date} 缺口",
           "date": a.date, "ref_day": ref_day,
           "have": len(have), "ref": len(ref), "missing": len(missing),
           "dry_run": a.dry_run}

    if a.dry_run or not missing:
        rep["ok"] = True
        rep["written_rows"] = 0
        (OUT / f"r21_backfill_{a.date.replace('-', '')}.json").write_text(
            json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[dry-run] 未写入")
        return 0

    # 真拉数据：需要 backend app 的 repo/capset
    from app.repository import KlineRepository  # noqa: F401
    from app.services import kline_sync
    from app.tickflow.policy import detect_capabilities

    capset = detect_capabilities()
    repo = _open_repo(data_dir)

    zero: list[str] = []
    failed: list[str] = []
    day = datetime.fromisoformat(a.date)
    written = kline_sync.sync_and_persist_daily_batch(
        missing, repo, capset,
        start_date=day, end_date=day,
        zero_row_out=zero, failed_out=failed,
    )
    rep.update({"ok": True, "written_rows": written,
                "zero_row": len(zero), "failed": len(failed),
                "zero_row_sample": zero[:10], "failed_sample": failed[:10]})
    after = _kline_symbols(data_dir, a.date)
    rep["after_have"] = len(after)
    (OUT / f"r21_backfill_{a.date.replace('-', '')}.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[done] 写入 {written} 行；该日现在 {len(after)} 只；zero={len(zero)} failed={len(failed)}")
    return 0


def _open_repo(data_dir: Path):
    """构造 repository（与 backend 启动时同一路径约定）。"""
    from app.repository import KlineRepository
    from app.repository.store import DataStore

    return KlineRepository(DataStore(data_dir))


if __name__ == "__main__":
    raise SystemExit(main())