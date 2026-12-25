"""
阶段1: 用 polars 算全部505因子逐日截面IC → 存盘 (轻量, 不爆内存)
输出: IC矩阵 parquet (date × factor)
"""
import polars as pl
from pathlib import Path
from datetime import datetime

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
OUT_DIR = BASE / "data/research/dyn_ic_factor_select_20261210"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def log(m): print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)

def _panel_years():
    """自动扫描 factor_values/ 目录可用年份, 不硬编码年份范围。"""
    return sorted(
        int(p.stem) for p in (BASE / "data/factor_values").glob("*.parquet")
        if p.stem.isdigit()
    )


log("加载面板构建 fwd20 ...")
frames=[]
YEARS = _panel_years()
log(f"发现面板年份: {YEARS[0]}-{YEARS[-1]} ({len(YEARS)} 个)")
for y in YEARS:
    lf = pl.scan_parquet(BASE/f"data/factor_values/{y}.parquet")
    cols = lf.collect_schema().names()
    uf = [c for c in cols if c.startswith("uf_")]
    frames.append(lf.select(["date","symbol","close"]+uf).with_columns(pl.col("date").cast(pl.Utf8)))
df = pl.concat(frames).collect().sort(["symbol","date"])
df = df.with_columns((pl.col("close").shift(-20).over("symbol")/pl.col("close")-1).alias("fwd20"))
df = df.filter(pl.col("fwd20").is_not_null())
facs = [c for c in df.collect_schema().names() if c.startswith("uf_")]
log(f"行数 {len(df):,}, 因子 {len(facs)}")

# 截面 rank 化
log("截面 rank ...")
expr = [pl.col(c).rank().over("date").alias(c) for c in facs]
expr += [pl.col("fwd20").rank().over("date").alias("_fr")]
dfr = df.with_columns(expr)

# 逐日 IC = pearson(rank_factor, rank_fwd) per date
log("逐日因子 IC (group_by date) ...")
ic = dfr.group_by("date").agg([pl.corr(pl.col(c), pl.col("_fr")).alias(c) for c in facs]).sort("date")
out = OUT_DIR/"ic_matrix_505.parquet"
ic.write_parquet(out)
log(f"IC矩阵已存: {out}  shape={ic.shape}")
