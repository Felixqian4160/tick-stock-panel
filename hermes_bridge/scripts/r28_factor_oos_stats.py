#!/usr/bin/env python
# ruff: noqa: RUF005
"""A4：为每个因子计算分段 IC / 多空 / 换手统计，产出 out/factor_oos_stats.parquet。

设计要点（为什么这么写）
------------------------
1. **口径写死可复现**：20 日前瞻 RankIC；采样步长 10 个交易日；宇宙 = 面板内
   PIT 宇宙（每日约 800 只）。
2. **不冒充样本外**：2023-2024 在历史上被用于若干轮选参，所以
   `oos_2023_2026` 只能叫「后段窗口」。真正干净的只有 `holdout_2026`。
3. **向量化**：把一批因子 pivot 成 (日期 × 标的) 矩阵，一次算完所有日期，
   避免逐日 filter（逐日扫描会让 546 个因子跑成小时级）。
4. 前瞻收益矩阵每个窗口只算一次，所有因子共用。

输出列
------
factor, window, n_dates, ic_mean, ic_std, ic_ir, ic_pos, ls_mean, ls_t,
turnover_proxy, cover_rate
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
FV = PROJECT / "data" / "factor_values"
OUT = HERE / "out"

STEP = 10          # 采样步长（交易日）
FWD = 20           # 前瞻期（交易日）
BATCH = 40         # 每批因子列数（控制内存）
MIN_STOCKS = 30    # 单日最少标的数

WINDOWS = {
    "is_2019_2022": ("2019-01-01", "2022-12-31"),
    "oos_2023_2026": ("2023-01-01", "2026-12-31"),
    "holdout_2026": ("2026-01-01", "2026-12-31"),
}

ID_COLS = {"symbol", "date", "mkt_ret_1d"}
SKIPPED: dict[str, dict[str, list[str]]] = {}


def years() -> list[int]:
    return sorted(int(p.stem) for p in FV.glob("*.parquet"))


def factor_columns(year: int) -> list[str]:
    return [c for c in pl.scan_parquet(FV / f"{year}.parquet").collect_schema().names()
            if c not in ID_COLS]


def build_fwd() -> pl.DataFrame:
    """[symbol,date,fwd20]：每 symbol 的前瞻 20 日收益（用全历史，避免边界截断）。"""
    frames = [
        pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date", "close"]) for y in years()
    ]
    px = pl.concat(frames).sort(["symbol", "date"])
    return px.with_columns(
        (pl.col("close").shift(-FWD).over("symbol") / pl.col("close") - 1).alias("fwd20")
    ).select(["symbol", "date", "fwd20"])


def to_matrix(df: pl.DataFrame, value: str, dates: list, symbols: list) -> np.ndarray:
    """pivot 成 (len(dates), len(symbols))，缺日期/缺标的为 NaN。

    必须按日期**索引对齐**，不能依赖行顺序：某因子在某采样日全空时该行会
    从 pivot 结果里消失，若直接按位置对齐就会让后面所有行错位，IC 静默算错。
    """
    if df.height == 0:
        return np.full((len(dates), len(symbols)), np.nan)
    m = (
        df.select(["date", "symbol", value])
        .pivot(on="symbol", index="date", values=value, aggregate_function="first")
        .sort("date")
    )
    have = [c for c in m.columns if c != "date"]
    arr = m.select(have).to_numpy().astype("float64")
    dd = m["date"].to_list()

    row_index = {d: i for i, d in enumerate(dates)}
    ri = [row_index[d] for d in dd if d in row_index]
    keep_rows = [i for i, d in enumerate(dd) if d in row_index]
    sidx = {s: j for j, s in enumerate(symbols)}
    keep_cols = [(k, sidx[s]) for k, s in enumerate(have) if s in sidx]

    out = np.full((len(dates), len(symbols)), np.nan)
    if not keep_rows or not keep_cols:
        return out
    r_idx = np.array(ri)
    c_tgt = np.array([c for _, c in keep_cols])
    c_src = np.array([k for k, _ in keep_cols])
    out[np.ix_(r_idx, c_tgt)] = arr[np.ix_(np.array(keep_rows), c_src)]
    return out


def row_rank_pct(m: np.ndarray) -> np.ndarray:
    """逐行横截面百分位秩（1..n 归一化到 (0,1]），NaN 保持 NaN。"""
    n, k = m.shape
    out = np.full((n, k), np.nan)
    for i in range(n):
        row = m[i]
        ok = np.isfinite(row)
        cnt = int(ok.sum())
        if cnt < MIN_STOCKS:
            continue
        r = np.full(k, np.nan)
        order = np.argsort(row[ok], kind="mergesort")
        ranks = np.empty(cnt, dtype="float64")
        ranks[order] = np.arange(1, cnt + 1)
        r[ok] = ranks / cnt
        out[i] = r
    return out


def rowwise_corr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """逐行 Pearson（NaN 成对剔除），返回长度 n。"""
    out = np.full(a.shape[0], np.nan)
    for i in range(a.shape[0]):
        x, y = a[i], b[i]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < MIN_STOCKS:
            continue
        xx, yy = x[ok], y[ok]
        if xx.std() == 0 or yy.std() == 0:
            continue
        out[i] = np.corrcoef(xx, yy)[0, 1]
    return out


def ls_spread(pct: np.ndarray, fwd: np.ndarray) -> np.ndarray:
    """因子值前 10% 与前 10% 的前瞻收益差，逐行。"""
    out = np.full(pct.shape[0], np.nan)
    for i in range(pct.shape[0]):
        p, y = pct[i], fwd[i]
        ok = np.isfinite(p) & np.isfinite(y)
        if ok.sum() < MIN_STOCKS:
            continue
        p, y = p[ok], y[ok]
        top = y[p > 0.9]
        bot = y[p < 0.1]
        if top.size and bot.size:
            out[i] = top.mean() - bot.mean()
    return out


def turnover_proxy(pct: np.ndarray) -> float:
    """1 - 相邻采样日因子秩的截面自相关（只做因子间相对比较）。"""
    vals = []
    for i in range(1, pct.shape[0]):
        a, b = pct[i - 1], pct[i]
        ok = np.isfinite(a) & np.isfinite(b)
        if ok.sum() < MIN_STOCKS:
            continue
        if a[ok].std() == 0 or b[ok].std() == 0:
            continue
        rho = np.corrcoef(a[ok], b[ok])[0, 1]
        if np.isfinite(rho):
            vals.append(1.0 - rho)
    return float(np.mean(vals)) if vals else float("nan")


def summarize(factor: str, window: str, pct: np.ndarray, fwd_rank: np.ndarray,
              fwd: np.ndarray, cover: float) -> dict | None:
    ic = rowwise_corr(pct, fwd_rank)
    ic = ic[np.isfinite(ic)]
    if ic.size < 5:
        return None
    ls = ls_spread(pct, fwd)
    ls = ls[np.isfinite(ls)]
    sd = float(np.std(ic, ddof=1)) if ic.size > 1 else float("nan")
    return {
        "factor": factor,
        "window": window,
        "n_dates": int(ic.size),
        "ic_mean": float(np.mean(ic)),
        "ic_std": sd,
        "ic_ir": float(np.mean(ic) / sd) if sd and np.isfinite(sd) and sd > 0 else float("nan"),
        "ic_pos": float((ic > 0).mean()),
        "ls_mean": float(np.mean(ls)) if ls.size else float("nan"),
        "ls_t": float(np.mean(ls) / (np.std(ls, ddof=1) / np.sqrt(ls.size)))
        if ls.size > 2 and np.std(ls) > 0 else float("nan"),
        "turnover_proxy": turnover_proxy(pct),
        "cover_rate": cover,
    }


def run_window(wname: str, lo: str, hi: str, fwd_df: pl.DataFrame, max_factors: int) -> list[dict]:
    all_dates = fwd_df.select("date").unique().sort("date").to_series().to_list()
    dates = [d for d in all_dates if lo <= str(d) <= hi][::STEP]
    if not dates:
        return []
    print(f"[{wname}] {lo}~{hi} 采样 {len(dates)} 天（步长 {STEP}）")

    ys = sorted({d.year for d in dates})
    cols_all = sorted({c for y in ys for c in factor_columns(y)})
    if max_factors:
        cols_all = cols_all[:max_factors]
    print(f"  因子列 {len(cols_all)} / 年份 {ys}")

    base = fwd_df.filter(pl.col("date").is_in(dates))
    symbols = sorted(base["symbol"].unique().to_list())
    fwd_mat = to_matrix(base, "fwd20", dates, symbols)
    fwd_rank = row_rank_pct(fwd_mat)

    rows: list[dict] = []
    skipped: dict[str, set[str]] = {}
    for i in range(0, len(cols_all), BATCH):
        batch = cols_all[i: i + BATCH]
        frames = []
        for y in ys:
            have = set(factor_columns(y))
            use = [c for c in batch if c in have]
            if not use:
                continue
            frames.append(
                pl.read_parquet(FV / f"{y}.parquet", columns=["symbol", "date"] + use)
                .filter(pl.col("date").is_in(dates))
            )
        if not frames:
            continue
        f = pl.concat(frames, how="diagonal_relaxed")
        for c in batch:
            if c not in f.columns:
                skipped.setdefault(c, set()).add(wname)
                continue
            # 注意：面板里的空值多为 float NaN 而不是 null，
            # `drop_nulls` 不会删掉它们（实测 4 个全 NaN 列因此被误判为有数据）。
            sub = f.select(["symbol", "date", c]).filter(
                pl.col(c).is_not_null() & pl.col(c).is_finite())
            if sub.height == 0:
                skipped.setdefault(c, set()).add(wname)   # 全 NaN 列：显式记进跳过清单
                continue
            mat = to_matrix(sub, c, dates, symbols)
            cover = float(np.isfinite(mat).sum() / max(mat.size, 1))  # NaN 不计入覆盖
            pct = row_rank_pct(mat)
            r = summarize(c, wname, pct, fwd_rank, fwd_mat, cover)
            if r:
                rows.append(r)
            else:
                skipped.setdefault(c, set()).add(wname)
        print(f"  批 {i // BATCH + 1}/{-(-len(cols_all) // BATCH)}: 累计 {len(rows)}")
    if skipped:
        print(f"  跳过 {len(skipped)} 个因子（有效观测不足）: {sorted(skipped)[:6]}")
    SKIPPED[wname] = {k: sorted(v) for k, v in skipped.items()}
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--windows", default=",".join(WINDOWS))
    ap.add_argument("--max-factors", type=int, default=0, help="调试用：只算前 N 个因子")
    args = ap.parse_args()

    fwd_df = build_fwd()
    print(f"前瞻收益帧: {fwd_df.height} 行")

    rows: list[dict] = []
    for wname in args.windows.split(","):
        lo, hi = WINDOWS[wname]
        rows += run_window(wname, lo, hi, fwd_df, args.max_factors)

    if not rows:
        print("没有产出")
        return 1

    df = pl.DataFrame(rows).select([
        "factor", "window", "n_dates", "ic_mean", "ic_std", "ic_ir", "ic_pos",
        "ls_mean", "ls_t", "turnover_proxy", "cover_rate",
    ]).sort(["window", "factor"])

    OUT.mkdir(exist_ok=True)
    path = OUT / "factor_oos_stats.parquet"
    df.write_parquet(path)
    meta = {
        "generated_by": "scripts/r28_factor_oos_stats.py",
        "sampling_step_trading_days": STEP,
        "forward_days": FWD,
        "min_stocks_per_day": MIN_STOCKS,
        "windows": {k: list(v) for k, v in WINDOWS.items()},
        "rows": df.height,
        "factors": int(df["factor"].n_unique()),
        "caveat": ("oos_2023_2026 中 2023-2024 在历史上被用于若干轮选参；"
                   "严格干净的样本外只有 holdout_2026。不得把 oos_2023_2026 称作无偏样本外。"),
        "turnover_proxy_meaning": "1 - 相邻采样日因子秩的截面自相关；仅用于因子间相对比较",
        "universe": "面板内 PIT 宇宙（每日约 800 只），非全市场",
        "ic_definition": "20 日前瞻 RankIC = corr(因子秩, fwd20 秩)，逐日计算后取均值",
        "skipped_no_stats": SKIPPED,
    }
    (OUT / "factor_oos_stats.meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"WROTE {path} ({df.height} 行 / {df['factor'].n_unique()} 因子)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
