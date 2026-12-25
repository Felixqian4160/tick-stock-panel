"""补算 2014 年月度 Rank IC (2015 年起回测的数据前提)

- 读取区间: 2013-01-01 ~ 2014-12-31 (2013 做长窗因子 warmup)
- 因子清单: 从现有 monthly_ic_2015_2026.parquet 提取 (保持 743 因子集一致)
- universe: 813 池 (2014 年实际只有约 500 只有数据, 按当年截面算 IC)
- 输出: /home/felix/tmp/tsp_ab/monthly_ic_2014.parquet (仅 2014-01~2014-12)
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

W_START, W_END = '2013-01-01', '2014-12-31'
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

# 月度调仓截面 (首日 close, 下月首日 close 为收益)
panel = panel.with_columns(pl.col('date').dt.strftime('%Y-%m').alias('_mon'))
first_of_month = (
    panel.group_by(['symbol', '_mon'])
    .agg(pl.col('date').first().alias('_reb_date'), pl.col('close').first().alias('_reb_close'))
)
first_of_month = first_of_month.sort(['symbol', '_mon']).with_columns(
    pl.col('_reb_close').shift(-1).over('symbol').alias('_next_reb_close')
)
first_of_month = first_of_month.with_columns(
    ((pl.col('_next_reb_close') / pl.col('_reb_close')) - 1.0).alias('_period_ret')
)
reb_base = (
    panel.join(first_of_month.select(['symbol', '_mon', '_reb_date']), on=['symbol', '_mon'], how='inner')
    .filter(pl.col('date') == pl.col('_reb_date'))
    .join(first_of_month.select(['symbol', '_mon', '_period_ret']), on=['symbol', '_mon'], how='left')
)
print(f"调仓截面: {reb_base.height} 行, 月数 {reb_base['_mon'].n_unique()}", flush=True)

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
# 保留 2013-01~2014-12 全部月份 (2013-12 供 L12 的 2015 池决策使用)
out_p = '/home/felix/tmp/tsp_ab/monthly_ic_2013_2014.parquet'
out.write_parquet(out_p)
print(f"\n完成: {out.height} 行, {out['factor'].n_unique()} 因子, "
      f"{out['month'].n_unique()} 月 ({out['month'].min()}~{out['month'].max()})", flush=True)
print(f"→ {out_p}", flush=True)