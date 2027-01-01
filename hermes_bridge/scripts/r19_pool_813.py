#!/usr/bin/env python3
"""R19 数据层体检 #1：813 池的 PIT 定义 + 「统一口径」方向裁定。

输出 out/r19_pool_813_definition.json。
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
OUT = HERE / "out" / "r19_pool_813_definition.json"


def main() -> None:
    u813 = json.loads((PROJECT / "data" / "universe_813.json").read_text(encoding="utf-8"))
    u = set(u813)
    pit = pl.read_parquet(PROJECT / "data" / "universe_pit" / "constituents.parquet")
    snaps = sorted(pit["snapshot_date"].unique().to_list())
    last_snap = set(pit.filter(pl.col("snapshot_date") == snaps[-1])["symbol"].unique().to_list())
    all_syms = set(pit["symbol"].unique().to_list())

    per_snap = pit.group_by("snapshot_date").agg(pl.len().alias("n")).sort("snapshot_date")
    by_idx = (
        pit.filter(pl.col("snapshot_date") == snaps[-1])
        .group_by("index_code").agg(pl.len().alias("n")).sort("index_code").to_dicts()
    )

    # 813 是否等于任何连续 k 个快照的并集
    match_k = None
    sets = {s: set(pit.filter(pl.col("snapshot_date") == s)["symbol"].unique().to_list()) for s in snaps}
    for k in range(1, 15):
        for i in range(len(snaps) - k + 1):
            if set().union(*[sets[snaps[j]] for j in range(i, i + k)]) == u:
                match_k = {"k": k, "start": snaps[i], "end": snaps[i + k - 1]}
                break
        if match_k:
            break

    # 旧 panel（2019-2026 静态 813 版）symbol 是否 ⊂ 813
    ref_dir = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"
    ref_cover = {}
    for y in (2019, 2020, 2024):
        p = ref_dir / f"{y}.parquet"
        if p.exists():
            s = set(pl.read_parquet(p, columns=["symbol"])["symbol"].unique().to_list())
            ref_cover[str(y)] = {"n": len(s), "subset_of_813": s <= u, "subset_of_pit": s <= all_syms}
    # 重建面板（PIT）symbol 集
    new_dir = HERE / "out" / "ref_panel_rebuilt_w20"
    new_cover = {}
    for y in (2019, 2020, 2024):
        p = new_dir / f"{y}.parquet"
        if p.exists():
            s = set(pl.read_parquet(p, columns=["symbol"])["symbol"].unique().to_list())
            new_cover[str(y)] = {"n": len(s), "subset_of_813": s <= u, "subset_of_pit": s <= all_syms}

    # factor_values 每日 symbol 数（PIT 过后的）
    fv_cover = {}
    for y in (2010, 2019, 2020, 2024):
        p = PROJECT / "data" / "factor_values" / f"{y}.parquet"
        if p.exists():
            d = pl.scan_parquet(p).select(["date", "symbol"]).collect()
            g = d.group_by("date").agg(pl.len().alias("n"))
            fv_cover[str(y)] = {
                "rows": d.height, "symbols": d["symbol"].n_unique(), "dates": d["date"].n_unique(),
                "per_day_mean": round(float(g["n"].mean()), 1),
                "per_day_min": int(g["n"].min()), "per_day_max": int(g["n"].max()),
            }

    out = {
        "round": "R19",
        "item": "一.1 813 池的 PIT 定义",
        "file_universe_813": {
            "path": "data/universe_813.json",
            "n": len(u813),
            "creator_doc": "scripts/build_pit_universe.py 第3行: 'universe_813.json 是 2026 年的 HS300∪CSI500 名单'",
            "overlap_last_pit_snapshot": len(u & last_snap),
            "only_in_813": len(u - last_snap),
            "only_in_last_snapshot": len(last_snap - u),
            "equals_any_snapshot_union_k1_14": match_k,
            "pit_legit": False,
            "why_not_pit": "静态名单（一份 813 只的清单），无日期维度 → 用它过滤 2010-2018 或 2019-2026 的全部交易日 = 用 2026 年的名单选过去的股票 → 幸存者偏差 / 未来信息",
        },
        "file_universe_pit": {
            "path": "data/universe_pit/constituents.parquet",
            "rows": pit.height,
            "columns": list(pit.columns),
            "snapshots": len(snaps),
            "range": [snaps[0], snaps[-1]],
            "per_snapshot_n": {"mean": float(per_snap["n"].mean()), "min": int(per_snap["n"].min()), "max": int(per_snap["n"].max())},
            "latest_by_index": by_idx,
            "n_symbols_union": len(all_syms),
            "builder": "scripts/build_pit_universe.py (Tushare index_weight, 月度, 按年分段避免 7000 行截断)",
            "definition": "每月末 HS300(000300.SH, 300 只)+CSI500(000905.SH, 500 只) 的 index_weight 快照；回测按 交易日 asof 最近快照(backward) 过滤 → 当日精准 800 只（无重复 (snapshot_date, symbol)）",
            "pit_legit": True,
            "pit_time": "月度快照，t 日使用 ≤ t 的最近一次快照（_filter_pit: join_asof strategy=backward）",
            "not_market_cap": "不是市值 top-N 也不是流动性筛选；是指数成分（编制规则：规模+流动性）",
        },
        "factor_values_is_pit": {
            "builder": "backend/app/services/factor_values_build.py: _universe_pit -> _filter_pit",
            "per_year_per_day": fv_cover,
            "verdict": "是：每日 ~798-800 只（PIT HS300∪CSI500），2010 每日 ~778 只（当年 860 只的时点成分）",
        },
        "old_panel_w20_cover": ref_cover,
        "rebuilt_panel_w20_cover": new_cover,
        "old_panel_uses_static_813": True,
        "ruling_unified_caliber": {
            "decision": "正确方向 = 用 PIT 宇宙（universe_pit as-of 快照）重建 2010-2018（已做：D 段）并用 PIT 重建 2019-2026 旧 panel（R18 已重建），而不是「统一到全池」也不是「沿用静态 813」",
            "basis": [
                "静态 universe_813.json 非 PIT（无日期、与最新快照仅重 797/813、不等于任何连续快照并集）→ 不能用它当 2019-2026 的研究宇宙",
                "universe_pit 是唯一的合法 PIT 宇宙（203 个月度快照，每日 asof 800 只）",
                "factor_values 目前已是 PIT 过滤（每日 798-800 只）→ R18 叫它「全池」是措辞错误：它是 PIT 宇宙的日截面，不是无过滤全市场",
                "因此 R18「统一到全池」的实质 = 统一到 PIT；方向本身是对的，只是名字叫错 + 没有区分「宇宙差」与「数据代际差」两个混杂因素",
            ],
            "caveat_confound": "R18 的旧 vs 重建差异同时混了两个变化：宇宙（静态813→PIT）+ 数据代际（旧 panel 建于 12-12，早于 12-13 的 turnover_rate(万分比→百分比) 与 volume(手→股) 单位修正）。R19 另做分解，见 out/r19_audit_report.json 的 D-1 项。",
            "rerun_d_backtest": "D 段（2010-2018）本身已经是 PIT 口径，不需要重跑；需要重跑的是「与 2019-2026 的可比性」= 用 R18 已重建的 PIT 2019-2026 重新做 5 offset / IS / OOS 的对照。",
        },
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["ruling_unified_caliber"], ensure_ascii=False)[:300])
    print("written", OUT)


if __name__ == "__main__":
    main()
