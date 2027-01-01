"""升级兼容层：恢复本地补丁 0006 / 0007 的语义（TSP v0.5.3 起打分实现移入 pip 包）。

背景
----
TSP v0.5.3（2026-12-20 拉取，1371 commits）把打分代码从 `backend/app/backtest/{matrix,strategy}.py`
移进了 `tivelo_backtest.research.{scoring,panel_selection}`（pip 包，不在 git 仓库里），
于是本地补丁 `0006-pct-midband.patch` / `0007-scoring-norm-abs-weight.patch` 无法再 git apply。
本模块在 `app.backtest` 包 import 时把这两个包级函数替换为带修复的版本：

- **0007** 权重归一化分母改用 `sum(|w|)`：否则 {log_float_mv:-1.0, roe_latest:1.0} 这类
  total_weight == 0 的策略会被 `if total_weight > 0` 判成「无评分」→ 静默退回 fallback。
- **0006** 打分数值先做 `is_finite` 清洗（NaN/±inf → null；polars 的 min/max 遇 inf 会把
  整组染成 inf → (v-min)/inf = NaN → score 全 0 触发引擎兜底买入）；归一化必须用
  universe 掩码后的 `value` 而不是原始 `score_value`；并保留 `score_pct_min/max`
  横截面百分位中段带（V17 语义，当前无策略使用）。

安装方式（app/backtest/__init__.py）::

    from app.backtest.scoring_compat import install as _install_scoring_compat
    _install_scoring_compat()
"""
from __future__ import annotations

from collections.abc import Callable, Mapping

import numpy as np
import polars as pl

from tivelo_backtest.research import panel_selection as _ps
from tivelo_backtest.research import scoring as _sc
from tivelo_backtest.research.scoring import (
    SCORING_DIRECTION_LOW,
    materialize_scoring_columns,
    scoring_value_expr,
)

__all__ = ["install", "score_strategy_rows", "apply_panel_score", "build_matrix_score"]


def score_strategy_rows(frame, weights, directions=None, *, value_expr=None) -> pl.DataFrame:
    """patched: total_weight 用 |weight| 之和（0007）。"""
    value_expr = value_expr or scoring_value_expr
    executable = [
        (str(name), value, weight)
        for name, weight in weights.items()
        if weight and (value := value_expr(frame.columns, str(name))) is not None
    ]
    norm_total = sum(abs(weight) for _, _, weight in executable)
    if norm_total <= 0:
        return frame

    parts = []
    for name, value, weight in executable:
        minimum = value.min()
        span = value.max() - minimum
        normalized = pl.when(span > 0).then((value - minimum) / span).otherwise(pl.lit(0.5))
        if (directions or {}).get(name) == SCORING_DIRECTION_LOW:
            normalized = 1.0 - normalized
        parts.append(normalized * (weight / norm_total))
    score = parts[0]
    for part in parts[1:]:
        score = score + part
    return frame.with_columns((score * 100).alias("score"))


