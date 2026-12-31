#!/usr/bin/env python3
"""R91 —— D1 选项 A（GAP-T2 财务 3 因子）三窗口 eval（**不写面板**）。

口径与 `r31_eval_dataset.py`（tsp.factor_eval.v1）一致：
  fwd = close[t+20]/close[t]-1；逐日横截面 Spearman IC（>=30 只）；
  三窗口 train_2020_2024 / oos_2025_2026 / holdout_2026；ICIR = mean(IC)/std(IC)
PIT：`announce_date` 之后 T+1 生效；每交易日取已生效的最新报告期（period_end 最大）。
因子（3 条单变量）：
  uf_fin_roa         = metrics.roa
  uf_fin_ocf_ratio   = metrics.operating_cash_to_revenue
  uf_fin_accrual     = (income.net_income - cash_flow.net_operating_cash_flow) / balance_sheet.total_assets

用法：../backend/.venv/bin/python scripts/r91_d1_fin_factors_eval.py
产物：out/r91_d1_fin_factors_eval.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FIN = PROJECT / "data" / "financials"
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

FWD = 20
MIN_STOCKS = 30
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}


def _dedup(df: pl.DataFrame) -> pl.DataFrame:
    """同一 (symbol, period_end) 多次公告 → 取最新 announce_date 的一行。"""
    return (df.sort(["symbol", "period_end", "announce_date"])
              .unique(subset=["symbol", "period_end"], keep="last"))


def build_snapshot() -> pl.DataFrame:
    m = _dedup(pl.read_parquet(FIN / "metrics" / "part.parquet",
                               columns=["symbol", "period_end", "announce_date",
                                        "roa", "operating_cash_to_revenue"]))
    inc = _dedup(pl.read_parquet(FIN / "income" / "part.parquet",
                                 columns=["symbol", "period_end", "announce_date",
                                          "net_income", "revenue"])
                 ).rename({"announce_date": "ann_inc"})
    cf = _dedup(pl.read_parquet(FIN / "cash_flow" / "part.parquet",
                                columns=["symbol", "period_end", "announce_date",
                                         "net_operating_cash_flow"])
                ).rename({"announce_date": "ann_cf"})
    bs = _dedup(pl.read_parquet(FIN / "balance_sheet" / "part.parquet",
                                columns=["symbol", "period_end", "announce_date", "total_assets"])
                ).rename({"announce_date": "ann_bs"})

    snap = (m.join(inc, on=["symbol", "period_end"], how="left")
             .join(cf, on=["symbol", "period_end"], how="left")
             .join(bs, on=["symbol", "period_end"], how="left"))
    # 生效日 = 4 张表里最晚的公告日（保守）
    snap = snap.with_columns(
        pl.max_horizontal("announce_date", "ann_inc", "ann_cf", "ann_bs").alias("ann"),
        pl.col("roa").alias("uf_fin_roa"),
        # metrics.operating_cash_to_revenue 全空(267679/267679 null) → 用 cash_flow/income 现算
        pl.when(pl.col("revenue") > 0)
          .then(pl.col("net_operating_cash_flow") / pl.col("revenue"))
          .otherwise(None).alias("uf_fin_ocf_ratio"),
        pl.when(pl.col("total_assets") > 0)
          .then((pl.col("net_income") - pl.col("net_operating_cash_flow")) / pl.col("total_assets"))
          .otherwise(None).alias("uf_fin_accrual"),
    ).select(["symbol", "period_end", "ann", "uf_fin_roa", "uf_fin_ocf_ratio", "uf_fin_accrual"])
    return snap.drop_nulls(["symbol", "ann"])


def main() -> int:
    snap = build_snapshot()
    snap = snap.with_columns(
        pl.col("ann").str.strptime(pl.Date, "%Y-%m-%d", strict=False),
        pl.col("period_end").str.strptime(pl.Date, "%Y-%m-%d", strict=False),
    ).drop_nulls(["ann", "period_end"]).sort(["symbol", "ann", "period_end"])

    frames = []
    for y in range(2019, 2027):
        frames.append(pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date", "close"])
                      .with_columns(pl.col("date").cast(pl.Date)))
    panel = pl.concat(frames).sort(["symbol", "date"])
    panel = panel.with_columns(
        (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))

    # PIT：announce_date 之后 T+1 生效（严格晚于公告日）
    snap2 = snap.with_columns((pl.col("ann") + pl.duration(days=1)).alias("eff"))
    j = panel.join_asof(snap2, left_on="date", right_on="eff", by="symbol", strategy="backward")
    # 同一生效日可能有多期 → join_asof 取最后一个；按 period_end 保证最新期优先
    j = j.sort(["symbol", "date", "period_end"]).unique(subset=["symbol", "date"], keep="last")

    res = {"round": "R91", "prereg": "PREREG_D1_TRANSLATION_DRAFT.md 选项 A",
           "schema": "tsp.factor_eval.v1 (subset)", "fwd": FWD, "min_stocks": MIN_STOCKS,
           "n_panel_rows": j.height, "factors": {}}
    for f in ["uf_fin_roa", "uf_fin_ocf_ratio", "uf_fin_accrual"]:
        per_win = {}
        for wname, (a, b) in WINDOWS.items():
            sub = j.filter((pl.col("date") >= pl.lit(a).str.to_date())
                           & (pl.col("date") <= pl.lit(b).str.to_date()))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per_win[wname] = {"n_dates": 0}
                continue
            g = sub.group_by("date").agg([
                pl.len().alias("n"),
                pl.corr("fwd", f, method="spearman").alias("ic"),
            ]).filter(pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per_win[wname] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
                "cover": float(sub.height / max(1, j.height)) if j.height else None,
            }
        res["factors"][f] = per_win

    (OUT / "r91_d1_fin_factors_eval.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for f, w in res["factors"].items():
        print(f"{f:18s} " + " | ".join(
            f"{k}: IC {None if v.get('ic_mean') is None else round(v['ic_mean'], 4)} "
            f"IR {None if v.get('ic_ir') is None else round(v['ic_ir'], 3)} (n={v.get('n_dates')})"
            for k, v in w.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())