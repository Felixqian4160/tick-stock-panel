#!/usr/bin/env python
"""R34：外部数据路线 — 数据盘点（只读，可复现）。

用途：为 PREREG_EXTERNAL_DATA_R34.md 的 §1 盘点表提供可重跑的实证。
输出不含时钟字段（审计产物不得带时钟，否则 manifest 无法核对）。

用法：
  backend/.venv/bin/python hermes_bridge/scripts/r34_data_inventory.py
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out" / "r34_data_inventory.json"

FIN_TABLES = ["metrics", "income", "balance_sheet", "cash_flow", "shares"]


def _range(col: pl.Series) -> dict:
    return {"min": str(col.min()), "max": str(col.max()), "n_unique": int(col.n_unique())}


def main() -> int:
    out: dict = {"financials": {}, "universe_pit": {}, "mainline_history": {},
                 "blocked": []}

    for t in FIN_TABLES:
        p = DATA / "financials" / t / "part.parquet"
        if not p.is_file():
            out["financials"][t] = {"status": "missing"}
            continue
        df = pl.read_parquet(p)
        key = "announce_date" if t == "shares" else "report_date"
        out["financials"][t] = {
            "rows": df.height, "cols": len(df.columns),
            "date_col": key, "date_range": _range(df[key]) if key in df.columns else None,
            "columns": list(df.columns),
        }

    up = DATA / "universe_pit" / "constituents.parquet"
    if up.is_file():
        d = pl.read_parquet(up)
        out["universe_pit"] = {"rows": d.height, "cols": list(d.columns),
                               "snapshots": int(d["snapshot_date"].n_unique()),
                               "date_range": _range(d["snapshot_date"])}

    ml = DATA / "mainline_history" / "part.parquet"
    if ml.is_file():
        d = pl.read_parquet(ml)
        out["mainline_history"] = {"rows": d.height, "cols": list(d.columns),
                                   "date_range": _range(d["date"]),
                                   "kinds": sorted(d["kind"].unique().to_list())}

    # 明确「不可用」的路线 —— 写出来，别让人以为已试过
    min_dir = DATA / "kline_minute"
    n_min = len(list(min_dir.glob("date=*"))) if min_dir.is_dir() else 0
    out["blocked"] = [
        {"route": "kline_minute", "partitions": n_min,
         "why": "capabilities.json 探针: ✗ kline.minute.*（需 Pro+ 权限）"},
        {"route": "depth5", "partitions": len(list((DATA / "depth5").glob("*"))) if (DATA / "depth5").is_dir() else 0,
         "why": "探针 ✗ depth5"},
        {"route": "dragon_tiger", "snapshots": len(list((DATA / "dragon_tiger").glob("date=*.json"))) if (DATA / "dragon_tiger").is_dir() else 0,
         "why": "仅 2 个日期快照，样本不足以构成可检验的截面因子"},
        {"route": "ext_auction_scan / ext_gn_ths / ext_hy_ths", "partitions": 0,
         "why": "ext_data 下 timeseries 分区均为 0"},
        {"route": "alt_data", "partitions": 0, "why": "未采购"},
    ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for t, v in out["financials"].items():
        print(f"financials/{t:13s} rows={v.get('rows'):>8} cols={v.get('cols'):>3} "
              f"range={v.get('date_range', {}).get('min')} -> {v.get('date_range', {}).get('max')}")
    print("universe_pit:", out["universe_pit"].get("rows"), "行 /",
          out["universe_pit"].get("snapshots"), "快照")
    print("mainline_history:", out["mainline_history"].get("rows"), "行 /",
          out["mainline_history"].get("date_range", {}).get("min"), "->",
          out["mainline_history"].get("date_range", {}).get("max"))
    for b in out["blocked"]:
        print(f"  BLOCKED {b['route']}: {b['why']}")
    print(f"写入 {OUT.relative_to(PROJECT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