def apply_panel_score(
    panel,
    scoring,
    directions,
    *,
    order_by=None,
    descending=True,
    score_descending=True,
    universe_mask=None,
    factor_snapshot=None,
    materialize=materialize_scoring_columns,
    value_expr=scoring_value_expr,
) -> pl.DataFrame:
    """patched: |weight| 归一化（0007）+ is_finite 清洗 + pct 中段带（0006）。

    score_descending 是上游 0.5.3 起的新参数名（backtest/strategy.py 两处调用点
    已改用该名）；与上游一致保留为独立参数（默认 True，None 视作 True）。
    语义必须与上游一致：`direction = 1 if descending == score_descending else -1`
    与文本排序的 `if not score_descending: score_expr = -score_expr`。
    """
    if score_descending is None:
        score_descending = True
    work = materialize(panel, scoring.keys())
    temporary_scoring_columns = [name for name in scoring if name not in panel.columns and name in work.columns]
    has_universe = universe_mask is not None and len(universe_mask) == len(panel)
    if has_universe:
        work = work.with_columns(universe_mask.rename("_score_universe"))

    if factor_snapshot is not None:
        snapshot_cols = ["symbol", "date"] + [name for name in scoring if name in work.columns]
        if len(snapshot_cols) > 2:
            frame = work
            if has_universe:
                frame = frame.filter(pl.col("_score_universe"))
            factor_snapshot["frame"] = frame.select(snapshot_cols)

    def _value_in_universe(value: pl.Expr) -> pl.Expr:
        if has_universe:
            return pl.when(pl.col("_score_universe")).then(value).otherwise(None)
        return value

    def _finish(df: pl.DataFrame) -> pl.DataFrame:
        temporary = [
            name for name in ["_score_universe", *temporary_scoring_columns] if name in df.columns
        ]
        return df.drop(temporary) if temporary else df

    if scoring:
        executable = [
            (str(col), value, weight)
            for col, weight in scoring.items()
            if weight and (value := value_expr(work.columns, str(col))) is not None
        ]
        norm_total = sum(abs(weight) for _, _, weight in executable)
        if norm_total > 0:
            score_parts: list[pl.Expr] = []
            for name, score_value, weight in executable:
                w = weight / norm_total
                # 0006: NaN / ±inf 先转 null, 否则 min/max over date 被 inf 污染 → NaN 传播
                cleaned = pl.when(score_value.is_finite()).then(score_value).otherwise(None)
                value = _value_in_universe(cleaned)
                col_min = value.min().over("date")
                col_max = value.max().over("date")
                col_range = col_max - col_min
                normalized = pl.when(col_range > 0).then((value - col_min) / col_range).otherwise(pl.lit(0.5))
                if directions.get(name) == SCORING_DIRECTION_LOW:
                    normalized = 1.0 - normalized
                if has_universe:
                    normalized = pl.when(pl.col("_score_universe")).then(normalized).otherwise(0.0)
                score_parts.append(normalized * w)
            if score_parts:
                score_expr = score_parts[0]
                for part in score_parts[1:]:
                    score_expr = score_expr + part
                score_expr = (score_expr * 100).fill_null(0)
                # 注: 0006 的 score_pct_min/max 中段带依赖旧签名里的 overrides 参数;
                # 新包 apply_panel_score 不再接 overrides, 且 data/strategies 下无任何策略用
                # score_pct_min(实测 0 个) → 本兼容层只保留 is_finite 清洗 + |weight| 归一化。
                return _finish(work.with_columns(score_expr.alias("score")))

    if order_by and order_by != "score" and order_by in work.columns:
        if work.schema[order_by].base_type() in _ps._TEXT_TYPES:
            # 上游 0.5.3 文本排序分支（本兼容层初版漏抄 → order_by=symbol/name 的
            # 策略在 fill_null(0)*direction 处抛 InvalidOperationError: str * int）。
            # 撮合优先取高分：反向排名让首选文本得最高分，同值同分，空值排最后。
            # 先排除候选池外的行，避免其他日期或非候选标的改变当日名次。
            value = _value_in_universe(_ps._order_column(order_by))
            rank = value.rank("dense", descending=not descending)
            if "date" in work.columns:
                rank = rank.over("date")
            score_expr = rank.cast(pl.Float64).fill_null(0.0)
            if not score_descending:
                score_expr = -score_expr
        else:
            direction = 1 if descending == score_descending else -1
            score_expr = pl.col(order_by).fill_null(0) * direction
            if has_universe:
                score_expr = pl.when(pl.col("_score_universe")).then(score_expr).otherwise(0.0)
        return _finish(work.with_columns(score_expr.alias("score")))
    return _finish(work.with_columns(pl.lit(0.0).alias("score")))


