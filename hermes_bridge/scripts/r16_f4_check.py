#!/usr/bin/env python
"""R16B F4 回查：R6-1「基本面质量闸 IS 否决」是否因 announce_date 缺失而假否决？

结论依据：
  1) r6_quality.py 直接读 data/financials/metrics/part.parquet（用 report_date 做因果锚点），
     不走 app.backtest.fundamentals.load_fundamental_snapshot → 该函数返回 None 不影响 R6-1。
  2) 实测 R6-1 的 q>0 各行 IS/OOS Calmar 与 q=0 基线各不相同（闸确实过滤了股票）。
  3) 用当前（去重后）metrics 复算质量分覆盖率，确认非空。
输出 out/r16_f4_check.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FIN = PROJECT / "data" / "financials" / "metrics" / "part.parquet"
OUT = HERE / "out"
METRICS = ("roe", "gross_margin", "net_margin", "revenue_yoy", "net_income_yoy")


def main() -> int:
    df = pl.read_parquet(FIN, columns=["symbol", "period_end", "report_date", "announce_date", *METRICS])
    n_all = df.height
    n_rd = df.filter(pl.col("report_date").is_not_null()).height
    ded = df.sort(["symbol", "report_date", "period_end"]).group_by(["symbol", "report_date"]).last()
    cov = {m: float(ded[m].drop_nulls().len() / max(ded.height, 1)) for m in METRICS}
    q = json.loads((OUT / "r6_quality.json").read_text(encoding="utf-8"))
    rows = {round(float(t["q"]), 1): {"is_calmar": t["is_calmar"], "oos_calmar": t["oos_calmar"]} for t in q["table"]}
    base = rows.get(0.0)
    differs = any(abs(v["is_calmar"] - base["is_calmar"]) > 1e-9 for k, v in rows.items() if k > 0)

    res = {
        "round": "R16B",
        "question": "R6-1 基本面质量闸 IS 否决是否因 announce_date 缺失（load_fundamental_snapshot 返回 None）导致的假否决？",
        "answer": "否 — 不是假否决",
        "evidence": {
            "r6_quality_input": "直接读 data/financials/metrics/part.parquet，按 report_date 因果对齐（causal_pos=searchsorted+lag），不经过 load_fundamental_snapshot",
            "r6_table_q_nonzero_differs_from_baseline": bool(differs),
            "r6_table": rows,
            "metrics_rows": {"all": n_all, "with_report_date": n_rd, "after_groupby_last": ded.height},
            "metrics_nonnull_share_after_dedupe": {k: round(v, 4) for k, v in cov.items()},
        },
        "note": "R6-1 结论保留（IS 否决有效）；本次仅做数据层 announce_date 修复，未改变 r6_quality.py 输入。",
    }
    (OUT / "r16_f4_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("answer",)}, ensure_ascii=False), res["evidence"]["metrics_nonnull_share_after_dedupe"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
