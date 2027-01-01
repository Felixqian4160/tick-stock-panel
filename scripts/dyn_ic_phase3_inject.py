"""
把 dyn_ic_score.parquet 注入 TSP ext-data (并发版)
- 配置 dyn_ic_score 已建, 跳过
- 按 date 并发 ingest, 跳过磁盘已存在的日期分区
幂等: 已存在日期分区直接跳过。
"""
import polars as pl
import requests
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = Path("/media/felix/f/quant/tsp/tick-stock-panel")
PARQ = BASE / "data/research/dyn_ic_factor_select_20261210/dyn_ic_score.parquet"
TS_DIR = BASE / "data/ext_data/dyn_ic_score/timeseries"
API = "http://127.0.0.1:3018/api/ext-data"
CONFIG_ID = "dyn_ic_score"


def log(m):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


df = pl.read_parquet(PARQ)
all_dates = df.select("date").unique().sort("date").to_series().to_list()

# 已落盘的日期分区 (跳过)
done = {p.name.replace("date=", "") for p in TS_DIR.glob("date=*")} if TS_DIR.exists() else set()
todo = [d for d in all_dates if d not in done]
log(f"总日期 {len(all_dates)}, 已落盘 {len(done)}, 待注入 {len(todo)}")

session = requests.Session()


def ingest_one(d):
    day = df.filter(pl.col("date") == d)
    rows = day.select(["symbol", "score"]).to_dicts()
    rr = session.post(f"{API}/{CONFIG_ID}/ingest", json={"date": d, "rows": rows}, timeout=90)
    return d, rr.status_code, len(rows)


ok = fail = 0
with ThreadPoolExecutor(max_workers=8) as ex:
    futs = {ex.submit(ingest_one, d): d for d in todo}
    for i, fu in enumerate(as_completed(futs)):
        d, code, n = fu.result()
        if code == 200:
            ok += 1
        else:
            fail += 1
            log(f"  失败 {d} code={code}")
        if (i + 1) % 200 == 0:
            log(f"  进度 {i+1}/{len(todo)} ok={ok} fail={fail}")

log(f"注入完成 ok={ok} fail={fail}")
