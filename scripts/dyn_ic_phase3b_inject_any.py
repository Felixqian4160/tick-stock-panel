"""
把任意 dyn_ic_L{L}_score.parquet 注入 TSP ext-data (并发版)
用法: python dyn_ic_phase3b_inject_any.py <parquet_path> <config_id>
- 若配置不存在则建 (timeseries, field score=float)
- 并发 ingest 每个日期, 跳过磁盘已有分区
"""
import sys
import polars as pl
import requests
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

if len(sys.argv) < 3:
    print("用法: dyn_ic_phase3b_inject_any.py <parquet> <config_id>")
    sys.exit(2)
PARQ = Path(sys.argv[1])
CONFIG_ID = sys.argv[2]

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
TS_DIR = BASE / f"data/ext_data/{CONFIG_ID}/timeseries"
API = "http://127.0.0.1:3018/api/ext-data"


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


df = pl.read_parquet(PARQ)
all_dates = df.select("date").unique().sort("date").to_series().to_list()

# 建配置(若不存在)
cfg = {
    "id": CONFIG_ID, "label": f"滚动IC选因子L={CONFIG_ID.split('_L')[-1] if '_L' in CONFIG_ID else '?'}",
    "mode": "timeseries",
    "fields": [{"name": "score", "dtype": "float", "label": "dynamic_ic_composite"}],
    "description": "滚动IC选因子合成(全交易日覆盖)",
    "symbol_map": {}, "code_map": {}, "market_level": False,
}
r = requests.post(API, json=cfg, timeout=30)
if r.status_code == 200:
    log(f"配置 {CONFIG_ID} 已创建")
elif r.status_code == 400 and "已存在" in r.text:
    log(f"配置 {CONFIG_ID} 已存在")
else:
    log(f"建配置失败 {r.status_code}: {r.text[:300]}")
    sys.exit(1)

done = {p.name.replace("date=", "") for p in TS_DIR.glob("date=*")} if TS_DIR.exists() else set()
todo = [d for d in all_dates if d not in done]
log(f"总 {len(all_dates)} 日期, 已落盘 {len(done)}, 待注入 {len(todo)}")

session = requests.Session()


def ingest_one(d):
    day = df.filter(pl.col("date") == d)
    rows = day.select(["symbol", "score"]).to_dicts()
    rr = session.post(f"{API}/{CONFIG_ID}/ingest", json={"date": d, "rows": rows}, timeout=90)
    return d, rr.status_code, len(rows)


ok = fail = 0
with ThreadPoolExecutor(max_workers=12) as ex:
    futs = {ex.submit(ingest_one, d): d for d in todo}
    for i, fu in enumerate(as_completed(futs)):
        d, code, n = fu.result()
        if code == 200:
            ok += 1
        else:
            fail += 1
            log(f"  失败 {d} code={code}: {n}")
        if (i + 1) % 300 == 0:
            log(f"  进度 {i+1}/{len(todo)} ok={ok} fail={fail}")

log(f"注入完成 ok={ok} fail={fail}")
