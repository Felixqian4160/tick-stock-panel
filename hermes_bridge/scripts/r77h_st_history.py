#!/usr/bin/env python3
"""R77h —— ㉕ ②：ST 股 PIT 安全排除（适配层）。

思路：TSP 核心 `paper.limit_pct()` 对所有非 300/688 标的硬编码 10%，ST 股 5% 涨跌停
识别不了（R57 的 E13 已知缺口）。TSP 核心不能改 → 在**适配层**把 ST 股从宇宙里排除，
使该缺口在策略执行路径上不可达。

PIT 安全：不能用「当前名称快照」（`data/instruments` 只有 as_of=2026-12-29 一份）。
改用 Tushare `namechange`（历史改名记录，含 start_date/end_date）重建每个标的的
「某日名称」时间轴 → 某日名称含 "ST" 即为当日 ST。

产物：
  data/research/st_history.parquet  (symbol, start_date, end_date, name, is_st)
  hermes_bridge/out/r77h_st_history.json（统计）
用法（cwd=backend）：../backend/.venv/bin/python ../hermes_bridge/scripts/r77h_st_history.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(BACKEND))

START, END = "20100101", "20261231"


def main() -> int:
    import polars as pl
    import tushare as ts
    from app.plugins.tushare.creds import CRED_ENV, CRED_FIELD
    from app.secrets_store import get_env_backed_secret

    tok = get_env_backed_secret(CRED_FIELD, CRED_ENV)
    if not tok:
        print("no tushare credential", file=sys.stderr)
        return 2
    pro = ts.pro_api(tok)
    df = pro.namechange(start_date=START, end_date=END)
    if df is None or len(df) == 0:
        print("namechange empty", file=sys.stderr)
        return 3

    d = pl.from_pandas(df).with_columns(
        pl.col("ts_code").alias("symbol"),
        pl.col("start_date").cast(pl.Utf8).alias("sd"),
        pl.col("end_date").cast(pl.Utf8).alias("ed"),
    ).with_columns(
        pl.when(pl.col("ed").is_null() | (pl.col("ed") == ""))
        .then(pl.lit("20991231")).otherwise(pl.col("ed")).alias("ed2"),
    )
    # 只保留 A 股（sh/sz/bj），按 symbol + start_date 排序
    d = d.filter(pl.col("symbol").str.contains(r"\.(SH|SZ|BJ)$")).sort(["symbol", "sd"])
    d = d.with_columns(
        pl.when(pl.col("name").str.to_uppercase().str.contains("ST"))
        .then(pl.lit(True)).otherwise(pl.lit(False)).alias("is_st"),
    )
    out = d.select([
        pl.col("symbol"),
        pl.col("sd").str.slice(0, 4).cast(pl.Int32).alias("sy"),
        pl.col("sd").str.slice(4, 2).cast(pl.Int32).alias("sm"),
        pl.col("sd").str.slice(6, 2).cast(pl.Int32).alias("sdd"),
        pl.col("ed2").str.slice(0, 4).cast(pl.Int32).alias("ey"),
        pl.col("ed2").str.slice(4, 2).cast(pl.Int32).alias("em"),
        pl.col("ed2").str.slice(6, 2).cast(pl.Int32).alias("edd"),
        pl.col("name"),
        pl.col("is_st"),
    ]).with_columns(
        pl.date(pl.col("sy"), pl.col("sm"), pl.col("sdd")).alias("start_date"),
        pl.date(pl.col("ey"), pl.col("em"), pl.col("edd")).alias("end_date"),
    ).select(["symbol", "start_date", "end_date", "name", "is_st"])

    p = ROOT / "data" / "research" / "st_history.parquet"
    p.parent.mkdir(parents=True, exist_ok=True)
    out.write_parquet(p)

    st = out.filter(pl.col("is_st"))
    stats = {
        "rows": out.height,
        "symbols": out["symbol"].n_unique(),
        "st_rows": st.height,
        "st_symbols": st["symbol"].n_unique(),
        "range": [str(out["start_date"].min()), str(out["start_date"].max())],
        "source": "Tushare namechange (2010-01-01..2026-12-31)",
        "path": str(p.relative_to(ROOT)),
    }
    (HERE / "out" / "r77h_st_history.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
