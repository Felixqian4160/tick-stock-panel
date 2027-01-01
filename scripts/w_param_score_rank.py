#!/usr/bin/env python3
"""任意 W 面板 → 滚动 IC 选因子 → 每日 score + **rank** 双列。

本脚本只生成**输入数据**（score/rank），选股与业绩由 TSP 引擎执行。

rank 的用途：喂给 TSP 自定义信号做「跌出排名即卖出」的退出条件。
因此 rank 必须尽量贴近 TSP 的候选池口径，故先按 TSP basic_filter 近似过滤：
  close ∈ [3, 300]、amount ≥ 0.5e8、每只股票前 30 个交易日视为次新剔除。
（ST 无法离线复现，已知偏差，见报告限制章节。）

合同（严格因果）:
  - 调仓日 r: 取 IC 矩阵 [r-L, r) 共 L 行（不含 r 当日 IC，因为 r 日 IC 需 r+20 收益）
  - 按 |mean IC| 降序取 top-K 因子，权重 = signed IC / sum(|IC|)
  - 非调仓日 t: 沿用最近一次 ≤ t 的调仓期因子集与权重
  - 每个交易日: 入选因子截面百分位 rank 加权平均 = score；同日 score 降序 = rank

环境变量:
  W=60  TOP_K=15  IC_L=10  OFFSET=0  OUT=<parquet路径>
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path(__file__).resolve().parents[1]
RES = PROJ / "data" / "research" / "window_panels_20261215"

W = int(os.environ.get("W", "60"))
PANEL = RES / f"panel_w{W}"
IC_PATH = RES / f"ic_matrix_w{W}_433.parquet"
TOP_K = int(os.environ.get("TOP_K", "25"))
IC_L = int(os.environ.get("IC_L", "60"))
OFFSET = int(os.environ.get("OFFSET", "0"))
REBAL = 20
# score 因果平滑窗口（交易日）。1 = 不平滑。
# 因子集每 REBAL 天换一次，但因子值每天变；日度噪声会让排名高频穿越 M 边界，
# 造成换手爆炸（2026 留存率 78.7% → 中位持仓 4.7 天）。
SCORE_SMOOTH = int(os.environ.get("SCORE_SMOOTH", "1"))
_SMOOTH_TAG = f"_s{SCORE_SMOOTH}" if SCORE_SMOOTH > 1 else ""
OUT = Path(os.environ.get(
    "OUT", str(RES / f"score_w{W}_daily_K{TOP_K}_L{IC_L}_o{OFFSET}{_SMOOTH_TAG}.parquet")))

# TSP basic_filter 近似
PRICE_MIN, PRICE_MAX = 3.0, 300.0
AMOUNT_MIN = 0.5e8
NEW_DAYS = 30


def log(m: str) -> None:
    print(m, flush=True)


def main() -> int:
    if not IC_PATH.exists():
        log(f"缺少 IC 矩阵: {IC_PATH}（需先跑该 W 的 phase1）")
        return 2
    ic = pl.read_parquet(IC_PATH).sort("date")
    facs = [c for c in ic.columns if c != "date"]
    ic_dates = ic["date"].cast(pl.Utf8).to_list()
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    log(f"W={W} IC 矩阵 {ic_np.shape}, 因子 {len(facs)}, {ic_dates[0]}..{ic_dates[-1]}")

    rebal_rows = list(range(IC_L + OFFSET, len(ic_dates), REBAL))
    # 关键因果约束: IC_d = corr(因子_d, close_{d+20}/close_d - 1)，即第 d 行 IC 要到 d+20 才可知。
    # 决策日 r 最多只能用到 r-LAG 行（LAG = FWD+1 = 21），否则前视 20 个交易日。
    LAG = 21
    schedule: dict[str, tuple[list[str], np.ndarray]] = {}
    for r in rebal_rows:
        if r - LAG - IC_L < 0:
            continue
        win = ic_np[r - LAG - IC_L : r - LAG]
        with np.errstate(all="ignore"):
            mean_ic = np.nanmean(win, axis=0)
        valid = np.isfinite(mean_ic)
        if not valid.any():
            continue
        strength = np.where(valid, np.abs(mean_ic), -np.inf)
        top = np.argsort(-strength)[:TOP_K]
        top = top[np.isfinite(strength[top])]
        if len(top) == 0:
            continue
        w_signed = mean_ic[top]
        denom = np.abs(w_signed).sum()
        if denom <= 0:
            continue
        schedule[ic_dates[r]] = ([facs[i] for i in top], w_signed / denom)
    log(f"W={W} K={TOP_K} L={IC_L} offset={OFFSET} → 调仓期 {len(schedule)} 期")

    sched_dates = sorted(schedule)
    last_pick: tuple[list[str], np.ndarray] | None = None
    si_global = 0
    out_frames: list[pl.DataFrame] = []
    bars_seen: dict[str, int] = {}      # 跨年累计：每只股票已出现的 K 线数

    for year in range(2019, 2027):
        p = PANEL / f"{year}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "close", "amount", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8)).sort(["symbol", "date"])
        # 次新计数跨年累计: 本年内的序号 + 往年已见 bar 数
        df = df.with_columns(pl.int_range(pl.len()).over("symbol").alias("_bar_local"))
        if bars_seen:
            df = df.with_columns(
                pl.col("symbol").replace_strict(bars_seen, default=0).alias("_bar_prev"))
            df = df.with_columns((pl.col("_bar_local") + pl.col("_bar_prev")).alias("_bar"))
        else:
            df = df.with_columns(pl.col("_bar_local").alias("_bar"))
        all_dates = sorted(df["date"].unique().to_list())

        assignments: list[tuple[str, list[str], np.ndarray]] = []
        si = si_global
        for d in all_dates:
            while si < len(sched_dates) and sched_dates[si] <= d:
                last_pick = schedule[sched_dates[si]]
                si += 1
            if last_pick is None:
                continue
            assignments.append((d, last_pick[0], last_pick[1]))
        si_global = si
        if not assignments:
            log(f"  [{year}] 暖机未完成, 跳过")
            continue

        need = sorted({f for _, fs, _ in assignments for f in fs})
        ranked = df.select(["symbol", "date", "close", "amount", "_bar", *need]).with_columns([
            (pl.col(c).rank().over("date") / pl.col(c).count().over("date")).alias(c)
            for c in need
        ])

        rows = []
        for d, fs, w in assignments:
            sub = ranked.filter(pl.col("date") == d)
            if sub.height == 0:
                continue
            mat = sub.select(fs).to_numpy().astype(np.float64)
            ww = np.array([w[fs.index(f)] for f in fs])
            mat = np.where(np.isfinite(mat), mat, 0.5)
            # 可交易标记（TSP basic_filter 近似）
            tradeable = (
                (sub["close"] >= PRICE_MIN) & (sub["close"] <= PRICE_MAX)
                & (sub["amount"] >= AMOUNT_MIN) & (sub["_bar"] >= NEW_DAYS)
            )
            rows.append(pl.DataFrame({
                "date": [d] * sub.height,
                "symbol": sub["symbol"],
                "score": mat @ ww,
                "tradeable": tradeable,
            }))
        if rows:
            y = pl.concat(rows)
            # rank 语义（关键，入场/退出必须同口径）：
            #   score 只给可交易股票 → 入场只在可交易池内选
            #   rank 也在**可交易池内**计算 → 退出阈值 M 与入场 top-M 完全一致
            #   不可交易股票 forward_fill 继承最后已知 rank → 不会因 null 而退出信号失效
            #     （历史 bug: rank=null 导致 001227.SZ 被持有 470 天）
            y = y.with_columns(
                pl.when(pl.col("tradeable")).then(pl.col("score"))
                .otherwise(None).alias("score"))
            # score 平滑：因子集每 REBAL 天换一次，但因子值每天变，日度噪声会稀释信号
            # 并让排名高频穿越 M 边界（2026 留存率仅 78.7% → 中位持仓 4.7 天 → 换手爆炸）。
            # 对 score 做 K 日因果移动平均后再排名。K=1 表示不平滑。
            if SCORE_SMOOTH > 1:
                y = y.sort(["symbol", "date"]).with_columns(
                    pl.col("score").forward_fill().over("symbol").alias("_sf"))
                y = y.with_columns(
                    pl.col("_sf").rolling_mean(SCORE_SMOOTH, min_samples=1).over("symbol").alias("_sm"))
                y = y.with_columns(
                    pl.when(pl.col("score").is_not_null()).then(pl.col("_sm"))
                    .otherwise(None).alias("score"))
                y = y.drop(["_sf", "_sm"])
            y = y.with_columns(
                pl.col("score").rank("ordinal", descending=True).over("date").cast(pl.Float64).alias("rank"))
            # 注意：forward_fill 必须在**全历史**上做一次（见下方 concat 之后），
            # 放在按年循环里会导致每年年初 rank 重置为 null，持仓股跨年丢失 rank。
            y = y.drop(["tradeable"])
            out_frames.append(y)
        # 累计本年 bar 数，供下一年次新判定
        per_sym = df.group_by("symbol").agg(pl.col("_bar").max().alias("_n"))
        for r in per_sym.iter_rows(named=True):
            bars_seen[r["symbol"]] = int(r["_n"]) + 1
        log(f"  [{year}] {len(rows)} 日 / {sum(len(r) for r in rows):,} 行 / 因子并集 {len(need)}")

    out = pl.concat(out_frames).sort(["date", "symbol"])
    # 全局 forward_fill：不可交易股票继承最后一次可交易时的 rank（跨年不重置）。
    # 这是修复「rank 为 null → 退出信号永不触发」的关键一步。
    out = out.sort(["symbol", "date"]).with_columns(
        pl.col("rank").forward_fill().over("symbol")).sort(["date", "symbol"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.write_parquet(OUT)
    log(f"\nW={W} score+rank: {out.height:,} 行 / {out['date'].n_unique()} 日 -> {OUT}")
    log(f"单日股票数 中位={int(out.group_by('date').len()['len'].median())}")
    log(f"rank 空值 {out['rank'].null_count():,}（应为从未可交易的股票）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
