"""
阶段10: 四维度交集投票选股 (Direction 2)
维度:
  1) 量价: 冠军复合分 (L60 K25 ICW, 已算)
  2) 财务: roe/毛利率/营收yoy/净利yoy/现金营收比 (按 report_date 因果对齐)
  3) 规模: -log_float_mv (小市值优先)
  4) 超跌: -momentum_20d (跌得越多分越高)
规则:
  每交易日每维度做截面 rank(0..1), 该维度 top Q% 的股票记 1 票
  score = 维度票数 (0..4); 4 = 四维度交集
用法: Q_PCT=0.30 python dyn_ic_phase10_dims.py
"""
import os
import numpy as np
import polars as pl
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
Q_PCT = float(os.environ.get("Q_PCT", "0.30"))      # 每维度取 top Q
START_YEAR, END_YEAR = 2020, 2025
FIN_COLS = ["roe", "gross_margin", "revenue_yoy", "net_income_yoy", "operating_cash_to_revenue"]


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


def col_rank(c):
    """截面百分位 rank (0..1)"""
    return ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum())


# ---------- 1) 量价维度: 冠军复合分 ----------
PV_SRC = os.environ.get("PV_SRC", str(RES / "dyn_ic_L60_icw_score.parquet"))
SUFFIX = os.environ.get("SUFFIX", "")
score = pl.read_parquet(PV_SRC).select(
    ["date", "symbol", "score"]
).with_columns(pl.col("date").cast(pl.Utf8)).rename({"score": "d_pv"})
log(f"量价复合分 {score.shape}")

# ---------- 2) 面板基础列 ----------
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    fp = BASE / f"data/factor_values/{y}.parquet"
    if fp.exists():
        frames.append(
            pl.scan_parquet(fp)
            .select(["date", "symbol", "log_float_mv", "momentum_20d"])
            .collect()
            .with_columns(pl.col("date").cast(pl.Utf8))
        )
base = pl.concat(frames)
log(f"面板基础 {base.shape}")

# ---------- 3) 财务维度: report_date 因果对齐 ----------
fin = pl.read_parquet(BASE / "data/financials/metrics/part.parquet").select(
    ["symbol", "report_date"] + FIN_COLS
).with_columns(pl.col("report_date").cast(pl.Utf8))
# 财务复合分: 5 个指标截面 rank 平均 (先按 report_date 对齐到交易日)
px_dates = base.select(["date", "symbol"]).unique()
aligned = px_dates.join_asof(
    fin.sort("report_date").rename({"report_date": "date"}),
    on="date", by="symbol", strategy="backward"
)
fin_aligned = aligned.with_columns([
    (col_rank(c)).alias(f"_r{i}") for i, c in enumerate(FIN_COLS)
]).with_columns(
    pl.mean_horizontal([pl.col(f"_r{i}") for i in range(len(FIN_COLS))]).alias("d_fin")
).select(["date", "symbol", "d_fin"])
log(f"财务维度对齐 {fin_aligned.shape}, 非空 {fin_aligned['d_fin'].is_not_null().sum()}")

# ---------- 4) 合并四维度 ----------
m = base.join(score, on=["date", "symbol"], how="left").join(
    fin_aligned, on=["date", "symbol"], how="left"
).with_columns([
    col_rank("log_float_mv").alias("_r_mv"),      # 大市值 rank 高
    col_rank("momentum_20d").alias("_r_mom"),     # 动量高 rank 高
    col_rank("d_pv").alias("_r_pv"),
    col_rank("d_fin").alias("_r_fin"),
]).with_columns([
    (1.0 - pl.col("_r_mv")).alias("d_size"),      # 规模维度: 越小越好
    (1.0 - pl.col("_r_mom")).alias("d_oversold"), # 超跌维度: 动量越低越好
])

# 各维度是否进入 top Q%
TOP = 1.0 - Q_PCT
m = m.with_columns([
    (pl.col("d_pv") >= TOP).fill_null(False).cast(pl.Int32).alias("v_pv"),
    (pl.col("d_fin") >= TOP).fill_null(False).cast(pl.Int32).alias("v_fin"),
    (pl.col("d_size") >= TOP).fill_null(False).cast(pl.Int32).alias("v_size"),
    (pl.col("d_oversold") >= TOP).fill_null(False).cast(pl.Int32).alias("v_os"),
]).with_columns(
    (pl.col("v_pv") + pl.col("v_fin") + pl.col("v_size") + pl.col("v_os")).alias("score")
).select(["date", "symbol", "score"])

out = RES / f"dyn_ic_dims4_Q{int(Q_PCT*100)}{SUFFIX}_score.parquet"
m.sort(["date", "symbol"]).write_parquet(out)
log(f"写完 {m.shape} → {out}")
vc = m.group_by("score").len().sort("score")
log("score 分布(票数→股票日数):")
for r in vc.iter_rows(named=True):
    log(f"  {r['score']} 票: {r['len']:,}")
