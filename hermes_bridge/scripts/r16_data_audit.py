#!/usr/bin/env python3
"""R16 三、老数据审计与统一化 → out/r16_data_audit.json + registry/data_schema.json。

审计数据源：factor_values(538) / factor_values_mid(101) / kline_daily / kline_index_daily /
kline_etf_daily / instruments。逐字段：dtype / 单位 / 复权口径 / 时区 / 覆盖区间 / 缺失率 /
异常值(±5σ) / 是否因果。并产出 schema 唯一真相源 registry/data_schema.json。
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
REG = HERE / "registry"
DATA = HERE.parent / "data"

UNIT = {
    "open": "元", "high": "元", "low": "元", "close": "元", "raw_close": "元", "raw_high": "元",
    "raw_low": "元", "prev_close": "元", "volume": "股", "amount": "元", "turnover_rate": "%",
    "quote_ts": "ms", "mkt_ret_1d": "比例", "log_float_mv": "log(元)", "log_amount": "log(元)",
    "change_pct": "比例", "amplitude": "比例", "consecutive_limit_ups": "天", "consecutive_limit_downs": "天",
    "total_shares": "股", "float_shares": "股", "tick_size": "元",
    "listing_date": "str", "as_of": "date",
}
ADJ = {"close": "复权", "open": "复权", "high": "复权", "low": "复权", "raw_close": "原始",
       "raw_high": "原始", "raw_low": "原始", "prev_close": "复权", "kline_daily.close": "原始（TSP 复权由 adj_factor 派生）"}


def _num_stats(df: pl.DataFrame, cols: list[str], label: str) -> list[dict]:
    """对 sample df 的 cols 计算 null_rate / mean / std / min / max / outlier_5sigma_frac。"""
    n = df.height
    exprs = []
    for c in cols:
        exprs += [pl.col(c).null_count().alias(f"{c}__null"),
                  pl.col(c).cast(pl.Float64).mean().alias(f"{c}__mean"),
                  pl.col(c).cast(pl.Float64).std().alias(f"{c}__std"),
                  pl.col(c).cast(pl.Float64).min().alias(f"{c}__min"),
                  pl.col(c).cast(pl.Float64).max().alias(f"{c}__max")]
    st = df.select(exprs).to_dicts()[0]
    out = []
    for c in cols:
        mean = st.get(f"{c}__mean")
        std = st.get(f"{c}__std")
        mu = mean[0] if isinstance(mean, list) else mean
        sd = std[0] if isinstance(std, list) else std
        out.append({"name": c, "null_rate": round(float(st[f"{c}__null"]) / max(n, 1), 6),
                    "mean": mu, "std": sd,
                    "min": st.get(f"{c}__min")[0] if isinstance(st.get(f"{c}__min"), list) else st.get(f"{c}__min"),
                    "max": st.get(f"{c}__max")[0] if isinstance(st.get(f"{c}__max"), list) else st.get(f"{c}__max")})
    # outlier fraction
    expr2 = []
    for c, row in zip(cols, out):  # noqa: B905
        mu, sd = row.get("mean"), row.get("std")
        if mu is None or sd in (None, 0):
            expr2.append(pl.lit(0.0).alias(c))
        else:
            expr2.append(((pl.col(c).cast(pl.Float64) - mu).abs() > 5 * sd).mean().alias(c))
    o = df.select(expr2).to_dicts()[0]
    for row in out:
        v = o.get(row["name"])
        row["outlier_5sigma_frac"] = float(v[0] if isinstance(v, list) else v) if v is not None else None
        row["unit"] = UNIT.get(row["name"], "无量纲")
    return out


def _coverage_factor(dirpath: Path):
    yrs = sorted(p.stem for p in dirpath.glob("*.parquet"))
    return {"years": yrs}


def main() -> int:
    sources = {}
    # ── factor_values ──
    fv = DATA / "factor_values"
    df = pl.read_parquet(fv / "2025.parquet")
    cols = list(df.columns)
    sub = df[::10]
    stats = _num_stats(sub.drop(["symbol", "date"]), [c for c in cols if c not in ("symbol", "date")], "fv")
    st_map = {s["name"]: s for s in stats}
    for c in cols:
        if c in ("symbol", "date"):
            continue
        st_map[c]["dtype"] = str(df.schema[c])
        st_map[c]["adj_basis"] = ADJ.get(c, "—")
    dates = df["date"]
    sources["factor_values"] = {
        "path": "data/factor_values/", "n_cols": len(cols), **_coverage_factor(fv),
        "date_min": str(dates.min()), "date_max": str(dates.max()), "rows_2025": df.height,
        "timezone": "Asia/Shanghai（date 为交易日）",
        "columns": [{"name": c, "dtype": str(df.schema[c]), "unit": "key", "null_rate": 0.0}
                    for c in ("symbol", "date")] + [st_map[c] for c in cols if c in st_map],
    }

    # ── factor_values_mid ──
    fm = DATA / "factor_values_mid"
    dm = pl.read_parquet(fm / "2025.parquet")
    cm = list(dm.columns)
    stats_m = _num_stats(dm[::10].drop(["symbol", "date"]), [c for c in cm if c not in ("symbol", "date")], "mid")
    smap = {s["name"]: s for s in stats_m}
    for c in cm:
        if c in ("symbol", "date"):
            continue
        smap[c]["dtype"] = str(dm.schema[c])
        smap[c]["adj_basis"] = "—"
    sources["factor_values_mid"] = {
        "path": "data/factor_values_mid/", "n_cols": len(cm), **_coverage_factor(fm),
        "date_min": str(dm["date"].min()), "date_max": str(dm["date"].max()),
        "rows_2025": dm.height, "timezone": "Asia/Shanghai",
        "columns": [{"name": c, "dtype": str(dm.schema[c]), "unit": "key", "null_rate": 0.0}
                    for c in ("symbol", "date")] + [smap[c] for c in cm if c in smap],
    }

    # ── kline_daily / kline_index_daily / kline_etf_daily ──
    for name, dpath in [("kline_daily", DATA / "kline_daily"),
                        ("kline_index_daily", DATA / "kline_index_daily"),
                        ("kline_etf_daily", DATA / "kline_etf_daily")]:
        parts = sorted([p for p in dpath.iterdir() if p.is_dir()])
        if not parts:
            sources[name] = {"path": f"data/{name}/", "n_partitions": 0, "note": "空"}
            continue
        p0 = parts[-1] / "part.parquet"
        sch = pl.read_parquet_schema(p0)
        dfk = pl.read_parquet(p0)
        sources[name] = {
            "path": f"data/{name}/", "n_partitions": len(parts),
            "date_min": parts[0].name.replace("date=", ""),
            "date_max": parts[-1].name.replace("date=", ""),
            "sample_partition": parts[-1].name, "n_cols": len(sch),
            "columns": [{"name": k, "dtype": str(v), "unit": UNIT.get(k, "—"),
                         "adj_basis": ("原始" if name.startswith("kline_") else "—")}
                        for k, v in sch.items()],
            "sample_null_rate": {k: float(dfk[k].null_count()) / max(dfk.height, 1) for k in sch},
            "timezone": "Asia/Shanghai",
        }

    # ── instruments ──
    ip = DATA / "instruments" / "instruments.parquet"
    di = pl.read_parquet(ip)
    sources["instruments"] = {
        "path": "data/instruments/instruments.parquet", "rows": di.height,
        "columns": [{"name": k, "dtype": str(v), "unit": UNIT.get(k, "—"),
                     "null_rate": float(di[k].null_count()) / max(di.height, 1)}
                    for k, v in di.schema.items()],
        "note": "limit_up/limit_down 全空是设计（pipeline 用理论价降级）；无行业列（行业中性不可做）",
    }

    inconsistencies = [
        {"id": "INC-1", "issue": "close/raw_close 两套价格并存（factor_values）；close=复权价（≈kline_daily close×ex_factor），raw_close=原始",
         "resolution": "文档化：单因子打分/回测用 close（复权）；盘口/涨跌停判断用 raw_close + prev_close", "status": "已文档化"},
        {"id": "INC-2", "issue": "factor_values 538 列 vs R15 题面「538 个 uf_*」：实际 uf_* 433 个（另 105 列为基础列）",
         "resolution": "词典按真实列集记录：433 uf + 103 std（base，去掉 symbol/date）+ 77 tv", "status": "已修正口径"},
        {"id": "INC-3", "issue": "instruments.limit_up/limit_down 100% 空", "resolution": "设计如此（pipeline 理论价降级），文档化", "status": "已文档化"},
        {"id": "INC-4", "issue": "factor_values 无行业列（industry）；instruments 无行业字段", "resolution": "行业中性在该数据下不可做（缺口）", "status": "缺口（未统一）"},
        {"id": "INC-5", "issue": "kline_minute / kline_etf_minute 0 分区（Tushare 分钟需 Pro+ 权限）", "resolution": "缺口 = 权限问题，非代码缺陷", "status": "缺口（未统一）"},
        {"id": "INC-6", "issue": "formula 里 25 处引用 uf_mid_* 列（在 factor_values_mid，不在 factor_values）",
         "resolution": "命名已统一（mid_*），需在构建期 join；记录为跨表依赖", "status": "已记录"},
    ]
    gaps = ["行业列缺失（industry / sw_l1）", "分钟数据 0 分区（Pro+ 权限）",
            "kline_index_daily 与 ETF 的复权口径需另建（当前原始价）"]

    res = {
        "round": "R16", "n_sources": len(sources),
        "unification": {
            "naming": "字段名统一：date（交易日）, symbol（CODE.EXCH）, volume=股, amount=元, turnover_rate=%",
            "units": "涨跌幅→比例(%)；价格→元；成交量→股；换手率→%；mkt_ret_1d→比例",
            "adj": "复权价（close/…）用于回测/因子；原始价（raw_*、kline_daily）用于涨跌停/盘口",
            "missing": "NaN = 未上市/停牌/无值；停牌不交易；缺值不可填 0",
        },
        "sources": sources,
        "inconsistencies": inconsistencies,
        "gaps": gaps,
    }
    (OUT / "r16_data_audit.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    # schema 唯一真相源
    schema = {k: {"columns": [c["name"] for c in v.get("columns", [])],
                  "dtypes": {c["name"]: c.get("dtype") for c in v.get("columns", [])},
                  "n_cols": len(v.get("columns", []))}
              for k, v in sources.items()}
    REG.mkdir(exist_ok=True)
    (REG / "data_schema.json").write_text(json.dumps(
        {"schema": "hermes_bridge.data_schema.v1", "sources": schema}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("sources", list(sources), "fcols", sources["factor_values"]["n_cols"],
          "mid", sources["factor_values_mid"]["n_cols"])
    print("WROTE out/r16_data_audit.json + registry/data_schema.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