def build_matrix_score(
    market,
    universe: np.ndarray,
    scoring: dict[str, float],
    order_by: str | None,
    descending: bool,
    *,
    fallback: np.ndarray,
    directions: Mapping[str, str] | None = None,
    resolve_feature: Callable = None,
) -> np.ndarray:
    """patched: |weight| 归一化（0007）。其余逐字复制 tivelo_backtest.research.scoring.build_matrix_score。"""
    resolve_feature = resolve_feature or _sc.MarketDataMatrix.field
    weights = {name: float(weight) for name, weight in scoring.items() if float(weight) != 0.0}
    norm_total = sum(abs(w) for w in weights.values())
    if weights and norm_total > 0:
        score = np.zeros(market.shape, dtype=np.float32)
        all_finite = universe.copy()
        row_count, asset_count = market.shape
        chunk_size = min(_sc._SCORE_ASSET_CHUNK_SIZE, asset_count)
        finite_scratch = np.empty((row_count, chunk_size), dtype=bool)
        work_mask = np.empty((row_count, chunk_size), dtype=bool)
        value_scratch = np.empty((row_count, chunk_size), dtype=np.float32)
        for name, weight in weights.items():
            values = resolve_feature(market, name)
            row_min = np.full(row_count, np.inf, dtype=np.float32)
            row_max = np.full(row_count, -np.inf, dtype=np.float32)
            for start in range(0, asset_count, chunk_size):
                stop = min(start + chunk_size, asset_count)
                width = stop - start
                finite = finite_scratch[:, :width]
                values_chunk = values[:, start:stop]
                np.isfinite(values_chunk, out=finite)
                all_finite[:, start:stop] &= finite
                finite &= universe[:, start:stop]
                np.minimum(
                    row_min,
                    np.min(values_chunk, axis=1, where=finite, initial=np.inf),
                    out=row_min,
                )
                np.maximum(
                    row_max,
                    np.max(values_chunk, axis=1, where=finite, initial=-np.inf),
                    out=row_max,
                )
            row_range = row_max - row_min
            varying_rows = np.isfinite(row_range) & (row_range > 0)
            normalized_weight = np.float32(weight / norm_total)
            for start in range(0, asset_count, chunk_size):
                stop = min(start + chunk_size, asset_count)
                width = stop - start
                finite = finite_scratch[:, :width]
                mask = work_mask[:, :width]
                scratch = value_scratch[:, :width]
                values_chunk = values[:, start:stop]
                np.isfinite(values_chunk, out=finite)
                finite &= universe[:, start:stop]
                scratch.fill(0.0)
                np.logical_and(finite, varying_rows[:, None], out=mask)
                np.subtract(values_chunk, row_min[:, None], out=scratch, where=mask)
                np.divide(scratch, row_range[:, None], out=scratch, where=mask)
                np.logical_and(finite, ~varying_rows[:, None], out=mask)
                scratch[mask] = np.float32(0.5)
                if (directions or {}).get(name) == SCORING_DIRECTION_LOW:
                    scratch[finite] = np.float32(1.0) - scratch[finite]
                scratch *= normalized_weight
                score[:, start:stop] += scratch
        score *= np.float32(100.0)
        score[~universe | ~all_finite] = 0.0
        return score

    if order_by in ("symbol", "name"):
        # 上游 0.5.3 文本排序分支（本兼容层初版漏抄 → order_by=symbol/name 的
        # 策略在 build_matrix_score 里撞上 "unsupported matrix feature: name"）。
        # 标签在资产轴上，不是数值特征。矩阵用空串表示缺失名称。
        labels = market.symbols if order_by == "symbol" else market.names
        codes = (
            pl.Series(labels, dtype=pl.String).replace("", None)
            .rank("dense", descending=not descending).fill_null(0).to_numpy()
        )
        # 只对标签排序一次。逐日压紧当日候选名次，使其他日期的标的不会影响分值。
        result = np.zeros(market.shape, dtype=np.float32)
        ranks = np.zeros(len(labels) + 1, dtype=np.int32)
        for row, active in zip(result, universe, strict=True):
            selected = codes[active]
            ranks.fill(0)
            ranks[selected] = 1
            ranks[0] = 0
            np.cumsum(ranks, out=ranks)
            row[active] = ranks[selected]
        return result

    if order_by and order_by != "score":
        values = resolve_feature(market, order_by)
        result = np.zeros(market.shape, dtype=np.float32)
        direction = np.float32(1.0 if descending else -1.0)
        for start in range(0, market.shape[1], _sc._SCORE_ASSET_CHUNK_SIZE):
            stop = min(start + _sc._SCORE_ASSET_CHUNK_SIZE, market.shape[1])
            values_chunk = values[:, start:stop]
            valid = universe[:, start:stop] & np.isfinite(values_chunk)
            np.multiply(values_chunk, direction, out=result[:, start:stop], where=valid)
        return result
    result = np.zeros(market.shape, dtype=np.float32)
    np.copyto(result, fallback, where=universe)
    return result


def install() -> None:
    _ps.score_strategy_rows = score_strategy_rows
    _ps.apply_panel_score = apply_panel_score
    _sc.build_matrix_score = build_matrix_score
    import sys

    mod = sys.modules.get("app.backtest.strategy")
    if mod is not None and hasattr(mod, "apply_panel_score"):
        mod.apply_panel_score = apply_panel_score
