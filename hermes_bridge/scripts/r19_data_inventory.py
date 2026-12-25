#!/usr/bin/env python3
"""R19 数据层体检 #3：逐数据源体检。

输出 out/r19_data_inventory.json：
每个源报 行数 / 列数 / 日期范围 / 缺失率 / schema 一致性 / 新鲜度(与 kline_daily 对齐与否)。
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"


def _scan_yearly(d: Path) -> dict:
    files = sorted(d.glob("*.parquet"))
    if not files:
        return {"error": "no files"}
    cols_first = list(pl.read_parquet(files[0]).columns)
    dates = []
    rows = 0
    nulls_by_file = {}
    for f in files:
        lf = pl.scan_parquet(f)
        got = lf.select(pl.len().alias("n")).collect()
        rows += int(got["n"][0])
        dcol = lf.select(pl.col("date").min().alias("mn"), pl.col("date").max().alias("mx")).collect()
        dates.append((str(dcol["mn"][0]), str(dcol["mx"][0])))
        if f.stem in ("2025", "2026"):
            full = pl.read_parquet(f)
            nulls_by_file[f.stem] = round(float(sum(full[c].null_count() for c in full.columns)) /
                                           max(1, full.height * len(full.columns)), 4)
    return {
        "files": len(files), "rows": rows, "cols": len(cols_first),
        "date_min": min(x[0] for x in dates), "date_max": max(x[1] for x in dates),
        "null_rate_2025_2026": nulls_by_file,
    }


def _scan_hive(d: Path) -> dict:
    parts = sorted(d.glob("date=*"))
    if not parts:
        return {"error": "no partitions"}
    first_cols = list(pl.read_parquet(parts[0] / "part.parquet").columns) if (parts[0] / "part.parquet").exists() else []
    # 用 scan_parquet 的 hive 支持：只扫 date 列
    lf = pl.scan_parquet(str(d / "date=*" / "part.parquet"), hive_partitioning=True,
                         extra_columns="ignore")
    s = lf.select(pl.len().alias("n"), pl.col("date").min().alias("mn"), pl.col("date").max().alias("mx")).collect()
    return {
        "partitions": len(parts), "rows": int(s["n"][0]), "cols": len(first_cols),
        "date_min": str(s["mn"][0]), "date_max": str(s["mx"][0]),
        "col_names": first_cols,
    }


def main() -> None:
    out = {}

    # --- 参考：kline_daily 最新日期 ---
    kd = _scan_hive(DATA / "kline_daily")
    out["kline_daily"] = kd
    latest = kd.get("date_max")

    out["factor_values"] = _scan_yearly(DATA / "factor_values")
    out["factor_values_mid"] = _scan_yearly(DATA / "factor_values_mid")
    out["yearly"] = _scan_yearly(DATA / "yearly")

    for name in ("kline_daily_enriched", "kline_daily_raw", "kline_index_daily", "kline_etf_daily"):
        p = DATA / name
        if p.exists():
            try:
                r = _scan_hive(p)
            except Exception as e:  # noqa: BLE001
                r = {"error": f"{type(e).__name__}: {e}"}
            r.pop("col_names", None)
            out[name] = r

    # adj_factor
    af = DATA / "adj_factor" / "all.parquet"
    if af.exists():
        f = pl.read_parquet(af, columns=None)
        out["adj_factor"] = {
            "rows": f.height, "cols": len(f.columns), "columns": f.columns,
            "date_min": str(f["date"].min()) if "date" in f.columns else None,
            "date_max": str(f["date"].max()) if "date" in f.columns else None,
        }

    # instruments
    ins = DATA / "instruments" / "instruments.parquet"
    if ins.exists():
        f = pl.read_parquet(ins)
        out["instruments"] = {"rows": f.height, "cols": len(f.columns), "columns": f.columns}

    # financials 5 tables
    fin = {}
    for t in ("metrics", "income", "balance_sheet", "cash_flow", "shares"):
        p = DATA / "financials" / t / "part.parquet"
        if p.exists():
            f = pl.read_parquet(p)
            dd = "report_date" if "report_date" in f.columns else ("announce_date" if "announce_date" in f.columns else None)
            fin[t] = {"rows": f.height, "cols": len(f.columns),
                      "date_range": [str(f[dd].min()), str(f[dd].max())] if dd else None}
    out["financials"] = fin

    # ext_data
    ext = {}
    for d in sorted((DATA / "ext_data").iterdir()):
        if not d.is_dir():
            continue
        ts = d / "timeseries"
        parts = sorted(ts.glob("date=*")) if ts.exists() else []
        n_part = len(parts)
        last = parts[-1].name.replace("date=", "") if parts else None
        has_cfg = (d / "config.json").exists()
        ext[d.name] = {"partitions": n_part, "last": last, "has_config": has_cfg,
                       "flat": (d / "timeseries").exists() and n_part == 0}
    out["ext_data"] = {"n_tables": len(ext), "tables": ext}

    out["freshness"] = {"kline_daily_max": latest}
    (HERE / "out" / "r19_data_inventory.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written")
    for k in ("kline_daily", "factor_values", "factor_values_mid", "yearly"):
        print(k, out[k].get("rows"), out[k].get("cols"), out[k].get("date_max"))


if __name__ == "__main__":
    main()
