"""因子面板原生重建 — enriched → yearly → factor_values

职责:
    把盘后主管道产出的 kline_daily_enriched, 切分成年度面板 data/yearly/{year}.parquet,
    再构建因子面板 data/factor_values/{year}.parquet (全部注册因子的逐日截面值)。

设计要点:
    - 全部复用 backend 内构建依赖 (compute_indicators / materialize_scoring_columns /
      因子注册), 不依赖 scripts/ 下脚本 —— 这是生产链路, 不是研究脚本。
    - 默认只重建「最新交易日所在年」, 因为 enriched 每天增量到 T, 历史年因子值不变
      (除权因子变更时主管道已对受影响个股重算 enriched)。全量重建用 rebuild_all=True。
    - yearly 按 813 池过滤 (universe_813.json), 与研究口径一致。
    - 内存友好: 逐年处理, 单年单 warmup, 不一次性加载全部年份。

用法 (被 daily_pipeline 主管道成功后调用):
    from app.services.factor_values_build import rebuild_latest_year
    summary = rebuild_latest_year()
"""

from __future__ import annotations

import logging
import os
import re
from datetime import date as _date
from functools import lru_cache
from pathlib import Path

import polars as pl

from app.factors.registry import all_factors
from app.factors.store import load_all, load_into_registry, to_spec
from app.indicators.pipeline import compute_indicators
from app.strategy.scoring import materialize_scoring_columns

logger = logging.getLogger(__name__)

YEARLY_COLS_KEEP = None  # yearly 保留 enriched 全列 (15 列窄表)


def _data_dir() -> Path:
    from app.config import settings

    return Path(settings.data_dir)


def _universe_813(data_dir: Path) -> set[str] | None:
    """读 813 池; 缺失则不过滤 (返回 None)。"""
    f = data_dir / "universe_813.json"
    if f.exists():
        try:
            import json

            return set(json.loads(f.read_text()))
        except Exception:
            logger.warning("universe_813.json 解析失败, yearly 不过滤")
    return None


