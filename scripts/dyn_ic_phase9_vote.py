"""
阶段9: 因子投票选股 (Direction 1)
规则:
  1. 每调仓日 t, 用 trailing L 日 mean IC 选 top-K 有效因子 (同 phase4)
  2. 每个因子在当日做截面 rank, 按 RANK_BAND 取股票:
       front = top 20% (rank >= 0.80)
       mid   = 中段 (0.40 <= rank < 0.60)
       back  = bottom 20% (rank <= 0.20)
  3. 统计每只股票被多少个因子选中 (vote count)
  4. score = vote count (可选 |IC| 加权)
用法:
  L_ONLY=60 TOP_K=25 RANK_BAND=front BAND_FRAC=0.20 python dyn_ic_phase9_vote.py
输出: dyn_ic_vote_L{L}_K{K}_{band}{frac}_score.parquet
"""
import os
import numpy as np
import polars as pl
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
IC_PATH = RES / "ic_matrix_505.parquet"

L = int(os.environ.get("L_ONLY", "60"))
TOP_K = int(os.environ.get("TOP_K", "25"))
REBAL_FREQ = 20
BAND = os.environ.get("RANK_BAND", "front")      # front | mid | back
BAND_FRAC = float(os.environ.get("BAND_FRAC", "0.20"))
START_YEAR, END_YEAR = 2020, 2025


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


# ---------- 1) 读 IC 矩阵 ----------
ic = pl.read_parquet(IC_PATH)
facs = [c for c in ic.columns if c != "date"]
ic_dates = ic.select("date").to_series().cast(pl.Utf8).to_list()
ic_vals = ic.select(facs).to_numpy().astype(float)
log(f"IC 矩阵 {ic.shape}, 因子 {len(facs)}, 日期 {len(ic_dates)}")

# ---------- 2) 读面板 (只读需要的日期段) ----------
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    fp = BASE / f"data/factor_values/{y}.parquet"
    if fp.exists():
        lf = pl.scan_parquet(fp).select(["date", "symbol"] + facs)
        frames.append(lf.collect())
df = pl.concat(frames).with_columns(pl.col("date").cast(pl.Utf8))
panel_dates = sorted(set(df.select("date").to_series().to_list()))
log(f"面板 {df.shape}, 交易日 {len(panel_dates)}")

# ---------- 3) 每调仓日: 选因子 → 每因子取band → 投票 ----------
start_row = L
rebal_rows = list(range(start_row, len(ic_dates), REBAL_FREQ))
log(f"[L={L} K={TOP_K} band={BAND} frac={BAND_FRAC}] 调仓期 {len(rebal_rows)}")

out_frames = []
last_vote = None
for ri, row in enumerate(rebal_rows):
    win = ic_vals[row - L:row]
    with np.errstate(all="ignore"):
        mi = np.nanmean(win, axis=0)
    valid = np.isfinite(mi) & (mi > 0)
    if valid.sum() > 0:
        order = np.argsort(-mi)
        sel = [facs[j] for j in order if valid[j]][:TOP_K]
    else:
        sel = []
    if not sel:
        continue

    next_row = rebal_rows[ri + 1] if ri + 1 < len(rebal_rows) else len(ic_dates)
    span = sorted(set(ic_dates[row:next_row]) & set(panel_dates))
    if not span:
        continue

    sub = df.filter(pl.col("date").is_in(span)).select(["date", "symbol"] + sel)
    # 每个交易日每因子做截面 rank (0..1)
    rank_exprs = [
        ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum()).alias(c)
        for c in sel
    ]
    ranked = sub.with_columns(rank_exprs)

    # 按 band 阈值生成 0/1 命中
    if BAND == "front":
        cond = lambda c: pl.col(c) >= (1.0 - BAND_FRAC)
    elif BAND == "back":
        cond = lambda c: pl.col(c) <= BAND_FRAC
    else:  # mid
        lo = 0.5 - BAND_FRAC / 2
        hi = 0.5 + BAND_FRAC / 2
        cond = lambda c: (pl.col(c) >= lo) & (pl.col(c) < hi)

    hit_exprs = [cond(c).cast(pl.Int32).alias(f"_h{i}") for i, c in enumerate(sel)]
    voted = ranked.with_columns(hit_exprs).with_columns(
        pl.sum_horizontal([pl.col(f"_h{i}") for i in range(len(sel))]).alias("score")
    ).select(["date", "symbol", "score"])

    out_frames.append(voted)
    if ri % 10 == 0:
        log(f"  期 {ri} {ic_dates[row]} 因子 {len(sel)}")

allv = pl.concat(out_frames).sort(["date", "symbol"])
SUF = f"_L{L}_K{TOP_K}_{BAND}{int(BAND_FRAC*100)}"
out_path = RES / f"dyn_ic_vote{SUF}_score.parquet"
allv.write_parquet(out_path)
log(f"写完 {allv.shape} → {out_path}")
log(f"score 分布: min={allv['score'].min()} max={allv['score'].max()} mean={allv['score'].mean():.2f}")
