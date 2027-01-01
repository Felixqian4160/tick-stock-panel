#!/usr/bin/env python3
"""R104 —— PEAD（业绩公告后漂移）三窗口 IC 评估（预注册 PREREG_R104_PEAD.md）。

3 条假设（单变量）：
  H1 uf_pead_yoy  = 公告后 1..20 交易日内，net_income_yoy 的横截面 rank
  H2 uf_pead_dyoy = 同上，net_income_yoy − 上一期 net_income_yoy（加速）
  H3 uf_pead_rev  = 同上，revenue_yoy
窗口外为 null（只对窗口内股票打分）；PIT：announce_date 后 T+1 生效。
口径同 tsp.factor_eval.v1：fwd20、逐日横截面 Spearman IC（>=30 只）、三窗口。
用法：../backend/.venv/bin/python scripts/r104_pead.py
产物：out/r104_pead.json
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FIN = PROJECT / "data" / "financials" / "metrics" / "part.parquet"
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

FWD = 20
MIN_STOCKS = 30
WIN = 20  # 公告后 1..20 交易日
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}
SIGNALS = ["uf_pead_yoy", "uf_pead_dyoy", "uf_pead_rev"]


def main() -> int:
    # 1) 面板日期轴 + fwd20（2019 起，含 2020 前暖机）
    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", "close"])
                          .with_columns(pl.col("date").cast(pl.Date)))
    panel = pl.concat(frames).sort(["symbol", "date"])
    dates = sorted(panel["date"].unique().to_list())
    d2i = {d: i for i, d in enumerate(dates)}

    # 2) 财务（按 period_end 去重取最新公告；再按 period_end 排序算 Δyoy）
    m = (pl.read_parquet(FIN, columns=["symbol", "period_end", "announce_date",
                                       "net_income_yoy", "revenue_yoy"])
         .with_columns(pl.col("announce_date").cast(pl.Utf8).str.strptime(pl.Date, "%Y-%m-%d", strict=False),
                       pl.col("period_end").cast(pl.Utf8).str.strptime(pl.Date, "%Y-%m-%d", strict=False))
         .drop_nulls(["symbol", "announce_date", "period_end"])
         .sort(["symbol", "period_end", "announce_date"])
         .unique(subset=["symbol", "period_end"], keep="last")
         .sort(["symbol", "period_end"]))
    m = m.with_columns(
        pl.col("net_income_yoy").diff().over("symbol").alias("dyoy"),
    )

    # 3) 公告 → 窗口（T+1 起 20 个交易日）
    events = m.select(["symbol", "announce_date", "net_income_yoy", "dyoy", "revenue_yoy"]).drop_nulls(["symbol", "announce_date"])
    rows = []
    for sym, ann, yoy, dy, rev in events.iter_rows():
        # 第一个严格晚于公告日的交易日
        idx = d2i.get(ann)
        if idx is None:
            # 找 >= ann 的第一个日期
            lo, hi = 0, len(dates) - 1
            idx = len(dates)
            while lo <= hi:
                mid = (lo + hi) // 2
                if dates[mid] > ann:
                    idx = mid
                    hi = mid - 1
                else:
                    lo = mid + 1
        for k in range(idx, min(idx + WIN, len(dates))):
            rows.append((sym, dates[k], yoy, dy, rev))
    if not rows:
        print("无事件窗口行")
        return 1
    sig = pl.DataFrame(rows, schema=["symbol", "date", "yoy", "dyoy", "rev"], orient="row")

    # 4) 并到面板（取 fwd20 与因子值）
    j = (panel.with_columns((pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1.0).alias("fwd"))
            .join(sig, on=["symbol", "date"], how="inner"))
    j = j.with_columns(
        pl.col("yoy").alias("uf_pead_yoy"),
        pl.col("dyoy").alias("uf_pead_dyoy"),
        pl.col("rev").alias("uf_pead_rev"),
    )

    res = {"round": "R104", "prereg": "PREREG_R104_PEAD.md", "fwd": FWD, "win": WIN,
           "n_event_rows": j.height, "factors": {}}
    for f in SIGNALS:
        per = {}
        for wname, (a, b) in WINDOWS.items():
            sub = j.filter((pl.col("date") >= pl.lit(a).str.to_date())
                           & (pl.col("date") <= pl.lit(b).str.to_date()))
            sub = sub.filter(pl.col(f).is_not_null() & pl.col("fwd").is_not_null())
            if sub.height == 0:
                per[wname] = {"n_dates": 0}
                continue
            g = sub.group_by("date").agg([pl.len().alias("n"),
                                          pl.corr("fwd", f, method="spearman").alias("ic")]).filter(
                pl.col("n") >= MIN_STOCKS)
            ic = g["ic"].drop_nulls().to_numpy()
            per[wname] = {
                "n_dates": int(ic.size),
                "ic_mean": float(ic.mean()) if ic.size else None,
                "ic_ir": float(ic.mean() / ic.std(ddof=1)) if ic.size > 1 and ic.std(ddof=1) > 0 else None,
                "ic_pos": float((ic > 0).mean()) if ic.size else None,
            }
        res["factors"][f] = per

    (OUT / "r104_pead.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for f, w in res["factors"].items():
        print(f"{f:16s} " + " | ".join(
            f"{k}: IC {None if v.get('ic_mean') is None else round(v['ic_mean'], 4)} "
            f"IR {None if v.get('ic_ir') is None else round(v['ic_ir'], 3)} (n={v.get('n_dates')})"
            for k, v in w.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())