def _universe_pit(data_dir: Path) -> pl.DataFrame | None:
    """读时点成分股 (data/universe_pit/constituents.parquet)。

    返回 (snapshot_date, symbol) 两列; 缺失返回 None。
    用 PIT 而不是今天的 813 名单, 是为了消除幸存者偏差 —— 2010 年的真实
    沪深300∪中证500 是 860 只, 与今天的名单并不相同。
    """
    f = data_dir / "universe_pit" / "constituents.parquet"
    if not f.exists():
        return None
    try:
        pit = pl.read_parquet(f)
        if not {"snapshot_date", "symbol"} <= set(pit.columns):
            return None
        return (
            pit.select(
                pl.col("snapshot_date").cast(pl.Utf8, strict=False).str.to_date("%Y%m%d"),
                pl.col("symbol").cast(pl.Utf8),
            )
            .drop_nulls()
            .unique()
            .sort("snapshot_date")
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("universe_pit 读取失败, 回退静态池: %s", e)
        return None


def _filter_pit(panel: pl.DataFrame, pit: pl.DataFrame) -> pl.DataFrame:
    """按「当日最近一个快照」过滤成分股 (时点无偏)。

    每个交易日映射到 <= 该日的最近快照, 再与该快照的成分股做 semi join。
    """
    dates = panel.select("date").unique().sort("date")
    snaps = pit.select("snapshot_date").unique().sort("snapshot_date")
    asof = dates.join_asof(
        snaps,
        left_on="date",
        right_on="snapshot_date",
        strategy="backward",
    )
    # PIT 首个快照 (2010-01-29) 之前的交易日没有"<= 当日"的快照, join_asof 返回 null,
    # 随后 semi join 一条都匹配不上 —— 整段被静默丢弃。实测 2010-01-04~01-28 共 19 个
    # 交易日、31,221 行日K因此从未进入 factor_values。用首个快照向回回填: 早于首个快照
    # 的日子按"最早已知成分股"处理, 这与前向的 asof 语义一致 (不使用未来信息)。
    first_snap = snaps["snapshot_date"].min()
    if first_snap is not None:
        asof = asof.with_columns(pl.col("snapshot_date").fill_null(first_snap))
    keep = (
        panel.select("date", "symbol")
        .join(asof, on="date", how="left")
        .join(pit, on=["snapshot_date", "symbol"], how="semi")
        .unique()
    )
    return panel.join(keep, on=["date", "symbol"], how="semi")


def _latest_enriched_date(data_dir: Path) -> _date | None:
    """从 enriched 分区目录名取最新交易日。"""
    enr = data_dir / "kline_daily_enriched"
    if not enr.exists():
        return None
    days = sorted(d.name[5:] for d in enr.glob("date=*") if d.is_dir())
    if not days:
        return None
    return _date.fromisoformat(days[-1])


def _ensure_factors_registered(data_dir: Path) -> None:
    """循环补注册全部 custom 因子 (依赖顺序)。"""
    load_into_registry(data_dir)
    # 兜底一轮: 极少数引用字母序靠后定义的因子
    defs = load_all(data_dir)
    for _ in range(8):
        registered = {f.id for f in all_factors()}
        pending = [d for d in defs if d["id"] not in registered]
        if not pending:
            break
        added = 0
        for d in pending:
            try:
                from app.factors.registry import register_factor

                register_factor(to_spec(d))
                added += 1
            except Exception:
                pass
        if added == 0:
            break


def _attach_market_return(panel: pl.DataFrame) -> pl.DataFrame:
    """附着市场日收益率列 mkt_ret_1d (共偏度类因子的基础输入)。

    mkt_ret_1d = 全市场等权均价_t / 全市场等权均价_{t-1} - 1

    必须按「日期序列」计算而不是按个股行序 shift: 个股停牌日在该股行序列里
    是缺口, 用 .shift(1).over("symbol") 会取到停牌前的市场均价, 把多日累计
    涨幅当成单日收益 (实测 600837.SH 2024-10-10 偏差达 29pp)。这里先按 date
    聚合出市场价序列, 在日期轴上 shift, 再广播回每行。

    该列是纯截面/时序标量, 与个股无关, 全市场当日取值相同。
    """
    if panel.is_empty() or "close" not in panel.columns:
        return panel
    market = (
        panel.select(["date", "close"])
        .group_by("date")
        .agg(pl.col("close").mean().alias("_mk"))
        .sort("date")
        .with_columns(
            (pl.col("_mk") / pl.col("_mk").shift(1) - 1).alias("mkt_ret_1d")
        )
        .select(["date", "mkt_ret_1d"])
    )
    return panel.join(market, on="date", how="left")


def _build_yearly(data_dir: Path, year: int, universe) -> dict:
    """enriched → data/yearly/{year}.parquet。

    universe 三种形态:
      - pl.DataFrame  : 时点成分股 (snapshot_date, symbol), 按当日最近快照过滤 (推荐)
      - set[str]      : 静态名单 (会引入幸存者偏差, 仅作回退)
      - None          : 不过滤 (全市场)
    """
    enr = data_dir / "kline_daily_enriched"
    out_dir = data_dir / "yearly"
    out_dir.mkdir(parents=True, exist_ok=True)

    year_dates = sorted(
        d.name[5:]
        for d in enr.glob("date=*")
        if d.is_dir() and d.name[5:9] == str(year)
    )
    if not year_dates:
        return {"year": year, "skipped": "enriched 无该年数据"}

    frames = []
    for d in year_dates:
        p = enr / f"date={d}" / "part.parquet"
        if p.exists():
            frame = pl.read_parquet(p)
            if isinstance(universe, set):
                frame = frame.filter(pl.col("symbol").is_in(list(universe)))
            frames.append(frame)
    if not frames:
        return {"year": year, "skipped": "过滤后无数据"}

    panel = pl.concat(frames, how="diagonal_relaxed").sort(["symbol", "date"])
    if isinstance(universe, pl.DataFrame):
        before = panel.height
        panel = _filter_pit(panel, universe)
        pit_dropped = before - panel.height
    else:
        pit_dropped = 0
    if panel.is_empty():
        return {"year": year, "skipped": "PIT 过滤后无数据"}
    panel = _attach_market_return(panel)
    out = out_dir / f"{year}.parquet"
    panel.write_parquet(out)
    return {
        "year": year,
        "rows": panel.height,
        "symbols": panel["symbol"].n_unique(),
        "days": panel["date"].n_unique(),
        "cols": panel.width,
        "pit_dropped_rows": pit_dropped,
        "file": str(out),
    }


# 因子公式里的回看窗口: shift(N) / ts_xxx(x, N) / rolling_xxx(x, N)
_LOOKBACK_RE = re.compile(
    r"(?:shift|ts_[a-z0-9_]+|rolling_[a-z0-9_]+)\(\s*(?:[^,()]{0,40},\s*)?(\d{1,4})"
)
# 兜底: 实测最长回看 = uf_acad_p_m24 = close.shift(21)/close.shift(525)-1
_FALLBACK_MAX_LOOKBACK = 525
_WARMUP_YEARS_MAX = 5
_TRADING_DAYS_PER_YEAR = 242


@lru_cache(maxsize=1)
def _max_lookback_days() -> int:
    """全部已注册因子公式中的最大回看窗口(交易日)。"""
    best = _FALLBACK_MAX_LOOKBACK
    try:
        for f in all_factors():
            fml = getattr(f, "formula", None)
            if isinstance(fml, str):
                for n in _LOOKBACK_RE.findall(fml):
                    best = max(best, int(n))
    except Exception:  # noqa: BLE001 - registry 不可用时用兜底值
        logger.warning("暖机: 读取因子公式失败, 回退 %s 日", _FALLBACK_MAX_LOOKBACK)
    return best


def _warmup_years() -> int:
    """暖机年数 = ceil(最大回看 / 242), 可用 TSP_FACTOR_WARMUP_YEARS 覆盖。

    旧实现固定只拼前 1 年(约 242 交易日), 导致 shift(250~525) 类因子
    每年首段全空 —— uf_acad_p_m24 因此 100% 为 null。
    """
    env = os.environ.get("TSP_FACTOR_WARMUP_YEARS")
    if env:
        return max(1, min(_WARMUP_YEARS_MAX, int(env)))
    years = -(-_max_lookback_days() // _TRADING_DAYS_PER_YEAR)
    return max(1, min(_WARMUP_YEARS_MAX, years))


def _build_factor_values(data_dir: Path, year: int) -> dict:
    """data/yearly/{year}.parquet → data/factor_values/{year}.parquet (全部因子列)。"""
    src = data_dir / "yearly" / f"{year}.parquet"
    if not src.exists():
        return {"year": year, "skipped": "缺 yearly 源"}

    df = pl.read_parquet(src)
    # 暖机: 拼接前 N 年(N 由因子最大回看窗口动态确定, 见 _warmup_years)。
    # 旧实现只拼前 1 年, 使 250~525 日回看的因子每年首段全空。
    n_warm = _warmup_years()
    warm_frames = []
    for back in range(n_warm, 0, -1):  # year-n ... year-1, 时间正序
        p = data_dir / "yearly" / f"{year - back}.parquet"
        if p.exists():
            warm_frames.append(pl.read_parquet(p))
    warm = None
    if warm_frames:
        warm = pl.concat([*warm_frames, df], how="diagonal_relaxed")
        df = warm

    # base 指标
    frame = compute_indicators(df)
    base_cols = set(frame.columns)

    # 财务因子 (kind=base + pit_source=financial_announce) 不由 compute_indicators 产出,
    # 也不进 materialize_scoring_columns(那里跳过 base kind)。必须走生产同一实现
    # attach_fundamental_factors: 公告日次一交易日生效、无数据为 null、绝不填 0。
    # 若不加这一步, 全量重建会把这些财务维度列静默丢掉(只有增量追加脚本才有)。
    from app.backtest.fundamentals import (
        FUNDAMENTAL_FACTOR_NAMES,
        attach_fundamental_factors,
        load_fundamental_snapshot,
    )

    frame = frame.sort(["symbol", "date"])
    snapshot = load_fundamental_snapshot(data_dir)
    if snapshot is not None:
        frame = attach_fundamental_factors(
            frame, snapshot, sorted(FUNDAMENTAL_FACTOR_NAMES)
        )
    else:
        logger.warning("财务快照缺失, %s 年财务因子列将为空", year)
        frame = attach_fundamental_factors(frame, None, sorted(FUNDAMENTAL_FACTOR_NAMES))

    # attach_fundamental_factors 会把快照的源列(bps/roe/... 与 _announce)带进帧。
    # 它们不是因子列, 不能落进 factor_values 面板(会被因子扫描当成因子列)。
    _FUNDAMENTAL_SOURCE_COLS = {
        "bps", "roe", "gross_margin", "net_margin", "revenue_yoy",
        "net_income_yoy", "debt_to_asset_ratio", "_announce",
    }
    leaked = [c for c in frame.columns if c in _FUNDAMENTAL_SOURCE_COLS]
    if leaked:
        frame = frame.drop(leaked)

    # 全部注册因子名 (排除已由 compute_indicators 产出的 base 列与财务因子)
    names = [f.id for f in all_factors()]
    non_base = [
        n for n in names if n not in base_cols and n not in FUNDAMENTAL_FACTOR_NAMES
    ]
    frame = materialize_scoring_columns(frame, non_base)

    # 裁剪回当年 + 保序 + 落盘
    if warm is not None:
        year_dates = set(
            pl.read_parquet(src).to_series(1).unique().to_list()
        )
        frame = frame.filter(pl.col("date").is_in(year_dates))
    frame = frame.sort(["symbol", "date"])

    out_dir = data_dir / "factor_values"
    mid_dir = data_dir / "factor_values_mid"
    out_dir.mkdir(parents=True, exist_ok=True)
    mid_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{year}.parquet"

    # 双表: 中间因子单独成表, 列名统一用 mid_ 前缀(去掉 uf_)
    mid_cols = [c for c in frame.columns if c.startswith(("uf_mid_", "mid_"))]
    mid_out = None
    if mid_cols:
        mid_out = mid_dir / f"{year}.parquet"
        rename = {c: (f"mid_{c[len('uf_mid_'):]}" if c.startswith("uf_mid_") else c)
                  for c in mid_cols}
        frame.select(["symbol", "date", *mid_cols]).rename(rename).write_parquet(mid_out)
    pure = frame.drop(mid_cols) if mid_cols else frame
    pure.write_parquet(out)

    nulls = int(sum(pure.null_count().row(0)))
    return {
        "year": year,
        "rows": pure.height,
        "cols": pure.width,
        "mid_cols": len(mid_cols),
        "factors_materialized": len(non_base),
        "nulls": nulls,
        "file": str(out),
        "mid_file": str(mid_out) if mid_out else None,
    }


def _resolve_universe(data_dir: Path):
    """选 universe: PIT 时点成分股优先, 缺失时回退静态 813, 再缺失则不过滤。"""
    pit = _universe_pit(data_dir)
    if pit is not None and not pit.is_empty():
        return pit
    static = _universe_813(data_dir)
    if static:
        logger.warning("universe_pit 缺失, 回退静态 813 名单 (含幸存者偏差)")
    return static


def rebuild_latest_year() -> dict:
    """重建最新交易日所在年的 yearly + factor_values。主管道成功后调用。"""
    data_dir = _data_dir()
    latest = _latest_enriched_date(data_dir)
    if latest is None:
        return {"ok": False, "reason": "enriched 无数据"}
    year = latest.year

    _ensure_factors_registered(data_dir)
    universe = _resolve_universe(data_dir)

    yearly = _build_yearly(data_dir, year, universe)
    fv = _build_factor_values(data_dir, year)
    return {"ok": True, "latest_enriched": str(latest), "yearly": yearly, "factor_values": fv}


def rebuild_all_years() -> dict:
    """全量重建所有年份 (内存重, 仅首次/历史回填用)。"""
    data_dir = _data_dir()
    _ensure_factors_registered(data_dir)
    universe = _resolve_universe(data_dir)

    enr = data_dir / "kline_daily_enriched"
    years = sorted(
        {int(d.name[5:9]) for d in enr.glob("date=*") if d.is_dir()}
    )
    results = []
    for y in years:
        yearly = _build_yearly(data_dir, y, universe)
        fv = _build_factor_values(data_dir, y)
        results.append({"yearly": yearly, "factor_values": fv})
    return {"ok": True, "years": results}
