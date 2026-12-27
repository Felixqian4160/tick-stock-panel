#!/usr/bin/env python
"""R16B 一、字段字典：单一真相源 `registry/field_definitions.json` → codegen。

用法:
  python scripts/r16_field_dictionary.py --build     # 从实际 parquet schema + 元数据生成真相源
  python scripts/r16_field_dictionary.py --generate  # 由真相源生成 out/r16_field_dictionary.json + DATA_FIELD_DICTIONARY.md
  python scripts/r16_field_dictionary.py --check     # 断言真相源列集 == 实际 parquet 列集（退出码 0/1）

真相源结构: {schema, round, layers, tables: {table: {path, layer, adjust_basis,
missing_semantics, columns: {col: {unit, adjust_basis, source_layer, definition,
formula_if_derived, lookback, causal, missing_semantics, aliases, audit_status, version}}}}}
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
DATA = PROJECT / "data"
OUT = HERE / "out"
REG = HERE / "registry"
SOURCE = REG / "field_definitions.json"
DICT_JSON = OUT / "r16_field_dictionary.json"
DICT_MD = HERE / "DATA_FIELD_DICTIONARY.md"
VERSION = "r16b.1"

# ---------------------------------------------------------------- 字段元数据
D = "-"  # 不适用


def _f(unit, adj, defn, formula="", lookback=0, causal=True, miss="", aliases=None, audit="已审计"):
    return dict(unit=unit, adjust_basis=adj, definition=defn, formula_if_derived=formula,
                lookback=lookback, causal=causal, missing_semantics=miss,
                aliases=aliases or [], audit_status=audit, version=VERSION)


# ---- A1/A3：表级频率与去重键（审计缺口 A1/A3） ----
# 规则化而非逐表硬编码：新增表若落不进规则会直接抛异常，不会静默得到错元数据。
_SYMBOL_DATE = ["symbol", "date"]
_FIN_KEY = ["symbol", "period_end", "announce_date"]


def _frequency_of(name: str) -> str:
    if name.startswith("financials_"):
        return "1q+event"
    if name == "instruments":
        return "静态维表（日更）"
    if name.startswith("ext_data/"):
        return "1d（按日分区）"
    if name == "adj_factor":
        return "1d（事件+日频）"
    if name in ("kline_daily", "kline_daily_raw", "kline_daily_enriched", "yearly",
                "factor_values", "factor_values_mid", "kline_etf_daily", "kline_index_daily"):
        return "1d"
    raise ValueError(f"未登记频率的表: {name}")


def _dedup_key_of(name: str) -> list[str]:
    if name.startswith("financials_"):
        return list(_FIN_KEY)
    if name == "instruments":
        return ["symbol"]
    if name in ("kline_daily", "kline_daily_raw", "kline_daily_enriched", "yearly",
                "factor_values", "factor_values_mid", "kline_etf_daily", "kline_index_daily",
                "adj_factor") or name.startswith("ext_data/"):
        return list(_SYMBOL_DATE)
    raise ValueError(f"未登记去重键的表: {name}")


# A2：列级时间语义（quote_ts 是 epoch 毫秒，不是字符串）
COLUMN_EXTRA = {
    "quote_ts": {"epoch_unit": "ms", "timezone": "Asia/Shanghai"},
}


O_ = "复权价（raw × ex_factor；ex_factor 为除权日归一前复权）"

CORE = {
    "symbol": _f(D, D, "标的代码（TSP 统一格式 CODE.EXCH，如 000001.SZ）", miss="不在面板=该日不在 PIT 宇宙", aliases=["ts_code", "股票代码"]),
    "date": _f(D, D, "交易日（YYYY-MM-DD，Date 类型）", aliases=["trade_date"]),
    "ts_code": _f(D, D, "源站证券代码（tushare ts_code 原串，L0 原样保留）", aliases=["symbol"]),
    "trade_date": _f(D, D, "源站交易日（L0 原样保留）", aliases=["date"]),
    "open": _f("元", O_, "开盘价（复权）", aliases=["std_open"]),
    "high": _f("元", O_, "最高价（复权）", aliases=["std_high"]),
    "low": _f("元", O_, "最低价（复权）", aliases=["std_low"]),
    "close": _f("元", O_, "收盘价（复权）", aliases=["std_close"]),
    "volume": _f("股", D, "成交量（股）", aliases=["std_volume"]),
    "amount": _f("元", D, "成交额（元）", aliases=["std_amount"]),
    "raw_close": _f("元", "未复权", "未复权收盘价（源站原始价）", aliases=["std_raw_close"]),
    "raw_high": _f("元", "未复权", "未复权最高价", aliases=["std_raw_high"]),
    "raw_low": _f("元", "未复权", "未复权最低价", aliases=["std_raw_low"]),
    "turnover_rate": _f("%", D, "换手率（百分比；5.0=5%）", "volume(股) / float_shares(股) * 100（float_shares 由 financials_shares 万股×1e4 按 announce_date 因果对齐）", aliases=["std_turnover_rate"]),
    "consecutive_limit_ups": _f("天", D, "连续涨停天数（0=非涨停）", aliases=["std_consecutive_limit_ups"]),
    "consecutive_limit_downs": _f("天", D, "连续跌停天数（0=非跌停）", aliases=["std_consecutive_limit_downs"]),
    "quote_ts": _f("epoch", D, "行情快照时间戳（源站报价时间；停牌/无快照为 null）", miss="大量 null；部分分区缺该列（schema 漂移）", aliases=["std_quote_ts"], audit="有已知缺口"),
    "mkt_ret_1d": _f("比例", D, "全市场等权均价日收益（按 date 截面均价后 shift(1)）", "mean(close over date) / shift(1) - 1", lookback=1, aliases=["std_mkt_ret_1d"]),
    "prev_close": _f("元", O_, "前收盘价（复权序列内）", lookback=1, aliases=["std_prev_close"]),
    # L0 raw（tushare 原始列）
    "pre_close": _f("元", "未复权", "前收盘价（源站原始）"),
    "change": _f("元", "未复权", "涨跌额（源站原始 = close - pre_close）"),
    "pct_chg": _f("%", "未复权", "涨跌幅（源站原始，百分数）"),
    "vol": _f("手", "未复权", "成交量（源站原始单位：手）"),
    # adj_factor
    "adj_factor": _f(D, "源站累积因子（单调递增）", "源站累积复权因子（原样保留）"),
    "ex_factor": _f(D, "逐事件因子（除权日归一重置为 1.0）", "派生事件复权比值 = adj_factor / 上次除权前值", "adj_factor 按事件段归一", lookback=0),
    # instruments
    "name": _f(D, D, "证券简称"),
    "code": _f(D, D, "6 位证券代码（无后缀）"),
    "exchange": _f(D, D, "交易所（SZ/SH/BJ）"),
    "region": _f(D, D, "地区"),
    "type": _f(D, D, "证券类型（stock / etf / index）"),
    "listing_date": _f(D, D, "上市日期（字符串）"),
    "total_shares": _f("股", D, "总股本（股）"),
    "float_shares": _f("股", D, "流通股本（股）"),
    "tick_size": _f("元", D, "最小变动价位"),
    "limit_up": _f("元", D, "涨停价（设计上该列为空，由 pipeline 理论价降级推算）", miss="100% 空（设计如此）", audit="已审计(空列)"),
    "limit_down": _f("元", D, "跌停价（同 limit_up，空列）", miss="100% 空（设计如此）", audit="已审计(空列)"),
    "as_of": _f(D, D, "维表快照日期"),
    # financials
    "period_end": _f(D, D, "报告期（YYYY-MM-DD，String）"),
    "report_date": _f(D, D, "披露日（源站 report_date，String）", aliases=["announce_date"]),
    "announce_date": _f(D, D, "公告日（= report_date 副本；供 load_fundamental_snapshot 因果对齐）", aliases=["report_date"]),
    "roe": _f("%", D, "净资产收益率 ROE（%）"),
    "roa": _f("%", D, "总资产收益率 ROA（%）"),
    "gross_margin": _f("%", D, "毛利率（%）"),
    "net_margin": _f("%", D, "净利率（%）"),
    "debt_to_asset_ratio": _f("%", D, "资产负债率（%）"),
    "revenue_yoy": _f("%", D, "营业收入同比增速（%）"),
    "net_income_yoy": _f("%", D, "归母净利润同比增速（%）"),
    "operating_cash_to_revenue": _f(D, D, "经营活动现金流 / 营业收入"),
    "current_ratio": _f(D, D, "流动比率"),
    "quick_ratio": _f(D, D, "速动比率"),
    "basic_eps": _f("元", D, "基本每股收益（元）"),
    "bps": _f("元", D, "每股净资产（元）"),
    "revenue": _f("元", D, "营业收入"),
    "operating_cost": _f("元", D, "营业成本"),
    "selling_expense": _f("元", D, "销售费用"),
    "admin_expense": _f("元", D, "管理费用"),
    "rd_expense": _f("元", D, "研发费用"),
    "operating_profit": _f("元", D, "营业利润"),
    "financial_expense": _f("元", D, "财务费用"),
    "total_profit": _f("元", D, "利润总额"),
    "income_tax": _f("元", D, "所得税费用"),
    "net_income": _f("元", D, "净利润"),
    "net_income_attributable": _f("元", D, "归属于母公司股东的净利润"),
    "total_assets": _f("元", D, "总资产"),
    "total_current_assets": _f("元", D, "流动资产合计"),
    "total_non_current_assets": _f("元", D, "非流动资产合计"),
    "cash_and_equivalents": _f("元", D, "现金及现金等价物"),
    "accounts_receivable": _f("元", D, "应收账款"),
    "total_liabilities": _f("元", D, "总负债"),
    "total_equity": _f("元", D, "股东权益合计"),
    "net_operating_cash_flow": _f("元", D, "经营活动现金流净额"),
    "net_investing_cash_flow": _f("元", D, "投资活动现金流净额"),
    "net_financing_cash_flow": _f("元", D, "筹资活动现金流净额"),
    "capex": _f("元", D, "资本开支"),
    "net_cash_change": _f("元", D, "现金及现金等价物净增加额"),
    # ext_data
    "score": _f(D, D, "扩展评分（ext_data 表写入；策略按其排名/选股）", causal="由当日或更早数据计算（表自证）"),
    "rank": _f(D, D, "扩展排名（1=最高分）"),
    "gate": _f(D, D, "闸门/暴露系数（市场级 0~1）"),
    "allow": _f(D, D, "是否放行（0/1）"),
    "regime_score": _f(D, D, "市场 regime 评分"),
    "regime_state": _f(D, D, "regime 状态标签"),
    "股票代码": _f(D, D, "同花顺原始股票代码"),
    "股票简称": _f(D, D, "同花顺股票简称"),
    "所属概念": _f(D, D, "同花顺概念板块"),
    "所属同花顺行业": _f(D, D, "同花顺行业分类"),
}

# 同名字段在不同表里单位不同（单位双轨，见 I3）。必须按表覆盖：
# financials_shares.float_shares 存「万股」，instruments.float_shares 存「股」。
# 实测 600519.SH：shares=125008.1601（万股） vs instruments=1250081601.0（股），差 1e4。
TABLE_COLUMN_OVERRIDES: dict[tuple[str, str], dict] = {
    ("financials_shares", "float_shares"): dict(
        unit="万股",
        definition="流通股本（万股；×1e4 = 股）",
        aliases=["float_shares_wan"],
    ),
}

def _extract_cols(formula: str, known: set[str]) -> list[str]:
    """A7：从派生公式里提取输入列（同时支持 ctx.col("x") 与裸列名 DSL）。"""
    import re as _re

    f = formula or ""
    cs = set(_re.findall(r'ctx\.col\(["\']([^"\']+)["\']\)', f))
    for tok in _re.findall(r"[A-Za-z_][A-Za-z0-9_]*", f):
        if tok in known:
            cs.add(tok)
    return sorted(c for c in cs if c in known)


def _null_rates() -> dict[str, dict]:
    """B9：读实测空值率（scripts/r28_null_rate.py 产出）。读不到就返回空。"""
    fp = OUT / "field_null_rate.json"
    if not fp.is_file():
        return {}
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _providers() -> dict[str, str]:
    """实际生效的数据源（读 preferences.json，不写死）。

    直接写死会随用户改配置静默失真，因此这里读运行配置。
    """
    fp = DATA / "user_data" / "preferences.json"
    keys = {
        "daily_data_provider": "kline_daily",
        "adj_factor_provider": "adj_factor",
        "financial_data_provider": "financials",
        "realtime_data_provider": "quote_ts",
        "minute_data_provider": "minute",
    }
    out = {}
    if fp.is_file():
        try:
            prefs = json.loads(fp.read_text(encoding="utf-8"))
            for k, v in keys.items():
                if prefs.get(k):
                    out[v] = prefs[k]
        except Exception:
            pass
    return out


def _source_of(name: str) -> dict:
    """A8：每张表的来源（vendor + dataset）。派生表标注 derived_from。"""
    prov = _providers()
    if name.startswith("kline_daily_raw"):
        return {"vendor": prov.get("kline_daily", "unknown"), "dataset": "daily", "layer": "L0 源站原样"}
    if name.startswith("kline_daily"):
        return {"vendor": prov.get("kline_daily", "unknown"), "dataset": "daily", "derived_from": "kline_daily_raw"}
    if name == "adj_factor":
        return {"vendor": prov.get("adj_factor", "unknown"), "dataset": "adj_factor"}
    if name == "instruments":
        return {"vendor": prov.get("kline_daily", "unknown"), "dataset": "instruments"}
    if name.startswith("financials_"):
        return {"vendor": prov.get("financials", "unknown"), "dataset": name[len("financials_"):]}
    if name == "yearly":
        return {"vendor": "derived", "dataset": "yearly", "derived_from": "kline_daily_enriched"}
    if name == "factor_values":
        return {"vendor": "derived", "dataset": "factor_values", "derived_from": "yearly"}
    if name == "factor_values_mid":
        return {"vendor": "derived", "dataset": "factor_values_mid", "derived_from": "yearly"}
    if name.startswith("ext_data/"):
        return {"vendor": "research", "dataset": name[len("ext_data/"):], "layer": "L4 侧表"}
    return {"vendor": "unknown", "dataset": name}


def _pit_precision(name: str) -> str:
    """财务表的 PIT 精度：announce_date==period_end 比例 > 0.95 → period_end(近似)。

    实测（2026-12-25）：metrics/income/balance_sheet/cash_flow 均为 0.0，
    只有 shares 为 1.0 → 说明 shares 的 announce_date 不是真实披露日，
    不能当成 point-in-time 可用日。
    """
    if not name.startswith("financials_"):
        return "n/a"
    sub = name[len("financials_"):]
    fp = DATA / "financials" / sub / "part.parquet"
    if not fp.is_file():
        return "unknown"
    try:
        df = pl.read_parquet(fp, columns=["period_end", "announce_date"])
        eq = float((df["announce_date"] == df["period_end"]).mean())
        return "period_end(近似，非真实披露日)" if eq > 0.95 else "announce_date(真实披露日)"
    except Exception:
        return "unknown"


TABLES = {
    "kline_daily": dict(path="data/kline_daily/date=*/part.parquet", layer="L1", adjust_basis="复权价（ex_factor）",
                        missing_semantics="停牌=无行；该日不在 PIT 宇宙=无行"),
    "kline_daily_raw": dict(path="data/kline_daily_raw/date=*/part.parquet", layer="L0", adjust_basis="未复权（源站原样）",
                            missing_semantics="缺失日期=未同步（12-15~12-18 缺）"),
    "kline_daily_enriched": dict(path="data/kline_daily_enriched/date=*/part.parquet", layer="L2", adjust_basis="复权价 + raw_* 原始价并存",
                                 missing_semantics="停牌=无行；quote_ts 多为 null"),
    "yearly": dict(path="data/yearly/{year}.parquet", layer="L3", adjust_basis="同 enriched + mkt_ret_1d",
                   missing_semantics="按 PIT 宇宙过滤；停牌=无行"),
    "factor_values": dict(path="data/factor_values/{year}.parquet", layer="L4", adjust_basis="同 yearly + 因子列",
                          missing_semantics="NaN=因子暖机不足/无数据；不在行=不在 PIT 宇宙"),
    "factor_values_mid": dict(path="data/factor_values_mid/{year}.parquet", layer="L4", adjust_basis="同 yearly + 中间量列",
                              missing_semantics="NaN=暖机不足"),
    "kline_etf_daily": dict(path="data/kline_etf_daily/date=*/part.parquet", layer="L1(ETF)", adjust_basis="复权价",
                            missing_semantics="仅 2025-08-04 起 335 个分区"),
    "kline_index_daily": dict(path="data/kline_index_daily/date=*/part.parquet", layer="L1(指数)", adjust_basis="复权价",
                              missing_semantics="仅 2025-08-04 起 335 个分区"),
    "adj_factor": dict(path="data/adj_factor/all.parquet", layer="L1 辅表", adjust_basis="既有源站累积 adj_factor 也有派生 ex_factor",
                       missing_semantics="覆盖全市场约 15,013,848 行"),
    "instruments": dict(path="data/instruments/instruments.parquet", layer="L0 维表", adjust_basis=D,
                        missing_semantics="5931 行；limit_up/limit_down 全空（设计）"),
    "financials_metrics": dict(path="data/financials/metrics/part.parquet", layer="L2 财务", adjust_basis=D,
                               missing_semantics="按 (symbol, period_end, announce_date) 去重后 267,679 行"),
    "financials_income": dict(path="data/financials/income/part.parquet", layer="L2 财务", adjust_basis=D,
                              missing_semantics="去重后 357,256 行"),
    "financials_balance_sheet": dict(path="data/financials/balance_sheet/part.parquet", layer="L2 财务", adjust_basis=D,
                                     missing_semantics="去重后 288,445 行"),
    "financials_cash_flow": dict(path="data/financials/cash_flow/part.parquet", layer="L2 财务", adjust_basis=D,
                                 missing_semantics="去重后 317,625 行"),
    "financials_shares": dict(path="data/financials/shares/part.parquet", layer="L2 财务", adjust_basis=D,
                              missing_semantics="299,764 行"),
}

LAYERS = {
    "L0": "源站原样落盘（未标准化 / 未复权）",
    "L1": "标准化日线（复权价、volume=股、amount=元、symbol=CODE.EXCH）",
    "L2": "富化层（+ raw_* / turnover_rate / 涨跌停计数 / quote_ts / 财务）",
    "L3": "按年分片 + PIT 宇宙过滤 + mkt_ret_1d",
    "L4": "因子值面板（内置因子 + uf_* 自定义因子，具体条目数见 FACTOR_DICTIONARY.md）；侧的 ext_data 评分表",
}


# ---------------------------------------------------------------- 实际 schema
def _schema_or_none(glob: str):
    """读一批 parquet 的并集 schema（可能跨分区有 schema 漂移）。

    必须扫**全部分区**：原实现只抽样 files[:2] + files[-2:]，
    一旦「末两个分区」刚好都不带某个漂移列，并集就会漏掉真实存在的列，
    把字典 --check 误判成「字典多了列」。
    实测全量扫 4124 个分区只要 0.32s（只读 footer，不读数据），没有抽样理由。
    """
    files = sorted(Path(PROJECT).glob(glob))
    if not files:
        return None
    cols = {}
    nvar = 0
    s0 = None
    for f in files:
        s = pl.read_parquet_schema(f)
        key = tuple(s.keys())
        if s0 is None:
            s0 = key
        elif key != s0:
            nvar += 1
        for k, v in s.items():
            cols.setdefault(k, str(v))
    return cols, nvar


def actual_schemas() -> dict[str, dict]:
    """table -> {col: dtype}"""
    out: dict[str, dict] = {}
    out["kline_daily"] = _schema_or_none("data/kline_daily/date=*/part.parquet")[0]
    out["kline_daily_raw"] = _schema_or_none("data/kline_daily_raw/date=*/part.parquet")[0]
    out["kline_daily_enriched"] = _schema_or_none("data/kline_daily_enriched/date=*/part.parquet")[0]
    out["yearly"] = dict(pl.read_parquet_schema(DATA / "yearly" / "2025.parquet"))
    out["factor_values"] = dict(pl.read_parquet_schema(DATA / "factor_values" / "2025.parquet"))
    out["factor_values_mid"] = dict(pl.read_parquet_schema(DATA / "factor_values_mid" / "2025.parquet"))
    out["kline_etf_daily"] = _schema_or_none("data/kline_etf_daily/date=*/part.parquet")[0]
    out["kline_index_daily"] = _schema_or_none("data/kline_index_daily/date=*/part.parquet")[0]
    out["adj_factor"] = dict(pl.read_parquet_schema(DATA / "adj_factor" / "all.parquet"))
    out["instruments"] = dict(pl.read_parquet_schema(DATA / "instruments" / "instruments.parquet"))
    for t in ("metrics", "income", "balance_sheet", "cash_flow", "shares"):
        out[f"financials_{t}"] = dict(pl.read_parquet_schema(DATA / "financials" / t / "part.parquet"))
    # ext_data
    for d in sorted((DATA / "ext_data").iterdir()):
        if not d.is_dir():
            continue
        parts = (list(d.glob("timeseries/date=*/part.parquet"))[:1]
                 or list(d.glob("date=*/part.parquet"))[:1]
                 or list(d.glob("part.parquet"))[:1])
        if parts:
            out[f"ext::{d.name}"] = dict(pl.read_parquet_schema(parts[0]))
        else:
            out[f"ext::{d.name}"] = {}
    return out


# ---------------------------------------------------------------- 生成真相源
def _factor_index() -> dict[str, dict]:
    """factor dictionary 的列名 -> entry 索引（id 或 aliases）"""
    path = OUT / "r16_factor_dictionary.json"
    if not path.is_file():
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    idx = {}
    for e in d.get("entries", []):
        idx[e["id"]] = e
        for a in e.get("aliases") or []:
            idx.setdefault(a, e)
    return idx


def _meta(col: str, fidx: dict[str, dict]) -> dict:
    if col in CORE:
        return dict(CORE[col])
    e = fidx.get(col)
    if e is not None:
        return dict(unit=e.get("units", D), adjust_basis=("复权价（同列 close）" if "close" in (e.get("data_source") or []) else D),
                    definition=e.get("definition", ""), formula_if_derived=e.get("formula", ""),
                    lookback=e.get("lookback", 0), causal=bool(e.get("causal", True)),
                    missing_semantics="NaN=暖机不足/无数据", aliases=list(e.get("aliases") or []),
                    audit_status=e.get("audit_status", "已审计"), version=str(e.get("version", "1")))
    if col.startswith("mid_"):
        return dict(unit="无量纲", adjust_basis=D,
                    definition=f"中间量列（原 uf_{col} 的内部中间列，拆表后列名 {col}）",
                    formula_if_derived="", lookback=0, causal=True,
                    missing_semantics="NaN=暖机不足", aliases=[f"uf_{col}"], audit_status="已审计(重构拆分)", version=VERSION)
    return dict(unit=D, adjust_basis=D, definition="（未登记字段，待补）", formula_if_derived="", lookback=0,
                causal=True, missing_semantics="", aliases=[], audit_status="未登记", version=VERSION)


def build_source() -> dict:
    act = actual_schemas()
    null_rates = _null_rates()
    fidx = _factor_index()
    tables: dict[str, dict] = {}
    for name, meta in TABLES.items():
        cols = act.get(name, {})
        cols_meta = {c: {**_meta(c, fidx), **TABLE_COLUMN_OVERRIDES.get((name, c), {})}
                     for c in cols}
        for c, extra in COLUMN_EXTRA.items():
            if c in cols_meta:
                cols_meta[c].update(extra)
        # B9：空值率与「全空列」标记。用户禁止删字段，因此只能显式标注。
        nr = null_rates.get(name) or {}
        for c, m in cols_meta.items():
            rate = (nr.get("null_rate") or {}).get(c)
            m["null_rate"] = rate
            if rate is not None and rate >= 1.0:
                m["audit_status"] = "已审计（全空列，不可用）"

        # A7：派生字段的输入列（公式里引用到的列）。源列没有公式 → inputs=[]
        known_all = {cc for vv in act.values() for cc in vv}
        for c, m in cols_meta.items():
            fml = m.get("formula_if_derived") or ""
            m["inputs"] = _extract_cols(fml, known_all) if fml else []
        tables[name] = {
            "path": meta["path"], "layer": meta["layer"], "adjust_basis": meta["adjust_basis"],
            "missing_semantics": meta["missing_semantics"],
            "frequency": _frequency_of(name),
            "dedup_key": _dedup_key_of(name),
            "pit_precision": _pit_precision(name),
            "source": _source_of(name),
            "n_columns": len(cols),
            "columns": cols_meta,
        }
    # financials: adjust layer key prefix mapping done above via TABLES names
    # ext_data
    ext_meta = {
        "symbol": CORE["symbol"], "code": CORE["code"], "score": CORE["score"], "rank": CORE["rank"],
        "gate": CORE["gate"], "allow": CORE["allow"], "regime_score": CORE["regime_score"],
        "regime_state": CORE["regime_state"], "股票代码": CORE["股票代码"],
        "股票简称": CORE["股票简称"], "所属概念": CORE["所属概念"], "所属同花顺行业": CORE["所属同花顺行业"],
    }
    ext_dirs = sorted(p.name for p in (DATA / "ext_data").iterdir() if p.is_dir())
    for name in ext_dirs:
        key = f"ext::{name}"
        cols = act.get(key, {})
        # A7：ext 表同样要给派生列补 inputs。此前该分支只从 ext_meta/_meta 取元数据，
        # 漏了 A7 的 inputs 步骤，导致 ext 表里任何带全局公式的列（如 turnover_rate）
        # 都没有 inputs —— 判据 test_a7 会挂。这里与主分支保持同一口径。
        known_all_ext = {cc for vv in act.values() for cc in vv}
        cols_meta = {c: dict(ext_meta.get(c, _meta(c, fidx))) for c in cols}
        for c, m in cols_meta.items():
            fml = m.get("formula_if_derived") or ""
            m["inputs"] = _extract_cols(fml, known_all_ext) if fml else []
        # 路径必须按真实 mode 写：snapshot 表落 data/ext_data/{id}/part.parquet，
        # 写成 timeseries/date=* 会让「表在哪」这条元数据直接说错。
        _mode = "timeseries"
        _cfg = DATA / "ext_data" / name / "config.json"
        if _cfg.is_file():
            try:
                _mode = json.loads(_cfg.read_text(encoding="utf-8")).get("mode") or "timeseries"
            except Exception:  # noqa: BLE001 - 配置坏了不能静默当成 timeseries
                _mode = "unknown"
        _path = (f"data/ext_data/{name}/part.parquet" if _mode == "snapshot"
                 else f"data/ext_data/{name}/timeseries/date=*/part.parquet")
        tables[f"ext_data/{name}"] = {
            "path": _path,
            "layer": "L4 侧表", "adjust_basis": D,
            "missing_semantics": ("单文件快照；无行=该表未发布" if _mode == "snapshot"
                                  else "按日期分区；缺失日期=无数据"),
            "frequency": _frequency_of(f"ext_data/{name}"),
            "dedup_key": _dedup_key_of(f"ext_data/{name}"),
            "pit_precision": "n/a",
            "source": _source_of(f"ext_data/{name}"),
            "n_columns": len(cols),
            "columns": cols_meta,
        }
    tables_sorted = dict(sorted(tables.items()))
    return {
        "schema": "hermes_bridge.field_definitions.v1",
        "timezone": "Asia/Shanghai",
        "round": "R16B",
        "note": "单一真相源：列集来自实际 parquet schema（actual_schemas），元数据来自本脚本的 CORE 表 + factor dictionary",
        "layers": LAYERS,
        "n_tables": len(tables_sorted),
        "n_fields": sum(len(t["columns"]) for t in tables_sorted.values()),
        "tables": tables_sorted,
    }


def write_source() -> int:
    src = build_source()
    REG.mkdir(exist_ok=True)
    SOURCE.write_text(json.dumps(src, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {SOURCE.relative_to(HERE)}: tables={src['n_tables']} fields={src['n_fields']}")
    return 0


# ---------------------------------------------------------------- codegen
def generate() -> int:
    src = json.loads(SOURCE.read_text(encoding="utf-8"))
    act = actual_schemas()
    fields = []
    for tname, t in src["tables"].items():
        cols = t["columns"]
        dtypes = act.get(tname.replace("ext_data/", "ext::"), {}) if tname.startswith("ext_data/") else act.get(tname, {})
        for col, m in cols.items():
            fields.append({
                "table": tname, "column": col, "dtype": str(dtypes.get(col, "")),
                "unit": m.get("unit", D), "adjust_basis": m.get("adjust_basis", D),
                "source_layer": t.get("layer", ""),
                "definition": m.get("definition", ""), "formula_if_derived": m.get("formula_if_derived", ""),
                "lookback": m.get("lookback", 0), "causal": bool(m.get("causal", True)),
                "missing_semantics": m.get("missing_semantics", "") or t.get("missing_semantics", ""),
                "aliases": m.get("aliases", []), "audit_status": m.get("audit_status", "已审计"),
                "version": m.get("version", VERSION),
            })
    doc = {
        "round": "R16B", "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "source_of_truth": "registry/field_definitions.json",
        "note": "由 scripts/r16_field_dictionary.py --generate 从真相源 codegen；verify 断言列集一致",
        "layers": src["layers"],
        "counts": {"tables": len(src["tables"]), "fields": len(fields)},
        "tables": {k: {kk: vv for kk, vv in v.items() if kk != "columns"} for k, v in src["tables"].items()},
        "fields": fields,
    }
    OUT.mkdir(exist_ok=True)
    DICT_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")

    # markdown
    lines = ["# DATA_FIELD_DICTIONARY — R16B 字段字典", "",
             f"> 单一真相源 `registry/field_definitions.json`（{src['n_tables']} 张表 / {src['n_fields']} 个字段）",
             "> 由 `scripts/r16_field_dictionary.py --generate` 生成；`--check` 断言与 parquet 列集一致。", "",
             f"timezone: **{src.get('timezone', '')}**（全局；epoch 列另见 epoch_unit）", "",
             "## 数据分层", ""]
    for k, v in src["layers"].items():
        lines.append(f"- **{k}** — {v}")
    lines += ["", "## 表清单", "", "| 表 | 层 | 频率 | 去重键 | PIT | 列数 | 路径 |",
              "|---|---|---|---|---|---:|---|"]
    for tname, t in src["tables"].items():
        dk = ",".join(t.get("dedup_key") or [])
        lines.append(f"| {tname} | {t.get('layer','')} | {t.get('frequency','')} | {dk} | {t.get('pit_precision','')} | {len(t['columns'])} | `{t.get('path','')}` |")
    lines.append("")
    for tname, t in src["tables"].items():
        lines += ["", f"## {tname}", "",
                  f"layer=`{t.get('layer','')}` · frequency={t.get('frequency','')} · "
                  f"dedup_key={','.join(t.get('dedup_key') or [])} · pit={t.get('pit_precision','')} · "
                  f"adjust_basis={t.get('adjust_basis','')} · missing={t.get('missing_semantics','')}", "",
                  "| column | dtype | unit | adjust | layer | definition | formula | lookback | causal | missing | aliases | audit | ver |",
                  "|---|---|---|---|---|---|---|---:|---|---|---|---|---|"]
        for col, m in t["columns"].items():
            defn = (m.get("definition") or "").replace("|", "\\|")
            formula = (m.get("formula_if_derived") or "").replace("|", "\\|")
            al = ",".join(m.get("aliases") or []).replace("|", "\\|")
            dtype = act.get(tname.replace("ext_data/", "ext::"), {}).get(col, "") if tname.startswith("ext_data/") else act.get(tname, {}).get(col, "")
            lines.append(f"| {col} | {dtype} | {m.get('unit','')} | {m.get('adjust_basis','')} | {t.get('layer','')} | {defn} | {formula} | {m.get('lookback',0)} | {'Y' if m.get('causal',True) else 'N'} | {m.get('missing_semantics','')} | {al} | {m.get('audit_status','')} | {m.get('version','')} |")
    DICT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {DICT_JSON.relative_to(HERE)} ({len(fields)} fields) and {DICT_MD.name}")
    return 0


def check() -> int:
    src = json.loads(SOURCE.read_text(encoding="utf-8"))
    act = actual_schemas()
    bad = []
    for tname, t in src["tables"].items():
        key = tname.replace("ext_data/", "ext::") if tname.startswith("ext_data/") else tname
        a = set(act.get(key, {}))
        s = set(t["columns"])
        if a != s:
            bad.append((tname, sorted(a - s)[:5], sorted(s - a)[:5]))
    # also require dict json to match source
    if not DICT_JSON.is_file():
        bad.append(("out/r16_field_dictionary.json", ["missing"], []))
    else:
        doc = json.loads(DICT_JSON.read_text(encoding="utf-8"))
        n_doc = doc["counts"]["fields"]
        if n_doc != src["n_fields"]:
            bad.append(("r16_field_dictionary.json counts", [str(n_doc)], [str(src["n_fields"])]))
    if bad:
        print("FAIL", len(bad))
        for b in bad[:20]:
            print("  ", b)
        return 1
    print(f"PASS: {len(src['tables'])} tables / {src['n_fields']} fields match parquet schema")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rc = 0
    if a.build:
        rc |= write_source()
    if a.generate:
        rc |= generate()
    if a.check:
        rc |= check()
    if not (a.build or a.generate or a.check):
        rc |= write_source() | generate() | check()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
