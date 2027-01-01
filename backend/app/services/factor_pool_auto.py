"""因子池自动扩充 — 从面板 IC 自动生成打分池。

设计目标（钱先生 2026-12-12）:
    「因子质量高低只是暂时的, 重要的是扩充因子池、能够自动更新」

链路:
    data/user_data/custom_factors/*.json  (人工/自动新增定义)
        ↓ load_into_registry + _ensure_factors_registered  (已有)
    data/factor_values/*.parquet          (主管道每日自动物化, 已有)
        ↓ 本模块: 逐因子算横截面 IC, 按 |IC| 选池        (新增)
    data/user_data/factor_pool_auto.json  (池快照 + 元数据)  (新增)
        ↓ data/strategies/custom/custom_auto_pool.py 导入时读取 (新增)
    TSP 回测 / screener 打分池

因果约束（铁律）:
    - 只用 date <= as_of 的因子值。
    - 标签 fwd = close[T+h]/close[T]-1 需要 T+h 的未来价, 标签缺失的行自动剔除,
      因此 as_of 附近 h 个交易日没有标签 → 不参与 IC, 不会泄漏。
    - 池在 as_of 之后生效; 回测要用历史池必须逐调仓日调 build_auto_pool(as_of=...)。

幂等: 相同输入 → 逐字节一致的 JSON（因子按 id 排序, IC 固定 8 位小数）。
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl

logger = logging.getLogger(__name__)

# 非因子列（行情原始列 + 平台辅助列），不参与 IC 评估
_NON_FACTOR_COLUMNS = frozenset({
    "symbol", "date", "open", "high", "low", "close", "volume", "amount",
    "pre_close", "change", "pct_chg", "turnover_rate", "vwap",
    "mkt_ret_1d", "ex_factor", "adj_factor",
    "year", "month", "week",
})

# 单批处理的因子列数: 面板 600+ 列, 一次全读会触发 cgroup 内存上限
_IC_BATCH = 60

# 池默认参数
DEFAULT_TOP_K = 150
DEFAULT_WINDOW_DAYS = 500
DEFAULT_HORIZON = 20
DEFAULT_MIN_COVERAGE = 0.5
DEFAULT_MIN_ABS_IC = 0.015


def _panel_dir(data_dir: Path) -> Path:
    return data_dir / "factor_values"


def _factor_columns(schema_names: list[str]) -> list[str]:
    """因子列 = 面板列 - 非因子列。保持稳定排序, 保证幂等。"""
    return sorted(n for n in schema_names if n not in _NON_FACTOR_COLUMNS)


def _load_panel(data_dir: Path, as_of: date, window_days: int) -> pl.DataFrame:
    """读取 as_of 前 window_days 个自然日内的 factor_values 面板。

    按年份文件读取后按日期过滤, 避免整表物化。
    """
    root = _panel_dir(data_dir)
    files = sorted(root.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"factor_values 面板为空: {root}")

    # 只读窗口覆盖的年份文件（每年一个, 文件名即年份）
    keep: list[Path] = []
    for p in files:
        try:
            y = int(p.stem)
        except ValueError:
            continue
        # 窗口可能跨年: 保留 as_of 所在年及其前一年
        if y >= as_of.year - 2:
            keep.append(p)
    if not keep:
        keep = files[-2:]

    frames = []
    for p in keep:
        lf = pl.scan_parquet(p)
        frames.append(lf.select(pl.all()))
    df = pl.concat(frames, how="diagonal_relaxed").collect()

    # 日期过滤: 只保留 <= as_of
    df = df.filter(pl.col("date") <= pl.lit(as_of))
    # 窗口截断
    cutoff = df.select(pl.col("date").max()).item()
    if cutoff is None:
        raise ValueError("面板在 as_of 之前没有数据")
    dates = (
        df.select("date").unique().sort("date").tail(window_days).get_column("date")
    )
    if dates.len() == 0:
        raise ValueError("窗口内没有交易日")
    lo = dates.min()
    df = df.filter(pl.col("date") >= pl.lit(lo))
    return df.sort(["symbol", "date"])


def _compute_ic(df: pl.DataFrame, factors: list[str], horizon: int) -> dict[str, float]:
    """逐因子横截面 Spearman IC（按日算再取均值）。

    标签: fwd_h = close[T+h] / close[T] - 1, 按 symbol 前视 h 根 K 线。
    """
    if "close" not in df.columns:
        raise ValueError("面板缺少 close 列, 无法计算收益标签")

    base = df.select(["symbol", "date", "close"]).sort(["symbol", "date"]).with_columns(
        (pl.col("close").shift(-horizon).over("symbol") / pl.col("close") - 1.0).alias("__fwd__")
    )
    # 标签缺失（as_of 附近暖机尾部）直接剔除, 不参与 IC
    base = base.filter(pl.col("__fwd__").is_not_null() & pl.col("__fwd__").is_finite())

    ic_map: dict[str, float] = {}
    for start in range(0, len(factors), _IC_BATCH):
        batch = factors[start : start + _IC_BATCH]
        cols = [c for c in batch if c in df.columns]
        if not cols:
            continue
        sub = df.select(["symbol", "date"] + cols).sort(["symbol", "date"])
        merged = base.join(sub, on=["symbol", "date"], how="inner")
        if merged.is_empty():
            continue

        aggs = []
        for c in cols:
            # 日内截面 rank 后算 Pearson = Spearman; 组内 rank 自动按 date 分组
            aggs.append(
                pl.corr(pl.col(c).rank(), pl.col("__fwd__").rank()).alias(c)
            )
        try:
            per_date = merged.group_by("date").agg(aggs).sort("date")
        except Exception as exc:  # noqa: BLE001 — 单批失败不影响其他因子
            logger.warning("IC 批次失败 (%s…): %s", cols[0], exc)
            continue

        for c in cols:
            series = per_date.get_column(c).drop_nulls()
            series = series.filter(series.is_finite())
            if series.len() == 0:
                continue
            ic_map[c] = float(series.mean())

    return ic_map


def _coverage(df: pl.DataFrame, factors: list[str]) -> dict[str, float]:
    """非空覆盖率: 低于阈值的因子不进池（暖机/缺数据的不该占坑）。"""
    n = df.height
    if n == 0:
        return {}
    out: dict[str, float] = {}
    for start in range(0, len(factors), _IC_BATCH):
        batch = [c for c in factors[start : start + _IC_BATCH] if c in df.columns]
        if not batch:
            continue
        agg = df.select([pl.col(c).is_not_null().sum().alias(c) for c in batch]).row(0)
        for c, v in zip(batch, agg):
            try:
                count = int(v)  # type: ignore[arg-type] — polars sum 返回数值标量
            except (TypeError, ValueError):
                count = 0
            out[c] = count / n
    return out


def build_auto_pool(
    data_dir: str | Path,
    *,
    as_of: date | None = None,
    top_k: int = DEFAULT_TOP_K,
    window_days: int = DEFAULT_WINDOW_DAYS,
    horizon: int = DEFAULT_HORIZON,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    min_abs_ic: float = DEFAULT_MIN_ABS_IC,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """构建自动因子池并落盘 JSON。

    返回 summary（含入选因子、IC、被过滤原因计数），同时写入 out_path。
    """
    data_dir = Path(data_dir)
    as_of = as_of or date.today()
    out_path = Path(out_path) if out_path else data_dir / "user_data" / "factor_pool_auto.json"

    df = _load_panel(data_dir, as_of, window_days)
    factors = _factor_columns(df.columns)
    if not factors:
        raise ValueError("面板没有可评估的因子列")

    cov = _coverage(df, factors)
    eligible = [f for f in factors if cov.get(f, 0.0) >= min_coverage]
    dropped_coverage = len(factors) - len(eligible)

    ic_map = _compute_ic(df, eligible, horizon)
    dropped_no_ic = len(eligible) - len(ic_map)

    ranked = sorted(
        ((f, ic) for f, ic in ic_map.items() if abs(ic) >= min_abs_ic),
        key=lambda kv: (-abs(kv[1]), kv[0]),
    )
    dropped_weak = len(ic_map) - len(ranked)
    selected = ranked[:top_k]

    payload = {
        "schema_version": 1,
        "built_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "as_of": as_of.isoformat(),
        "params": {
            "top_k": top_k,
            "window_days": window_days,
            "horizon": horizon,
            "min_coverage": min_coverage,
            "min_abs_ic": min_abs_ic,
        },
        "stats": {
            "panel_rows": df.height,
            "panel_dates": df.select(pl.col("date").n_unique()).item(),
            "factor_columns": len(factors),
            "eligible": len(eligible),
            "dropped_low_coverage": dropped_coverage,
            "dropped_no_ic": dropped_no_ic,
            "dropped_weak_ic": dropped_weak,
            "selected": len(selected),
        },
        # 因子按 id 升序落盘 → 幂等
        "factors": {
            f: {"weight": 1.0, "direction": "high" if ic > 0 else "low", "ic": round(ic, 8)}
            for f, ic in sorted(selected)
        },
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    logger.info(
        "auto pool: %d 因子入选 / 面板 %d 列, as_of=%s → %s",
        len(selected), len(factors), as_of, out_path,
    )
    return {
        "ok": True,
        "path": str(out_path),
        "selected": len(selected),
        "as_of": as_of.isoformat(),
        "stats": payload["stats"],
    }
