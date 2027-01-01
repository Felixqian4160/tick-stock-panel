#!/usr/bin/env python3
"""按年切分 kline_daily_enriched → data/yearly/{year}.parquet (2026-11-18)
每年一个数据集, 保留全部股票 (不按 813 池过滤, 数据资产优先)
输出: data/yearly/{2010..2026}.parquet + 覆盖清单 yearly_manifest.json
"""
import polars as pl
import json
import time
from pathlib import Path

DATA = Path('/media/felix/f/quant/tsp/tick-stock-panel/data')
ke = DATA / 'kline_daily_enriched'
OUT = DATA / 'yearly'
OUT.mkdir(exist_ok=True)

# 813 池过滤 (防 2026-10-14 起全 A 扩展污染年度口径; 传 --no-filter 关闭)
import argparse
ap = argparse.ArgumentParser()
ap.add_argument('--no-filter', action='store_true', help='不按 813 池过滤 (导出全市场)')
args, _ = ap.parse_known_args()
UNIVERSE = None
if not args.no_filter:
    univ_file = DATA / 'universe_813.json'
    if univ_file.exists():
        UNIVERSE = set(json.loads(univ_file.read_text()))
    else:
        # 从参考 body 恢复
        import glob
        bodies = glob.glob('/home/felix/tmp/tsp_ab/body_rep_410*.json') + glob.glob('/home/felix/tmp/tsp_ab/body_rep_410_stable_0.05.json')
        if bodies:
            UNIVERSE = set(json.load(open(bodies[-1]))['symbols'])
    if UNIVERSE:
        print(f"813 池过滤: {len(UNIVERSE)} 只", flush=True)

t0 = time.time()
manifest = []
for year in range(2010, 2027):
    y = str(year)
    year_dates = sorted(
        d.name[5:] for d in ke.iterdir()
        if d.name.startswith('date=') and d.name[5:9] == y
    )
    if not year_dates:
        continue
    frames = []
    for d in year_dates:
        p = ke / f'date={d}' / 'part.parquet'
        if p.exists():
            frame = pl.read_parquet(p)
            if UNIVERSE is not None:
                frame = frame.filter(pl.col('symbol').is_in(list(UNIVERSE)))
            frames.append(frame)
    # diagonal_relaxed: 容忍缺失可选列 (如盘中当日缺 pre_close), 补齐为 null
    panel = pl.concat(frames, how="diagonal_relaxed")
    out_path = OUT / f'{y}.parquet'
    panel.write_parquet(out_path)
    n_sym = panel['symbol'].n_unique()
    n_d = panel['date'].n_unique()
    manifest.append({
        'year': y, 'rows': panel.height, 'symbols': n_sym,
        'dates': n_d, 'cols': panel.width, 'file': f'yearly/{y}.parquet',
        'mb': round(out_path.stat().st_size / 1e6, 1),
    })
    print(f"{y}: {panel.height:>8} 行 × {panel.width} 列, {n_sym:>4} 只, {n_d} 日 → {out_path.name} ({time.time()-t0:.0f}s)", flush=True)

json.dump(manifest, open(OUT / 'yearly_manifest.json', 'w'), ensure_ascii=False, indent=1)
print(f"\n完成: {len(manifest)} 个年度文件, 总耗时 {time.time()-t0:.0f}s")