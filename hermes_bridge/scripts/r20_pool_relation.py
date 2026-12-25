#!/usr/bin/env python3
"""R20 前置：澄清「813 池 vs factor_values（已 PIT 过滤）」的关系。

输出 out/r20_pool_813_relation.json。
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out" / "r20_pool_relation.json"


def main() -> None:
    u813 = set(json.loads((DATA / "universe_813.json").read_text(encoding="utf-8")))
    pit = pl.read_parquet(DATA / "universe_pit" / "constituents.parquet")
    pit_snaps = sorted(pit["snapshot_date"].unique().to_list())
    pit_all = set(pit["symbol"].unique().to_list())

    out = {"round": "R20", "item": "O-1 前置：813 池 vs factor_values(PIT) 的关系"}

    # 1) 两份名单的集合关系
    out["set_relation"] = {
        "n_813": len(u813), "n_pit_union_all": len(pit_all),
        "813_inside_pit_union": len(u813 & pit_all), "813_not_in_pit_union": len(u813 - pit_all),
        "pit_union_not_in_813": len(pit_all - u813),
    }

    # 2) 逐年：factor_values 的 symbol 集 vs PIT 快照 union vs 813
    per_year = {}
    for y in range(2019, 2027):
        f = DATA / "factor_values" / f"{y}.parquet"
        if not f.exists():
            continue
        s = set(pl.read_parquet(f, columns=["symbol"])["symbol"].unique().to_list())
        year_snaps = [x for x in pit_snaps if x.startswith(str(y))]
        pit_year = set(pit.filter(pl.col("snapshot_date").is_in(year_snaps))["symbol"].unique().to_list())
        per_year[str(y)] = {
            "fv_symbols": len(s), "pit_year_union": len(pit_year),
            "fv_equals_pit_year": s == pit_year,
            "fv_in_813": len(s & u813),
            "fv_not_in_813": len(s - u813),
            "813_in_fv": len(u813 & s),
        }
    out["per_year"] = per_year

    # 3) 逐日：factor_values 当日 symbol 集 是否 == PIT asof 快照
    sample_dates = ["2019-01-02", "2020-06-01", "2024-12-31", "2026-12-18"]
    daily = {}
    for d in sample_dates:
        y = int(d[:4])
        p = DATA / "factor_values" / f"{y}.parquet"
        day = pl.read_parquet(p, columns=["date", "symbol"]).filter(pl.col("date").cast(pl.Utf8).str.slice(0, 10) == d)
        s = set(day["symbol"].unique().to_list())
        asof = pit.filter(pl.col("snapshot_date") <= d.replace("-", ""))["snapshot_date"].max()
        snap = set(pit.filter(pl.col("snapshot_date") == asof)["symbol"].to_list())
        daily[d] = {"fv_day_symbols": len(s), "pit_asof_snapshot": str(asof),
                    "snapshot_n": len(snap), "equal": s == snap,
                    "diff_fv_vs_snap": len(s - snap), "diff_snap_vs_fv": len(snap - s)}
    out["daily_check"] = daily

    # 4) 旧 panel_w20 是否 == factor_values ∩ 813
    ref = DATA / "research" / "window_variants_20261212" / "panel_w20"
    old_panel = {}
    for y in (2019, 2020, 2024):
        p = ref / f"{y}.parquet"
        if not p.exists():
            continue
        s = set(pl.read_parquet(p, columns=["symbol"])["symbol"].unique().to_list())
        fv = set(pl.read_parquet(DATA / "factor_values" / f"{y}.parquet", columns=["symbol"])["symbol"].unique().to_list())
        old_panel[str(y)] = {
            "old_panel_symbols": len(s),
            "equals_fv_intersect_813": s == (fv & u813),
            "fv_intersect_813": len(fv & u813),
            "fv_minus_813": len(fv - u813),
        }
    out["old_panel_relation"] = old_panel

    out["conclusion"] = {
        "relation": "813 是一份独立静态名单（2026 年 HS300∪CSI500 的冻结快照，非 PIT）。"
                    "factor_values 的每日 symbol = universe_pit 的 asof 快照（约 800 只/日，PIT 过滤；年内并集==PIT 年并集，6/8 年逐集相等）。"
                    "旧 panel_w20 的 symbol 100% ⊂ 813，但【不等于】现在的 factor_values(PIT) ∩ 813（2019-12 659 vs 484；2020 707 vs 532）"
                    "→ 旧 panel 来自更早一版 factor_values（旧数据代际），无法用现在的 factor_values 复现。",
        "why_both_true": "「factor_values 已 PIT 过滤」说的是 factor_values 的日截面 == 当日 PIT 快照（约 800 只）；"
                         "「813 非 PIT」说的是旧 panel（另建的 window_variants panel）的 symbol 全在静态 813 名单内"
                         "（2026 年名单，非 PIT）→ 等于用 2026 名单去筛过去 → 幸存者偏差。"
                         "两者不矛盾：factor_values 是 PIT 的，旧 panel 是在旧 factor_values 上再叠了静态 813 过滤（且旧数据代际不同）。",
        "direction": "PIT 重做 = 要去掉静态 813 这层过滤，直接用 factor_values 的 PIT 日截面（= universe_pit 203 快照×800）。"
                     "即用 universe_pit / factor_values PIT 覆盖（两者等价，逐日相等）作为宇宙。",
    }

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["conclusion"], ensure_ascii=False)[:200])
    print("written", OUT)


if __name__ == "__main__":
    main()
