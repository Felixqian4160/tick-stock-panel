"""
阶段2: 滚动 IC 选 top-K 因子 → 每期每股票 composite score
输入: ic_matrix_505.parquet (date × factor, 阶段1产物) + 面板因子列
输出: dyn_ic_score.parquet (date × symbol × score)  → 注入 TSP ext-data

合同(严格因果):
- 调仓日 t: 用过去 120 交易日 (t-120, t) 的日频 IC 均值排序因子
- 选 IC 均值最高且 >0 的 top-K (K=50 上限)
- 当日截面: 对入选因子分别做截面 rank 百分位, 等权平均 = composite score
- 只用 t 及之前信息, fwd20 仅用于历史 IC (结算 t+20, 已在历史窗口内)
"""
import polars as pl
import numpy as np
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
IC_PATH = RES / "ic_matrix_505.parquet"
OUT = RES / "dyn_ic_score.parquet"

IC_LOOKBACK = 120
REBAL_FREQ = 20
TOP_K = 50
START_YEAR, END_YEAR = 2020, 2025


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


# ===== 1) IC 矩阵 + 滚动均值 =====
log("加载 IC 矩阵 ...")
ic = pl.read_parquet(IC_PATH)
facs = [c for c in ic.columns if c != "date"]
ic_dates = ic.select("date").to_series().cast(pl.Utf8).to_list()
ic_vals = ic.select(facs).to_numpy().astype(np.float64)  # (n_days, n_fac)
log(f"IC 矩阵 {ic_vals.shape}, 日期 {ic_dates[0]}..{ic_dates[-1]}")

# 每个调仓日的 trailing mean IC (过去 IC_LOOKBACK 行, 不含未来)
date_to_icrow = {d: i for i, d in enumerate(ic_dates)}
rebal_rows = list(range(IC_LOOKBACK, len(ic_dates), REBAL_FREQ))
log(f"调仓期数: {len(rebal_rows)}")

# trailing mean IC per rebal row
trailing_mean = np.full((len(rebal_rows), len(facs)), np.nan)
for ri, row in enumerate(rebal_rows):
    win = ic_vals[row - IC_LOOKBACK:row]  # 严格 < row, 无未来
    with np.errstate(all="ignore"):
        trailing_mean[ri] = np.nanmean(win, axis=0)
log("滚动均值 IC 完成")

# ===== 2) 面板因子逐日截面 rank (百分位, 全 505) =====
log("加载面板并对 505 因子做逐日截面 rank ...")
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    lf = pl.scan_parquet(BASE / f"data/factor_values/{y}.parquet")
    cols = lf.collect_schema().names()
    uf = [c for c in cols if c.startswith("uf_")]
    # rank/非空数 = 百分位 [0,1]; 日期对齐 IC 矩阵用 string
    frames.append(
        lf.select(["date", "symbol"] + uf)
          .with_columns(pl.col("date").cast(pl.Utf8))
          .with_columns([pl.col(c).rank() / pl.col(c).is_not_null().sum() for c in uf])
    )
    log(f"  {y}: rank 完成 ({len(uf)} 因子)")
df = pl.concat(frames).collect().sort(["date", "symbol"])
del frames
log(f"rank 面板: {df.shape}")

# ===== 2) 每调仓期选 top-K, 算截面 composite =====
# 关键: 因子选择按 20 日更新, 但 composite score 必须覆盖【每个交易日】,
# 否则 TSP 策略在非调仓日取不到 score, 换手严重滞后 (2025 牛市踏空的根因)。
out_frames = []
last_sel = None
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
    # 从本期调仓日到下一期调仓日之间的所有交易日都写 score
    next_row = rebal_rows[ri + 1] if ri + 1 < len(rebal_rows) else len(ic_dates)
    span_dates = ic_dates[row:next_row]
    for sd in span_dates:
        day = (df.filter(pl.col("date") == sd)
                 .select(["symbol"] + sel))
        if day.is_empty():
            continue
        comp = day.select(["symbol"] + [pl.mean_horizontal([pl.col(c) for c in sel]).alias("score")])
        comp = comp.with_columns(pl.lit(sd).alias("date"))
        out_frames.append(comp.select(["date", "symbol", "score"]))
    if (ri + 1) % 10 == 0:
        log(f"  期 {ri+1}/{len(rebal_rows)} @ {d}: K={len(sel)}, 覆盖 {len(span_dates)} 日")

result = pl.concat(out_frames).sort(["date", "symbol"])
result.write_parquet(OUT)
log(f"composite score 已存: {OUT} shape={result.shape}")

