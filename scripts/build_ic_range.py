"""补算指定区间月度 Rank IC (495 因子统一口径)

用法: python build_ic_range.py <start> <end> <out_name>
  start/end: YYYY-MM-DD (含 warmup: start 需提前到因子最长窗口前)
  out_name: 输出 /home/felix/tmp/tsp_ab/<out_name>.parquet
因子清单: data/research/factor_matrix/usable_factors_495.json (495 可用因子)
universe: 813 池 (按当年横截面可算)
"""
import sys, json, time
sys.path.insert(0, '/media/felix/f/quant/tsp/tick-stock-panel/backend')
import polars as pl
import numpy as np
from pathlib import Path
from app.factors.store import load_runtime_registry
from app.strategy.scoring import materialize_scoring_columns

DATA = Path('/media/felix/f/quant/tsp/tick-stock-panel/data')
load_runtime_registry(DATA)

W_START, W_END = sys.argv[1], sys.argv[2]
OUT_NAME = sys.argv[3]
t0 = time.time()

# 因子清单: 495 个可用因子 (统一口径)
fact_list = json.loads((Path('/media/felix/f/quant/tsp/tick-stock-panel/data/research/factor_matrix/usable_factors_495.json')).read_text())
factors = sorted(set(fact_list))
print(f"因子清单: {len(factors)} (495 可用因子)", flush=True)

# 813 池
universe = set(json.load(open('/media/felix/f/quant/tsp/tick-stock-panel/data/universe_813.json')))

ke = DATA / 'kline_daily_enriched'
all_dates = sorted(d.name[5:] for d in ke.iterdir()
                   if d.name.startswith('date=') and W_START <= d.name[5:] <= W_END)
print(f"交易日 (含 warmup): {len(all_dates)}", flush=True)

frames = []
for d in all_dates:
    p = ke / f'date={d}' / 'part.parquet'
    if p.exists():
        try:
            frames.append(
                pl.read_parquet(p, columns=['symbol', 'date', 'open', 'high', 'low', 'close',
                                            'volume', 'amount', 'turnover_rate'])
                .filter(pl.col('symbol').is_in(list(universe)))
            )
        except Exception as e:
            print(f"  {d} 读取失败: {e}", flush=True)
panel = pl.concat(frames).sort(['symbol', 'date'])
print(f"panel: {panel.height} 行, {panel['symbol'].n_unique()} symbols", flush=True)

BASE_COLS = ['symbol', 'date', 'open', 'high', 'low', 'close', 'volume', 'amount', 'turnover_rate']

# 全市场月度唯一调仓日: 当月第一个交易日 (跨全市场, 不是 per-symbol first)
# 否则停牌股会把自己当月首个交易日伪装成另一调仓截面, 产生小样本伪 IC
market_dates = panel.select('date').unique().sort('date')['date'].to_list()
panel = panel.with_columns(pl.col('date').dt.strftime('%Y-%m').alias('_mon'))
reb_date_map = {}
for d in market_dates:
    m = str(d)[:7]
    reb_date_map.setdefault(m, d)  # 每个自然月第一个全市场交易日
reb_dates = pl.Series(sorted(set(reb_date_map.values())))
reb_base = (
    panel.filter(pl.col('date').is_in(reb_dates))
    .with_columns(pl.col('date').dt.strftime('%Y-%m').alias('_mon2'))
    .sort(['symbol', 'date'])
    .with_columns(
        pl.col('close').shift(-1).over('symbol').alias('_next_reb_close')
    )
    .with_columns(
        ((pl.col('_next_reb_close') / pl.col('close')) - 1.0).alias('_period_ret')
    )
    .drop('_mon2')
)
print(f"调仓截面: {reb_base.height} 行, {reb_base['_mon'].n_unique()} 月",
      flush=True)

ic_rows = []
BATCH = 80
total_batches = (len(factors) + BATCH - 1) // BATCH
for bi in range(total_batches):
    batch = factors[bi*BATCH:(bi+1)*BATCH]
    p2 = panel.select(BASE_COLS)
    try:
        p2 = materialize_scoring_columns(p2, batch)
    except Exception as e:
        print(f"  批 {bi+1} 物化失败: {str(e)[:120]}", flush=True)
        continue
    cols_ok = [c for c in batch if c in p2.columns]
    reb_snapshot = reb_base.join(p2.select(['symbol', 'date'] + cols_ok),
                                 on=['symbol', 'date'], how='left')
    for f in cols_ok:
        try:
            res = (
                reb_snapshot.filter(pl.col('_period_ret').is_not_null() & pl.col(f).is_not_null())
                .group_by('date')
                .agg(pl.corr(pl.col(f).rank(method='average'),
                             pl.col('_period_ret').rank(method='average')).alias('ic'))
                .filter(pl.col('ic').is_not_null() & pl.col('ic').is_finite())
                .with_columns(pl.col('date').dt.strftime('%Y-%m').alias('month'))
            )
            for row in res.iter_rows(named=True):
                ic_rows.append({'factor': f, 'month': row['month'], 'ic': round(float(row['ic']), 5)})
        except Exception:
            pass
    if (bi + 1) % 3 == 0 or bi == total_batches - 1:
        print(f"  批 {bi+1}/{total_batches}: {len(ic_rows)} IC 行, {time.time()-t0:.0f}s", flush=True)

out = pl.DataFrame(ic_rows).sort(['factor', 'month'])
out_p = f'/home/felix/tmp/tsp_ab/{OUT_NAME}.parquet'
out.write_parquet(out_p)
print(f"\n完成: {out.height} 行, {out['factor'].n_unique()} 因子, "
      f"{out['month'].n_unique()} 月 ({out['month'].min()}~{out['month'].max()})", flush=True)
print(f"→ {out_p}", flush=True)