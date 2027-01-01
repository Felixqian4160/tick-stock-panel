"""
阶段11: 四维度交集 + 动态 Q(t) 元方程 (Direction 3)
市场状态 → Q 阈值映射 (参数随时间 t 变化, 非固定):
  mkt_mom20 >= 0        (正常/上行): Q=0.30  集中高确信度
  -0.03 <= mom20 < 0    (温和下行): Q=0.40  适度放宽
  mom20 < -0.03         (风险期)  : Q=0.50  放宽多股票分散
  额外: mkt_vol > VOL_HI 时 Q 再放宽一档 (高波动降集中)
score = 四维度投票数 (0..4)
用法: python dyn_ic_phase11_dynamic_q.py
"""
import os
import numpy as np
import polars as pl
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
RES = BASE / "data/research/dyn_ic_factor_select_20261210"
START_YEAR, END_YEAR = 2020, 2025
FIN_COLS = ["roe", "gross_margin", "revenue_yoy", "net_income_yoy", "operating_cash_to_revenue"]
VOL_HI = float(os.environ.get("VOL_HI", "0.32"))
SUFFIX = os.environ.get("SUFFIX", "_dq")
PV_SRC = os.environ.get("PV_SRC", str(RES / "dyn_ic_L60_icw_score.parquet"))


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


def col_rank(c):
    return ((pl.col(c).rank() - 1) / pl.col(c).is_not_null().sum())


# 1) 量价维度
score = pl.read_parquet(PV_SRC).select(["date", "symbol", "score"]).with_columns(
    pl.col("date").cast(pl.Utf8)
).rename({"score": "d_pv"})
log(f"量价复合分 {score.shape}")

# 2) 面板基础
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    fp = BASE / f"data/factor_values/{y}.parquet"
    if fp.exists():
        frames.append(
            pl.scan_parquet(fp)
            .select(["date", "symbol", "log_float_mv", "momentum_20d", "annual_vol_20d"])
            .collect()
            .with_columns(pl.col("date").cast(pl.Utf8))
        )
base = pl.concat(frames)
log(f"面板基础 {base.shape}")

# 3) 财务维度
fin = pl.read_parquet(BASE / "data/financials/metrics/part.parquet").select(
    ["symbol", "report_date"] + FIN_COLS
).with_columns(pl.col("report_date").cast(pl.Utf8))
px_dates = base.select(["date", "symbol"]).unique()
aligned = px_dates.join_asof(
    fin.sort("report_date").rename({"report_date": "date"}), on="date", by="symbol", strategy="backward"
)
fin_aligned = aligned.with_columns(
    [col_rank(c).alias(f"_r{i}") for i, c in enumerate(FIN_COLS)]
).with_columns(
    pl.mean_horizontal([pl.col(f"_r{i}") for i in range(len(FIN_COLS))]).alias("d_fin")
).select(["date", "symbol", "d_fin"])
log(f"财务维度 {fin_aligned.shape}")

# 4) 合并 + 维度 rank
m = base.join(score, on=["date", "symbol"], how="left").join(
    fin_aligned, on=["date", "symbol"], how="left"
).with_columns([
    col_rank("log_float_mv").alias("_r_mv"),
    col_rank("momentum_20d").alias("_r_mom"),
    col_rank("d_pv").alias("_r_pv"),
    col_rank("d_fin").alias("_r_fin"),
    col_rank("annual_vol_20d").alias("_r_vol"),
]).with_columns([
    (1.0 - pl.col("_r_mv")).alias("d_size"),
    (1.0 - pl.col("_r_mom")).alias("d_oversold"),
    # 波动维度: 低波动优先 (第五维度候选, 此处不入票)
])

# 5) 市场状态 (每日横截面聚合)
ms = m.group_by("date").agg([
    pl.col("momentum_20d").mean().alias("mkt_mom20"),
    pl.col("annual_vol_20d").mean().alias("mkt_vol"),
]).sort("date")

# Q(t) 映射 (可由 env 调整)
Q_TIGHT = float(os.environ.get("Q_TIGHT", "0.30"))
Q_MID = float(os.environ.get("Q_MID", "0.40"))
Q_RISK = float(os.environ.get("Q_RISK", "0.50"))
Q_BUMP = float(os.environ.get("Q_BUMP", "0.10"))
ms = ms.with_columns([
    pl.when(pl.col("mkt_mom20") >= 0.0).then(Q_TIGHT)
      .when(pl.col("mkt_mom20") >= -0.03).then(Q_MID)
      .otherwise(Q_RISK).alias("q_base"),
]).with_columns([
    pl.when(pl.col("mkt_vol") > VOL_HI).then((pl.col("q_base") + Q_BUMP).clip(0.0, 0.90))
      .otherwise(pl.col("q_base")).alias("q_t"),
]).select(["date", "mkt_mom20", "mkt_vol", "q_t"])

qdist = ms.group_by("q_t").len().sort("q_t")
log("Q(t) 分布:")
for r in qdist.iter_rows(named=True):
    log(f"  Q={r['q_t']:.2f}: {r['len']} 天")

# 6) 动态阈值计票 (按日 q_t)
m2 = m.join(ms, on="date", how="left").with_columns([
    (pl.col("d_pv") >= 1.0 - pl.col("q_t")).fill_null(False).cast(pl.Int32).alias("v_pv"),
    (pl.col("d_fin") >= 1.0 - pl.col("q_t")).fill_null(False).cast(pl.Int32).alias("v_fin"),
    (pl.col("d_size") >= 1.0 - pl.col("q_t")).fill_null(False).cast(pl.Int32).alias("v_size"),
    (pl.col("d_oversold") >= 1.0 - pl.col("q_t")).fill_null(False).cast(pl.Int32).alias("v_os"),
]).with_columns(
    (pl.col("v_pv") + pl.col("v_fin") + pl.col("v_size") + pl.col("v_os")).alias("score")
).select(["date", "symbol", "score"])

out = RES / f"dyn_ic_dims4{SUFFIX}_score.parquet"
m2.sort(["date", "symbol"]).write_parquet(out)
log(f"写完 {m2.shape} → {out}")
vc = m2.group_by("score").len().sort("score")
for r in vc.iter_rows(named=True):
    log(f"  {r['score']} 票: {r['len']:,}")
