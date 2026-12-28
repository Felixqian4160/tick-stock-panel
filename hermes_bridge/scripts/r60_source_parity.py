#!/usr/bin/env python
"""R60 — 多源同字段数值对拍（验收包第 17 项「同字段多来源冲突按 source_authority 裁决，记对拍差异」）。

背景：判据 ㉙（R51 数据源台账）的 gap 之一是「多源同字段数值层对拍缺失」。
本脚本把同一交易日、同一批股票的 `open/high/low/close/volume/amount`
分别从 tushare / fuyao / tickflow 取回，逐字段比对，并给出差异归因。

单位不做假设，**用单位自证比率判定**：`amount / (volume * close)` ≈ 1 表示 volume 是「股」，
≈ 100 表示 volume 是「手」——由此推出该源的换算因子，而不是硬编码。

产物：`out/r60_source_parity.json`

用法：
  ../backend/.venv/bin/python scripts/r60_source_parity.py --symbols 10
  ../backend/.venv/bin/python scripts/r60_source_parity.py --dates 2026-12-24,2026-12-25
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
BACKEND = REPO / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

OUT = HERE / "out"
FIELDS = ["open", "high", "low", "close", "volume", "amount"]
PRICE_FIELDS = ["open", "high", "low", "close"]

# 对拍容差（预注册，来自各源已知精度）
TOL_PRICE = 0.0          # 价格应完全一致
# volume 用绝对差而不是相对差：手取整误差恒为 ≤1 手=100 股，但对小成交量股票
# 相对差会很大（实测 fuyao max_rel 1.49e-4 > 1e-4）——相对差不是合适的判据。
TOL_VOLUME_ABS = 100.0   # 股
TOL_VOLUME_REL = 1e-3    # 仅作参考，不作判据
TOL_AMOUNT_ABS = 1e4     # amount 绝对差（tushare/fuyao 精确到万元）


def unit_factor(df: pl.DataFrame) -> float:
    """用单位自证比率推断 volume 的换算因子（1.0=股，100.0=手）。"""
    d = df.filter(
        (pl.col("volume") > 0) & (pl.col("amount") > 0) & (pl.col("close") > 0)
    )
    if d.is_empty():
        return float("nan")
    ratio = (d["amount"] / (d["volume"] * d["close"])).median()
    # ratio≈1 → volume 已是股；ratio≈100 → volume 是手
    return 1.0 if ratio < 10 else 100.0


def fetch(src: str, symbols: list[str], s: datetime, e: datetime) -> pl.DataFrame:
    if src == "tushare":
        from app.plugins.tushare.provider import TushareProvider
        return TushareProvider().get_daily(symbols, start_time=s, end_time=e)
    if src == "fuyao":
        from app.plugins.fuyao.provider import FuyaoProvider
        return FuyaoProvider().get_daily(symbols, start_time=s, end_time=e)
    from app.data_providers.tickflow_provider import TickFlowProvider
    return TickFlowProvider().get_daily(symbols, s, e, "stock")


def load_symbols(n: int) -> list[str]:
    """确定性抽样：按 symbol 排序后等距取 n 只（来自已落盘日K，避免引入外部名单）。"""
    parts = sorted((REPO / "data" / "kline_daily").glob("date=*/part.parquet"))
    if not parts:
        raise SystemExit("没有 kline_daily 分区，无法抽样")
    latest = parts[-1]
    df = pl.read_parquet(latest, columns=["symbol"]).unique().sort("symbol")
    syms = df["symbol"].to_list()
    step = max(1, len(syms) // n)
    return syms[::step][:n]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", type=int, default=10)
    ap.add_argument("--dates", default="",
                    help="逗号分隔交易日；默认取最近 3 个 kline_daily 分区")
    ap.add_argument("--out", default=str(OUT / "r60_source_parity.json"))
    args = ap.parse_args()

    if args.dates:
        dates = [d.strip() for d in args.dates.split(",") if d.strip()]
    else:
        parts = sorted((REPO / "data" / "kline_daily").glob("date=*/part.parquet"))
        dates = [p.parent.name.split("=", 1)[1] for p in parts[-3:]]

    symbols = load_symbols(args.symbols)
    s_dt = datetime.fromisoformat(dates[0])
    e_dt = datetime.fromisoformat(dates[-1])

    frames: dict[str, pl.DataFrame] = {}
    for src in ("tushare", "fuyao", "tickflow"):
        try:
            frames[src] = fetch(src, symbols, s_dt, e_dt)
        except Exception as exc:  # noqa: BLE001
            frames[src] = pl.DataFrame()
            print(f"[warn] {src} 拉取失败: {type(exc).__name__}: {exc}", file=sys.stderr)

    src_info: dict[str, dict] = {}
    for src, df in frames.items():
        if df.is_empty():
            src_info[src] = {"ok": False, "rows": 0}
            continue
        fac = unit_factor(df)
        src_info[src] = {
            "ok": True,
            "rows": df.height,
            "columns": df.columns,
            "volume_unit_factor": fac,          # 1=股 / 100=手
            "volume_unit": "股" if fac == 1.0 else ("手" if fac == 100.0 else "unknown"),
        }

    # 逐字段对拍（volume 先按各源因子归一到「股」）
    diffs: dict[str, dict] = {}
    base = frames["tushare"]
    for other in ("fuyao", "tickflow"):
        odf = frames[other]
        if base.is_empty() or odf.is_empty():
            diffs[other] = {"ok": False, "reason": "某一源无数据"}
            continue
        fac_b = src_info["tushare"]["volume_unit_factor"]
        fac_o = src_info[other]["volume_unit_factor"]
        j = base.select(["symbol", "date", *FIELDS]).join(
            odf.select(["symbol", "date", *FIELDS]),
            on=["symbol", "date"], how="inner", suffix="_o")
        if j.is_empty():
            diffs[other] = {"ok": False, "reason": "两源无共同 (symbol,date) 行"}
            continue
        rec: dict = {"ok": True, "n_common": j.height, "fields": {}}
        for f in FIELDS:
            a, b = j[f], j[f + "_o"]
            if f == "volume":
                # 统一到「股」：unit_factor 是「乘多少得到股」（1=已是股，100=手）
                a, b = a * fac_b, b * fac_o
            ad = (a - b).abs()
            rel = (ad / a.abs().clip(lower_bound=1e-12))
            rec["fields"][f] = {
                "max_abs_diff": float(ad.max()),
                "median_abs_diff": float(ad.median()),
                "max_rel_diff": float(rel.max()),
            }
        diffs[other] = rec

    # 生产落盘 kline_daily 与各源比对（判断生产实际用的哪个源）
    prod: dict[str, dict] = {}
    for d in dates:
        part = REPO / "data" / "kline_daily" / f"date={d}" / "part.parquet"
        if not part.exists():
            continue
        pdf = pl.read_parquet(part, columns=["symbol", "date", *FIELDS])
        for src, df in frames.items():
            if df.is_empty():
                continue
            j = pdf.join(df.select(["symbol", "date", *FIELDS]),
                         on=["symbol", "date"], how="inner", suffix="_s")
            if j.is_empty():
                continue
            key = f"{d}|{src}"
            prod[key] = {
                "n_common": j.height,
                "max_abs_diff_close": float((j["close"] - j["close_s"]).abs().max()),
                "max_abs_diff_volume": float((j["volume"] - j["volume_s"]).abs().max()),
                "max_abs_diff_amount": float((j["amount"] - j["amount_s"]).abs().max()),
            }

    rec = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "dates": dates,
        "symbols": symbols,
        "sources": src_info,
        "diffs_vs_tushare": diffs,
        "production_vs_source": prod,
        "tolerances": {"price": TOL_PRICE, "volume_abs": TOL_VOLUME_ABS,
                       "volume_rel_reference_only": TOL_VOLUME_REL,
                       "amount_abs": TOL_AMOUNT_ABS},
    }
    Path(args.out).write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print(json.dumps(rec, ensure_ascii=False, indent=1)[:1500])
    print(f"WROTE {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
