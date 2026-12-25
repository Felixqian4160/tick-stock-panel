#!/usr/bin/env python
"""B9：逐字段实测空值率，产出 out/field_null_rate.json。

为什么必须实测而不是写死：quote_ts 在 4 张表 2023 全年 100% 为 null，
若靠人工标注就会随数据变化静默失真；而「全空列」既不能删（用户禁止删字段），
又必须显式告知使用者，只能靠实测空值率标记。

口径
----
- 日频表：取最新一个 date 分区（一天，跨标的全集）
- 年频表：取最新一年
- 财务表：全量（表本身不大）
输出 {table: {"partition": str, "rows": int, "null_rate": {col: 0..1}}}
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"

DAILY = ["kline_daily", "kline_daily_raw", "kline_daily_enriched",
         "kline_etf_daily", "kline_index_daily"]
YEARLY = ["yearly", "factor_values", "factor_values_mid"]
PLAIN = {
    "adj_factor": "adj_factor/all.parquet",
    "instruments": "instruments/instruments.parquet",
    "financials_metrics": "financials/metrics/part.parquet",
    "financials_income": "financials/income/part.parquet",
    "financials_balance_sheet": "financials/balance_sheet/part.parquet",
    "financials_cash_flow": "financials/cash_flow/part.parquet",
    "financials_shares": "financials/shares/part.parquet",
}


def measure(fp: Path, label: str) -> dict | None:
    if not fp.is_file():
        return None
    lf = pl.scan_parquet(fp)
    cols = lf.collect_schema().names()
    aggs = [pl.col(c).null_count().alias(c) for c in cols]
    cnt = lf.select(aggs).collect()
    rows = lf.select(pl.len()).collect().item()
    if rows == 0:
        return None
    rates = {c: float(cnt[c][0]) / rows for c in cols}
    return {"partition": label, "rows": int(rows), "null_rate": rates}


def main() -> int:
    out: dict[str, dict] = {}
    for name in DAILY:
        d = DATA / name
        if not d.is_dir():
            continue
        parts = sorted(p for p in d.glob("date=*") if p.is_dir())
        if not parts:
            continue
        r = measure(parts[-1] / "part.parquet", parts[-1].name)
        if r:
            out[name] = r
    for name in YEARLY:
        files = sorted((DATA / name).glob("*.parquet"))
        if not files:
            continue
        r = measure(files[-1], files[-1].name)
        if r:
            out[name] = r
    for name, rel in PLAIN.items():
        r = measure(DATA / rel, rel)
        if r:
            out[name] = r

    ext = DATA / "ext_data"
    if ext.is_dir():
        for t in sorted(ext.iterdir()):
            if not t.is_dir():
                continue
            parts = sorted((t / "timeseries").glob("date=*"))
            if not parts:
                continue
            r = measure(parts[-1] / "part.parquet", parts[-1].name)
            if r:
                out[f"ext_data/{t.name}"] = r

    OUT.mkdir(exist_ok=True)
    (OUT / "field_null_rate.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    all_null = []
    for t, v in out.items():
        for c, rate in v["null_rate"].items():
            if rate >= 1.0:
                all_null.append(f"{t}.{c}")
    print(f"WROTE out/field_null_rate.json ({len(out)} 张表)")
    print(f"全空字段 {len(all_null)} 个: {all_null[:10]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
