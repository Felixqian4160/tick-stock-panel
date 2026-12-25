#!/usr/bin/env python3
"""w60 面板 → 滚动 IC 选因子 → **每个交易日** composite score。

关键: TSP 策略是事件驱动补仓（有股票到期卖出就补新的），不是只在调仓日买入。
因此 ext 表必须覆盖每个交易日，否则非调仓日的买入会落到默认分 ——
实测 647 笔成交中 603 笔(93%)发生在无 score 的日期，等于随机选股。

合同（严格因果）:
  - 调仓日 r: 取 IC 矩阵 [r-L, r) 共 L 行（严格不含 r 当日 IC，因为 r 日 IC 需要 r+20 收益）
  - 按 |mean IC| 降序取 top-K 因子，权重 = |mean IC| / sum(|mean IC|)  （ICW）
  - 非调仓日 t: 沿用"最近一次 ≤ t 的调仓期"的因子集合与权重（不偷看未来）
  - 每个交易日: 对入选因子做截面百分位 rank（rank/count），按权重加权平均 = score

用户要求: 不预先筛因子，全部 433 个因子都参与滚动 IC 排序（投票本身即筛选）。

环境变量: TOP_K=25  IC_L=60  OFFSET=0  OUT=<parquet路径>
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path(__file__).resolve().parents[1]
PANEL = PROJ / "data" / "research" / "window_panels_20261215" / "panel_w60"
IC_PATH = PROJ / "data" / "research" / "window_panels_20261215" / "ic_matrix_w60_433.parquet"
RES = PROJ / "data" / "research" / "window_panels_20261215"

TOP_K = int(os.environ.get("TOP_K", "25"))
IC_L = int(os.environ.get("IC_L", "60"))
OFFSET = int(os.environ.get("OFFSET", "0"))
REBAL = 20
OUT = Path(os.environ.get("OUT", str(RES / f"score_w60_daily_K{TOP_K}_L{IC_L}_o{OFFSET}.parquet")))


def log(m: str) -> None:
    print(m, flush=True)


def main() -> int:
    ic = pl.read_parquet(IC_PATH).sort("date")
    facs = [c for c in ic.columns if c != "date"]
    ic_dates = ic["date"].cast(pl.Utf8).to_list()
    ic_np = ic.select(facs).to_numpy().astype(np.float64)
    log(f"IC 矩阵 {ic_np.shape}, 因子 {len(facs)}, {ic_dates[0]}..{ic_dates[-1]}")

    # 调仓日 + 每期选中因子与权重（严格无未来）
    # 因果约束: IC_d = corr(因子_d, close_{d+20}/close_d - 1)，第 d 行 IC 要到 d+20 才可知。
    # 决策日 r 最多只能用到 r-LAG 行（LAG = FWD+1 = 21），否则前视 20 个交易日。
    LAG = 21
    rebal_rows = list(range(IC_L + OFFSET + LAG, len(ic_dates), REBAL))
    schedule: dict[str, tuple[list[str], np.ndarray]] = {}
    for r in rebal_rows:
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
        # 权重带符号: 负 IC 因子必须反向打分(低值=优先买入), 用 |IC| 加权会把方向弄反
        w_signed = mean_ic[top]
        denom = np.abs(w_signed).sum()
        if denom <= 0:
            continue
        schedule[ic_dates[r]] = ([facs[i] for i in top], w_signed / denom)
    log(f"K={TOP_K} L={IC_L} offset={OFFSET} → 调仓期 {len(schedule)} 期")

    sched_dates = sorted(schedule)
    last_pick: tuple[list[str], np.ndarray] | None = None
    si_global = 0
    out_frames = []

    for year in range(2019, 2027):
        p = PANEL / f"{year}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", *facs])
        df = df.with_columns(pl.col("date").cast(pl.Utf8))
        all_dates = sorted(df["date"].unique().to_list())

        # 每个交易日 → 生效的调仓期（最后一个 ≤ t 的）
        assignments: list[tuple[str, list[str], np.ndarray]] = []
        si = si_global
        for d in all_dates:
            while si < len(sched_dates) and sched_dates[si] <= d:
                last_pick = schedule[sched_dates[si]]
                si += 1
            if last_pick is None:
                continue                      # 暖机未完成，不出信号
            assignments.append((d, last_pick[0], last_pick[1]))
        si_global = si
        if not assignments:
            log(f"  [{year}] 暖机未完成, 跳过")
            continue

        need = sorted({f for _, fs, _ in assignments for f in fs})
        ranked = df.select(["symbol", "date", *need]).with_columns([
            (pl.col(c).rank().over("date") / pl.col(c).count().over("date")).alias(c)
            for c in need
        ])

        rows = []
        for d, fs, w in assignments:
            sub = ranked.filter(pl.col("date") == d).select(["symbol", *fs])
            if sub.height == 0:
                continue
            mat = sub.select(fs).to_numpy().astype(np.float64)
            ww = np.array([w[fs.index(f)] for f in fs])
            mat = np.where(np.isfinite(mat), mat, 0.5)   # 缺失用中位数, 不丢股票
            rows.append(pl.DataFrame({
                "date": [d] * sub.height,
                "symbol": sub["symbol"],
                "score": mat @ ww,
            }))
        if rows:
            out_frames.append(pl.concat(rows))
        log(f"  [{year}] {len(rows)} 个交易日 / {sum(len(r) for r in rows):,} 行 / 因子并集 {len(need)}")

    score = pl.concat(out_frames).sort(["date", "symbol"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    score.write_parquet(OUT)
    log(f"\nscore: {score.height:,} 行 / {score['date'].n_unique()} 个交易日 -> {OUT}")
    log(f"单日股票数 中位={int(score.group_by('date').len()['len'].median())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
