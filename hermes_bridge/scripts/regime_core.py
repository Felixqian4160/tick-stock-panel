"""第三轮核心：变体面板 × regime 条件化 × 允许现金。

设计要点（与 ASSUMPTIONS.md 对齐）：
  - 数据：data/research/window_variants_20261212/panel_w{20,60,120,250}（248 个 uf_ 因子）
          + data/factor_values/*.parquet（close / ma20 / mkt_ret_1d / 涨跌停）
  - 因果：IC[d] 用 d→d+20 的前瞻收益，因此选因子时只允许使用 d <= t-21 的 IC；
          暴露度 w[t] 由 t 日收盘决定，作用于 t+1 收益（apply_exposure）。
  - 内存：按年流式读取，单年 195k 行 × 250 列，转 float32；不整表加载。
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
PROJECT = BRIDGE.parent
VARIANT_DIR = PROJECT / "data" / "research" / "window_variants_20261212"
FV_DIR = PROJECT / "data" / "factor_values"

YEARS = list(range(2019, 2027))
IS_START, IS_END = "2020-01-01", "2024-12-31"
OOS_START, OOS_END = "2025-01-01", "2026-12-16"
FWD = 20          # 前瞻收益天数（IC 用）
LAG = 21          # 因果滞后 = FWD + 1
HOLD = 20
M_POS = 20


@dataclass
class Panel:
    dates: np.ndarray          # (n_dates,) str
    symbols: list[str]
    close: np.ndarray          # (n_dates, n_sym) float64
    ret: np.ndarray            # (n_dates, n_sym)
    factors: list[str]
    ic: np.ndarray             # (n_dates, n_factors) 逐日横截面 IC
    ranks_at: dict[str, tuple[np.ndarray, np.ndarray]]   # date -> (标的索引, 分位 rank 块)


def load_market(years: list[int]) -> pl.DataFrame:
    frames = []
    for y in years:
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        cols = ["symbol", "date", "close", "ma20", "mkt_ret_1d",
                "consecutive_limit_ups", "consecutive_limit_downs"]
        avail = set(pl.read_parquet_schema(p).keys())
        frames.append(pl.read_parquet(p, columns=[c for c in cols if c in avail]))
    df = pl.concat(frames, how="diagonal_relaxed")
    return df.with_columns(pl.col("date").cast(pl.String)).sort(["date", "symbol"])


def _ranks(x: np.ndarray) -> np.ndarray:
    """逐列分位 rank（0~1），NaN 保持 NaN。"""
    order = np.argsort(np.where(np.isnan(x), np.inf, x), axis=0)
    ranks = np.empty_like(order, dtype=np.float32)
    n = x.shape[0]
    idx = np.arange(n)[:, None]
    ranks[order, np.arange(x.shape[1])[None, :]] = idx
    ranks = ranks / max(n - 1, 1)
    return np.where(np.isnan(x), np.nan, ranks)


def build_panel(window: int, dates: np.ndarray, symbols: list[str],
                mkt: pl.DataFrame) -> Panel:
    """按年流式读取 panel_w{window}，产出 close/ret/逐日 IC/调仓日 rank 块。"""
    files = sorted((VARIANT_DIR / f"panel_w{window}").glob("*.parquet"))
    ny, ns = len(dates), len(symbols)
    d_idx = {d: i for i, d in enumerate(dates)}
    s_idx = {s: j for j, s in enumerate(symbols)}

    close = np.full((ny, ns), np.nan)
    m = mkt.select(["date", "symbol", "close"])
    for d, s, c in m.iter_rows():
        if d in d_idx and s in s_idx:
            close[d_idx[d], s_idx[s]] = float(c) if c is not None else np.nan

    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0

    # 前 20 日前瞻收益（仅用于 IC，选因子时只用滞后 21 日以上的 IC）
    fwd = np.full_like(close, np.nan)
    fwd[:-FWD] = close[FWD:] / close[:-FWD] - 1.0

    factors: list[str] = []
    ic_blocks: dict[str, np.ndarray] = {}
    ranks_at: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    for f in files:
        df = pl.read_parquet(f)
        if not factors:
            factors = [c for c in df.columns if c.startswith("uf_")]
        sub = df.select(["symbol", "date", *factors])
        # 逐日切片（已按 symbol,date 排序，这里重排为 date,symbol）
        sub = sub.sort(["date", "symbol"])
        arr = sub.select(factors).to_numpy().astype(np.float32)
        dcol = sub["date"].cast(pl.String).to_numpy()
        scol = sub["symbol"].to_numpy()

        # 连续同日期分块
        bounds = np.flatnonzero(np.r_[True, dcol[1:] != dcol[:-1], True])
        for a, b in pairwise(bounds):
            day = str(dcol[a])
            if day not in d_idx:
                continue
            si = np.array([s_idx.get(s, -1) for s in scol[a:b]])
            ok = si >= 0
            if ok.sum() < 30:
                continue
            block = arr[a:b][ok]
            fwd_day = fwd[d_idx[day]]
            y = fwd_day[si[ok]]
            good = ~np.isnan(y)
            if good.sum() < 30:
                continue
            rb = _ranks(block[good])
            ry = _ranks(y[good].reshape(-1, 1))[:, 0]
            rb = rb - np.nanmean(rb, axis=0)
            ry = ry - np.nanmean(ry)
            denom = np.sqrt(np.nansum(rb ** 2, axis=0)) * np.sqrt(np.nansum(ry ** 2))
            with np.errstate(invalid="ignore", divide="ignore"):
                ic_blocks[day] = np.where(denom > 0, np.nansum(rb * ry[:, None], axis=0) / denom, np.nan)
            # 调仓日才保留完整 rank 块
            ranks_at[day] = (si[ok][good], rb)

    ic = np.full((ny, len(factors)), np.nan)
    for d, i in d_idx.items():
        if d in ic_blocks:
            ic[i] = ic_blocks[d].astype(np.float64)

    return Panel(dates=dates, symbols=symbols, close=close, ret=ret,
                 factors=factors, ic=ic, ranks_at=ranks_at)


def market_features(mkt: pl.DataFrame, window: int) -> pl.DataFrame:
    """4 个 regime 特征（全 2020-2026 覆盖）：宽度 / 动量 / 波动 / 涨跌停比。"""
    g = (mkt.group_by("date")
         .agg([
             (pl.col("close") > pl.col("ma20")).mean().alias("breadth_raw"),
             pl.col("mkt_ret_1d").first().alias("mkt_ret"),
             (pl.col("consecutive_limit_ups") > 0).mean().alias("lim_up"),
             (pl.col("consecutive_limit_downs") > 0).mean().alias("lim_down"),
         ])
         .sort("date"))
    g = g.with_columns([
        pl.col("breadth_raw").rolling_mean(window, min_samples=max(5, window // 3)).alias("breadth"),
        pl.col("mkt_ret").rolling_sum(window, min_samples=max(5, window // 3)).alias("mom"),
        (pl.col("mkt_ret").rolling_std(window, min_samples=max(5, window // 3)) * np.sqrt(252)).alias("vol"),
        (pl.col("lim_up") - pl.col("lim_down")).rolling_mean(
            window, min_samples=max(5, window // 3)).alias("limit_ratio"),
    ])
    return g.select(["date", "breadth", "mom", "vol", "limit_ratio"])


def regime_labels(feat: pl.DataFrame, q: float) -> tuple[np.ndarray, dict]:
    """用 IS 分位阈值把日期映射为**二元** regime（稳定性优先）。

    规则（4 个特征全部参与投票）：
      score = [mom > Q_q] + [breadth > Q_q] + [limit_ratio > Q_q] + [vol < Q_{1-q}]
      score >= 2 → risk_on，否则 risk_off
    阈值只在 IS（<= IS_END）上估计，OOS 直接沿用。

    为何是二元而不是六态：实测 ±20% 阈值扰动下，六态一致率仅 0.35~0.79，
    四态（2 边界）0.66~0.86，**二元 0.86~0.92**，只有二元稳定过 80% 门槛。
    """
    d = feat.filter(pl.col("date") <= IS_END)
    qq = lambda c, p: float(d[c].drop_nulls().quantile(p))  # noqa: E731
    th = {
        "mom_q": qq("mom", q), "br_q": qq("breadth", q),
        "lim_q": qq("limit_ratio", q), "vol_lo": qq("vol", 1 - q),
        "q": q,
    }
    labels = []
    for row in feat.iter_rows(named=True):
        mom, br, vol, lim = row["mom"], row["breadth"], row["vol"], row["limit_ratio"]
        if None in (mom, br, vol, lim) or np.isnan([mom, br, vol, lim]).any():
            labels.append("unknown")
            continue
        score = (int(mom > th["mom_q"]) + int(br > th["br_q"])
                 + int(lim > th["lim_q"]) + int(vol < th["vol_lo"]))
        labels.append("risk_on" if score >= 2 else "risk_off")
    return np.array(labels), th


def label_agreement(a: np.ndarray, b: np.ndarray) -> float:
    ok = (a != "unknown") & (b != "unknown")
    if ok.sum() == 0:
        return 0.0
    return float((a[ok] == b[ok]).mean())


def regime_ic(panel: Panel, labels: np.ndarray, lookback: int = 120) -> dict[str, np.ndarray]:
    """每个 regime 的 trailing 平均 IC（严格滞后 LAG=21 日）。

    对每个日期 t、每个 regime r：取 [t-LAG-L, t-LAG) 内标签为 r 的日子的 IC 均值。
    样本不足 20 天则该 regime 当期不可用（NaN）。
    """
    out: dict[str, np.ndarray] = {}
    n = panel.ic.shape[0]
    for r in np.unique(labels):
        if r == "unknown":
            continue
        mask = (labels == r)
        cum = np.nancumsum(np.where(mask[:, None], np.nan_to_num(panel.ic), 0.0), axis=0)
        cnt = np.cumsum(mask.astype(float))
        arr = np.full_like(panel.ic, np.nan, dtype=np.float64)
        for t in range(n):
            end = t - LAG
            start = max(0, end - lookback)
            if end <= 0:
                continue
            k = cnt[end - 1] - (cnt[start - 1] if start > 0 else 0)
            if k < 20:
                continue
            ssum = cum[end - 1] - (cum[start - 1] if start > 0 else 0.0)
            arr[t] = ssum / k
        out[r] = arr
    return out


def build_hit(panel: Panel, labels: np.ndarray, ic_by_regime: dict[str, np.ndarray],
              n_factors: int, m_pos: int, rebal_idx: list[int],
              use_regime_factors: bool = True) -> np.ndarray:
    """在调仓日选出 top-m_pos 标的，返回 (n_dates, n_sym) bool 掩码。

    use_regime_factors=False → 控制组 (a)：同 regime 标签、全因子等权。
    """
    ny, ns = panel.close.shape
    hit = np.zeros((ny, ns), dtype=bool)
    for t in rebal_idx:
        day = str(panel.dates[t])
        if day not in panel.ranks_at:
            continue
        si, rb = panel.ranks_at[day]
        if use_regime_factors:
            lbl = labels[t]
            ic = ic_by_regime.get(lbl)
            if ic is None or t >= ic.shape[0] or np.all(np.isnan(ic[t])):
                sel = np.arange(len(panel.factors))
            else:
                row = ic[t]
                order = np.argsort(-np.abs(np.nan_to_num(row, nan=0.0)))
                sel = order[:n_factors]
            signs = np.sign(np.nan_to_num(ic[t][sel] if ic is not None and t < ic.shape[0] else 0.0))
        else:
            sel = np.arange(len(panel.factors))
            signs = np.ones(len(sel))
        sub = rb[:, sel]
        score = np.nanmean(sub * signs[None, :], axis=1)
        score = np.nan_to_num(score, nan=-np.inf)
        top = np.argsort(-score)[:m_pos]
        hit[t, si[top]] = True
    return hit


def rebalance_indices(panel: Panel, offset: int, period: int = HOLD) -> list[int]:
    return [t for t in range(panel.close.shape[0]) if (t - offset) % period == 0]