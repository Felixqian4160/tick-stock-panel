"""
直写 ext-data 分区 (跳过 HTTP ingest, 避免 _refresh_views 的 O(n^2))
用法: python dyn_ic_phase6_write_direct.py <parquet> [config_id]
分区: data/ext_data/<config_id>/timeseries/date=YYYY-MM-DD/part.parquet
列: symbol(str), score(f64), code(str)
attach_ext_columns 按分区目录签名缓存, 直写后回测自动失效, 无需刷新视图。
"""
import sys
import shutil
import polars as pl
from pathlib import Path
from datetime import datetime

if len(sys.argv) < 2:
    print("用法: dyn_ic_phase6_write_direct.py <parquet> [config_id]")
    sys.exit(2)
PARQ = Path(sys.argv[1])
CONFIG_ID = sys.argv[2] if len(sys.argv) > 2 else "dyn_ic_score"
BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
TS = BASE / f"data/ext_data/{CONFIG_ID}/timeseries"


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


df = pl.read_parquet(PARQ)
log(f"读入 {df.shape} 列={df.columns}")

# 规范化列
if "code" not in df.columns:
    df = df.with_columns(pl.col("symbol").str.split(".").list.get(0).alias("code"))
df = df.select([
    pl.col("symbol").cast(pl.Utf8),
    pl.col("score").cast(pl.Float64),
    pl.col("code").cast(pl.Utf8),
    pl.col("date").cast(pl.Utf8),
])

# 清空旧分区
if TS.exists():
    shutil.rmtree(TS)
TS.mkdir(parents=True, exist_ok=True)

# 按 date 分区写
df.partition_by("date", as_dict=True)
n = 0
for (d,), sub in df.partition_by("date", as_dict=True).items():
    pdir = TS / f"date={d}"
    pdir.mkdir(parents=True, exist_ok=True)
    sub.drop("date").write_parquet(pdir / "part.parquet")
    n += 1

log(f"写完 {n} 个日分区 -> {TS}")

# 表必须注册 config.json, 否则 numeric_timeseries_ext_columns 扫不到该列,
# 策略 SCORING 里的 ext_<id>_<field> 会静默失效(实测 entry_score 全 0)。
CFG = BASE / f"data/ext_data/{CONFIG_ID}/config.json"
if not CFG.exists():
    import json as _json
    from datetime import datetime as _dt

    _json.dump({
        "id": CONFIG_ID,
        "label": CONFIG_ID,
        "mode": "timeseries",
        "fields": [{"name": "score", "dtype": "float", "label": f"{CONFIG_ID}_score"}],
        "description": f"直写导入: {PARQ.name}",
        "symbol_map": {},
        "code_map": {},
        "market_level": False,
        "created_at": _dt.now().isoformat(),
        "updated_at": _dt.now().isoformat(),
    }, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    log(f"新建表配置 -> {CFG}")
else:
    log(f"表配置已存在 -> {CFG}")
