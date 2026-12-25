"""
阶段4: 扫描 IC 回看周期 L ∈ {15,20,60}, 直接写 parquet 分区 (跳过 HTTP)
每个 L 一个独立 config (dyn_ic_L{L}), 分区写 data/ext_data/dyn_ic_L{L}/timeseries/date=*/
分区格式对齐: symbol(str) / score(f64) / code(str 无后缀)
严格因果: trailing 窗口 ic_vals[row-L:row] 不含未来, fwd20 仅用于历史 IC
"""
import polars as pl
import numpy as np
import json
import os
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
IC_PATH = RES / "ic_matrix_505.parquet"

ALL_L = [15, 20, 60]
L_ONLY = int(os.environ.get("L_ONLY", "0"))
L_LIST = [L_ONLY] if L_ONLY else ALL_L
REBAL_FREQ = 20
TOP_K = int(os.environ.get("TOP_K", "50"))
SUFFIX = f"_K{TOP_K}" if TOP_K != 50 else ""
# 打分方式: equal (等权 rank 均值) | ic (|IC| 加权 rank)
WEIGHT_MODE = os.environ.get("WEIGHT_MODE", "equal")
SUFFIX += "_icw" if WEIGHT_MODE == "ic" else ""
OFF = int(os.environ.get("OFFSET", "0"))
SUFFIX += f"_o{OFF}" if OFF else ""
SELR = os.environ.get("SELECTION_RULE", "mean")
SUFFIX += f"_{SELR}" if SELR != "mean" else ""
START_YEAR, END_YEAR = 2020, 2026


def _panel_years():
    """自动扫描 factor_values/ 目录可用年份, 不硬编码。"""
    return sorted(
        int(p.stem) for p in (BASE / "data/factor_values").glob("*.parquet")
        if p.stem.isdigit()
    )


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


# ===== IC 矩阵 =====
log("加载 IC 矩阵 ...")
ic = pl.read_parquet(IC_PATH)
facs = [c for c in ic.columns if c != "date"]
ic_dates = ic.select("date").to_series().cast(pl.Utf8).to_list()
ic_vals = ic.select(facs).to_numpy().astype(np.float64)
date_to_icrow = {d: i for i, d in enumerate(ic_dates)}
log(f"IC {ic_vals.shape}, 日期 {ic_dates[0]}..{ic_dates[-1]}")

# ===== 面板因子逐日截面 rank =====
log("加载面板 + 全 505 因子逐日截面 rank ...")
frames = []
YEARS = _panel_years()
for y in YEARS:
    lf = pl.scan_parquet(BASE / f"data/factor_values/{y}.parquet")
    cols = lf.collect_schema().names()
    uf = [c for c in cols if c.startswith("uf_")]
    frames.append(
        lf.select(["date", "symbol"] + uf)
          .with_columns(pl.col("date").cast(pl.Utf8))
          .with_columns([pl.col(c).rank() / pl.col(c).is_not_null().sum() for c in uf])
    )
    log(f"  {y}: rank 完成")
df = pl.concat(frames).collect().sort(["date", "symbol"])
del frames
panel_dates = df.select("date").unique().sort("date").to_series().to_list()
log(f"rank 面板 {df.shape}, 交易日 {len(panel_dates)}")

# 每个 L: 清空并重写 dyn_ic_score 分区 (复用已注册 config, 避免多 config/策略文件)
for L in L_LIST:
    out_dir = BASE / f"data/ext_data/dyn_ic_score/timeseries"
    if out_dir.exists():
        import shutil
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 调仓期: 在 ic_dates 上按 L 起步; OFFSET 偏移网格起点, 产生真正不同的调仓日集合
    start_row = L + int(os.environ.get("OFFSET", "0"))  # 前 L 天用来算第一个 trailing 窗口
    rebal_rows = list(range(start_row, len(ic_dates), REBAL_FREQ))
    log(f"[L={L}] 调仓期 {len(rebal_rows)}")

    # 滚动均值 IC
    trailing_mean = np.full((len(rebal_rows), len(facs)), np.nan)
    for ri, row in enumerate(rebal_rows):
        win = ic_vals[row - L:row]
        with np.errstate(all="ignore"):
            rule = os.environ.get("SELECTION_RULE", "mean")
            with np.errstate(all="ignore"):
                if rule == "ir":
                    m_ = np.nanmean(win, axis=0); s_ = np.nanstd(win, axis=0)
                    trailing_mean[ri] = m_ / np.where(s_ > 0, s_, np.nan)
                elif rule == "hit":
                    trailing_mean[ri] = np.nanmean(win > 0, axis=0)
                elif rule == "median":
                    trailing_mean[ri] = np.nanmedian(win, axis=0)
                elif rule == "recent":
                    h = win.shape[0] // 2
                    w_ = np.concatenate([np.ones(h), np.full(win.shape[0] - h, 2.0)])
                    trailing_mean[ri] = np.nansum(win * w_[:, None], axis=0) / np.nansum(
                        np.where(np.isfinite(win), w_[:, None], 0), axis=0)
                else:  # mean
                    trailing_mean[ri] = np.nanmean(win, axis=0)

    last_sel = None
    # 收集整段 (date, symbol, score) 再一次性 partition_by 写盘
    comp_frames = []
    for ri, row in enumerate(rebal_rows):
        d = ic_dates[row]
        mi = trailing_mean[ri]
        valid = np.isfinite(mi) & (mi > 0)
        if valid.sum() > 0:
            order = np.argsort(-mi)
            last_sel = [facs[j] for j in order if valid[j]][:TOP_K]
        if not last_sel:
            continue
        sel = last_sel
        next_row = rebal_rows[ri + 1] if ri + 1 < len(rebal_rows) else len(ic_dates)
        span = set(ic_dates[row:next_row]) & set(panel_dates)
        if not span:
            continue
        sub = df.filter(pl.col("date").is_in(list(span))).select(["symbol", "date"] + sel)
        if WEIGHT_MODE == "ic":
            # |IC| 归一化权重: 强因子权重大, 弱因子权重小
            w = np.abs(np.array([mi[facs.index(f)] for f in sel], dtype=float))
            w = np.where(np.isfinite(w), w, 0.0)
            ssum = w.sum()
            w = (w / ssum) if ssum > 0 else np.ones(len(sel)) / len(sel)
            comp = sub.select(
                ["symbol", "date"] + [
                    (pl.col(f) * float(wi)).alias(f"_w{i}") for i, (f, wi) in enumerate(zip(sel, w))
                ]
            ).select(
                ["symbol", "date",
                 pl.sum_horizontal([pl.col(f"_w{i}") for i in range(len(sel))]).alias("score")]
            )
        else:
            comp = sub.select(
                ["symbol", "date", pl.mean_horizontal([pl.col(c) for c in sel]).alias("score")]
            )
        comp_frames.append(comp)
    all_comp = pl.concat(comp_frames)
    log(f"[L={L}] composite {all_comp.shape}, 按日分区写盘 ...")
    all_comp = all_comp.with_columns(
        pl.col("symbol").str.split(".").list.get(0).alias("code")
    )
    all_comp.sort(["date", "symbol"]).write_parquet(RES / f"dyn_ic_L{L}{SUFFIX}_score.parquet")
    n_written = all_comp.select("date").n_unique()
    log(f"[L={L} K={TOP_K}] 写完 {n_written} 个交易日, 落盘 {RES/f'dyn_ic_L{L}{SUFFIX}_score.parquet'}")
