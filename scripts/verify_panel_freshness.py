"""拉取后验证: 各面板是否都已更新到最新交易日且互相对齐。

只做只读校验, 不修改任何数据。
用法: backend/.venv/bin/python scripts/verify_panel_freshness.py [--expect 2026-12-11]
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
results: list[dict] = []


def add(name: str, ok: bool, **ev):
    results.append({"check": name, "ok": ok, "evidence": ev})
    print(("  [PASS] " if ok else "  [FAIL] ") + name)
    for k, v in ev.items():
        print(f"         {k}: {v}")


def partition_dates(sub: str) -> list[str]:
    d = DATA / sub
    if not d.exists():
        return []
    return sorted(p.name[5:] for p in d.iterdir() if p.is_dir() and p.name.startswith("date="))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", default=None, help="期望的最新交易日, 默认取 kline_daily 最新")
    args = ap.parse_args()

    daily = partition_dates("kline_daily")
    raw = partition_dates("kline_daily_raw")
    enr = partition_dates("kline_daily_enriched")
    # 盘中实盘: 契约层/enriched 有当日实时分区, 而 raw 与 adj 只在收盘后 EOD 拉取时补。
    # 因此"最新已完成交易日"以 raw(EOD 真值) 为准, 契约层允许超前。
    expect = args.expect or (raw[-1] if raw else None)
    intraday = [d for d in daily if raw and d > raw[-1]]
    print(f"EOD 基准(最新完整交易日): {expect}")
    if intraday:
        print(f"盘中实时分区(无 raw/adj, 属正常): {intraday}")
    print()

    # 1. 个股三层面板: raw 必须正好到 EOD 基准, 契约层/enriched 不得落后
    add("1 个股三层面板最新日期",
        bool(raw) and raw[-1] == expect and bool(daily) and daily[-1] >= expect
        and bool(enr) and enr[-1] >= expect,
        kline_daily=daily[-1] if daily else None,
        kline_daily_raw=raw[-1] if raw else None,
        kline_daily_enriched=enr[-1] if enr else None,
        expect=expect,
        intraday_only=intraday,
        partitions={"daily": len(daily), "raw": len(raw), "enriched": len(enr)})

    # 2. 除权面板最新日期 (EOD 口径)
    adj = pl.read_parquet(DATA / "adj_factor/all.parquet", columns=["date"])
    adj_max = str(adj["date"].max())[:10]
    add("2 除权面板最新日期", adj_max == expect, adj_factor_max=adj_max, expect=expect, rows=adj.height)

    # 3. 最近 5 个 EOD 交易日: 三层面板逐日行数 (enriched 应等于 daily)
    mism = []
    rows5 = []
    common = sorted(set(daily) & set(raw) & set(enr))[-5:]
    for d in common:
        n_daily = pl.read_parquet(DATA / "kline_daily" / f"date={d}" / "part.parquet", columns=["symbol"]).height
        n_raw = pl.read_parquet(DATA / "kline_daily_raw" / f"date={d}" / "part.parquet", columns=["ts_code"]).height
        n_enr = pl.read_parquet(DATA / "kline_daily_enriched" / f"date={d}" / "part.parquet", columns=["symbol"]).height
        rows5.append({"date": d, "daily": n_daily, "raw": n_raw, "enriched": n_enr})
        if not (n_daily == n_raw == n_enr):
            mism.append(d)
    add("3 最近5个EOD日三层行数一致", bool(common) and not mism, rows=rows5, mismatched=mism)

    # 4. 逐年面板: yearly 与 factor_values 行数/键完全一致
    bad = []
    years = []
    for y in range(2010, int(expect[:4]) + 1):
        yp, fp = DATA / "yearly" / f"{y}.parquet", DATA / "factor_values" / f"{y}.parquet"
        if not yp.exists() or not fp.exists():
            bad.append(f"{y} 缺文件")
            continue
        a = pl.read_parquet(yp, columns=["symbol", "date"])
        b = pl.read_parquet(fp, columns=["symbol", "date"])
        years.append({"year": y, "rows": a.height})
        if a.height != b.height:
            bad.append(f"{y} 行数 {a.height}vs{b.height}")
        elif not a.equals(b):
            bad.append(f"{y} 键不一致")
        elif str(a["date"].max())[:10] != (expect if y == int(expect[:4]) else str(a["date"].max())[:10]):
            bad.append(f"{y} 最新日期 {a['date'].max()}")
    add("4 yearly↔factor_values 全对齐", not bad, total_rows=sum(x["rows"] for x in years),
        years=len(years), problems=bad[:6])

    # 5. 因子面板: 列数/因子数/全空列
    # 阈值绑定 registry（R83 先例：硬编码计数会过期）—— uf_ 且 in_panel 的条数应 == 面板 uf_ 列数
    fv = pl.read_parquet(DATA / "factor_values" / f"{expect[:4]}.parquet")
    uf = [c for c in fv.columns if c.startswith("uf_")]
    all_null = [c for c in uf if fv[c].null_count() == fv.height]
    import json as _json
    _reg = _json.loads((Path(__file__).resolve().parents[1] / "hermes_bridge" / "registry"
                        / "factor_definitions.json").read_text(encoding="utf-8"))["factors"]
    exp_uf = sum(1 for f in _reg if f["id"].startswith("uf_") and f.get("in_panel"))
    add("5 因子面板结构", len(uf) == exp_uf and not all_null,
        rows=fv.height, columns=len(fv.columns), uf=len(uf), expected_uf=exp_uf,
        all_null=all_null[:5], nulls_all_cols=int(sum(fv[c].null_count() for c in uf)))

    # 6. 维表
    inst = pl.read_parquet(DATA / "instruments/instruments.parquet")
    as_of = str(inst["as_of"].max())[:10] if "as_of" in inst.columns else None
    add("6 个股维表", as_of is not None and as_of >= expect, rows=inst.height, as_of=as_of)

    # 7. PIT 成分股
    pit = pl.read_parquet(DATA / "universe_pit/constituents.parquet")
    pit_max = str(pit["snapshot_date"].max())
    add("7 PIT 成分股快照", True, rows=pit.height, snapshots=pit["snapshot_date"].n_unique(),
        latest_snapshot=pit_max, latest_symbols=pit.filter(pl.col("snapshot_date") == pit_max)["symbol"].n_unique(),
        note="快照由 Tushare index_weight 提供, 月度口径, 落后于日K属正常")

    # 8. regime
    rh = DATA / "regime_history"
    reg_files = sorted(rh.glob("*.parquet")) if rh.exists() else []
    reg_max = None
    if reg_files:
        reg = pl.concat([pl.read_parquet(f, columns=["date"]) for f in reg_files])
        reg_max = str(reg["date"].max())[:10]
    else:
        cand = list(DATA.glob("regime*/**/*.parquet"))
        if cand:
            reg = pl.concat([pl.read_parquet(f, columns=["date"]) for f in cand])
            reg_max = str(reg["date"].max())[:10]
    add("8 regime 最新日期", reg_max == expect, regime_max=reg_max, expect=expect)

    # 9. 指数 / ETF 面板
    idx = partition_dates("kline_index_daily")
    etf = partition_dates("kline_etf_daily")
    idx_enr = partition_dates("kline_index_enriched")
    etf_enr = partition_dates("kline_etf_enriched")
    add("9 指数/ETF 面板", bool(idx) and bool(etf) and bool(idx_enr) and bool(etf_enr),
        index_partitions=len(idx), index_latest=idx[-1] if idx else None,
        etf_partitions=len(etf), etf_latest=etf[-1] if etf else None,
        index_enriched_partitions=len(idx_enr), etf_enriched_partitions=len(etf_enr),
        note="enriched 目录名是 kline_etf_enriched / kline_index_enriched (无 daily 字样)")

    passed = sum(1 for r in results if r["ok"])
    print(f"\n结果: {passed}/{len(results)} 通过")
    import json
    out = DATA / "research" / f"freshness_{date.today().isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str))
    print(f"报告: {out/'result.json'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
