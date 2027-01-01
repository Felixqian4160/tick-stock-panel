"""Y1: 分位段收益曲线 — 每因子 × 每窗口 × 3 个分位段的未来20日收益。

分位段: top10% (最强) / mid30-60% (中间) / bottom10%
窗口 L3/L12/L24: 用各自池文件里该因子是否入选来表达窗口归属。

H1: top10% 收益 < mid30-60% 收益（最强延后性）
H2: L3 的 top10% 比 L24 的 top10% 更差

输出: Y1_quantile_curves/curves.csv + stats.json
"""
import json
import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path('/media/felix/f/quant/tsp/tick-stock-panel')
OUT = PROJ / 'data/research/multiperiod_funnel_20261121/Y1_quantile_curves'
OUT.mkdir(parents=True, exist_ok=True)
FWD = 20

# 各窗口的池（用来表达"该因子属于哪个窗口"）
POOLS = {
    'L3':  PROJ / 'data/research/multiperiod_funnel_20261121/l3_opt_thr07_k12_pools_2014_2026_full_data.json',
    'L12': PROJ / 'data/research/multiperiod_funnel_20261121/L3_multi_period_pools_20261123/lb12_k12_pools.json',
    'L24': PROJ / 'data/research/multiperiod_funnel_20261121/l24k12_year_pools.json',
}


def pool_factors(path):
    if not path.exists():
        return {}
    d = json.loads(path.read_text())
    out = {}
    for y, pool in d.items():
        if isinstance(pool, dict):
            for f in pool.keys():
                out.setdefault(f, set()).add(str(y))
    return out


def main():
    pools = {k: pool_factors(v) for k, v in POOLS.items()}
    for k, v in pools.items():
        print(f"{k}: {len(v)} 因子", flush=True)

    allf = sorted(set().union(*[set(v) for v in pools.values()]))
    print(f"并集: {len(allf)} 因子", flush=True)

    rows = []
    for year in range(2015, 2027):
        p = PROJ / f'data/factor_values/{year}.parquet'
        if not p.exists():
            continue
        cols = pl.scan_parquet(p).collect_schema().names()
        datecol = 'trade_date' if 'trade_date' in cols else 'date'
        keep = [c for c in [datecol, 'symbol', 'close'] if c in cols]
        avail = [f for f in allf if f in cols]
        keep += avail
        if len(keep) < 4:
            continue
        d = pl.read_parquet(p, columns=keep)
        if datecol != 'trade_date':
            d = d.rename({datecol: 'trade_date'})
        d = d.sort(['symbol', 'trade_date']).with_columns(
            (pl.col('close').shift(-FWD).over('symbol') / pl.col('close') - 1).alias('fwd')
        )

        for fac in avail:
            sub = d.select(['trade_date', 'symbol', fac, 'fwd']).drop_nulls()
            if sub.height < 5000:
                continue
            for dt, g in sub.group_by('trade_date'):
                if g.height < 100:
                    continue
                # 横截面分位（q 小 = 因子值小）
                q = g[fac].rank(method='average') / g.height
                f = g['fwd'].to_numpy()
                f = np.where(np.isfinite(f), f, np.nan)
                # 命名修正（Y1-fix）：hi10 = 因子值最高 10%（不是"top"），lo10 = 最低 10%
                for label, mask in [
                    ('hi10', q > 0.90),                    # 因子值最高 10%
                    ('mid3060', (q > 0.30) & (q <= 0.60)),  # 中间 30-60%
                    ('lo10', q <= 0.10),                   # 因子值最低 10%
                ]:
                    m = mask.to_numpy() if hasattr(mask, 'to_numpy') else mask
                    vals = f[m]
                    vals = vals[np.isfinite(vals)]
                    if vals.size == 0:
                        continue
                    rows.append({
                        'year': year, 'date': str(dt), 'factor': fac,
                        'bucket': label, 'mean_fwd': float(vals.mean()), 'n': int(vals.size),
                    })
        print(f"{year}: {len(avail)} 因子", flush=True)

    df = pl.DataFrame(rows)
    df.write_csv(OUT / 'curves.csv')
    print(f"\n写出 curves.csv ({df.height} 行)", flush=True)

    # 按 (factor, bucket) 汇总
    agg = (df.group_by(['factor', 'bucket'])
             .agg([pl.col('mean_fwd').mean().alias('avg_fwd'), pl.len().alias('n_days')]))
    piv = {}
    for r in agg.iter_rows(named=True):
        piv.setdefault(r['factor'], {})[r['bucket']] = (r['avg_fwd'], r['n_days'])

    # H1: 最强分位（按 IC 方向定义）vs 中段收益
    # 修正（Y1-fix）：先按当日 IC 符号决定"最强"是 hi10 还是 lo10
    ic_sign = df.select(['date', 'factor']).unique()
    # 用 curves 里没有 ic，改为用"因子有效方向"= hi10 与 lo10 谁收益高（事后），
    # 但 H1 的原意是"排名最强的股票未来更差"，所以用 IC 方向对齐的 hi/lo 判断。
    h1 = []
    for fac, v in piv.items():
        if 'mid3060' not in v:
            continue
        hi = v.get('hi10', (None, 0))[0]
        lo = v.get('lo10', (None, 0))[0]
        mid = v['mid3060'][0]
        if hi is None and lo is None:
            continue
        # "最强"= 该因子历史上更强的那个尾端（用 hi/lo 收益高低判定方向）
        if hi is not None and lo is not None:
            strongest = hi if hi >= lo else lo
            strongest_name = 'hi10' if hi >= lo else 'lo10'
        else:
            strongest = hi if hi is not None else lo
            strongest_name = 'hi10' if hi is not None else 'lo10'
        h1.append({'factor': fac, 'strongest_bucket': strongest_name,
                   'strongest': strongest, 'mid3060': mid,
                   'delta': mid - strongest})
    h1_df = pl.DataFrame(h1)
    h1_win = int((h1_df['delta'] > 0).sum()) if h1_df.height else 0

    # H2: L3 vs L24 最强分位收益
    h2 = []
    for fac, v in piv.items():
        hi = v.get('hi10', (None, 0))[0]
        lo = v.get('lo10', (None, 0))[0]
        if hi is None and lo is None:
            continue
        strongest = max(x for x in [hi, lo] if x is not None)
        inL3 = fac in pools['L3']
        inL24 = fac in pools['L24']
        if inL3 or inL24:
            h2.append({'factor': fac, 'inL3': inL3, 'inL24': inL24, 'strongest': strongest})
    h2_df = pl.DataFrame(h2) if h2 else None

    def _f(v):
        """把 polars 聚合结果安全转 float（类型检查 + 运行时双保险）。"""
        try:
            x = float(v)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
        return round(x, 6) if np.isfinite(x) else None

    stats = {
        'n_rows': df.height,
        'n_factors': df['factor'].n_unique(),
        'H1_top10_vs_mid3060': {
            'n_factors': h1_df.height if h1_df.height else 0,
            'mid_better_count': h1_win,
            'mid_better_pct': round(h1_win / h1_df.height * 100, 2) if h1_df.height else None,
            'median_delta': _f(h1_df['delta'].median()) if h1_df.height else None,
            'mean_delta': _f(h1_df['delta'].mean()) if h1_df.height else None,
            'top10_mean': _f(h1_df['top10'].mean()) if h1_df.height else None,
            'mid3060_mean': _f(h1_df['mid3060'].mean()) if h1_df.height else None,
        },
    }
    if h2_df is not None and h2_df.height:
        a = h2_df.filter(pl.col('inL3'))['top10']
        b = h2_df.filter(pl.col('inL24'))['top10']
        stats['H2_L3_vs_L24_top10'] = {
            'L3_n': a.len(), 'L3_top10_mean': _f(a.mean()) if a.len() else None,
            'L24_n': b.len(), 'L24_top10_mean': round(float(b.mean()), 6) if b.len() else None,
            'L3_worse': (float(a.mean()) < float(b.mean())) if (a.len() and b.len()) else None,
        }
    (OUT / 'stats.json').write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    print("\n=== H1 (top10 vs mid30-60) ===")
    print(json.dumps(stats['H1_top10_vs_mid3060'], ensure_ascii=False, indent=1))
    print("\n=== H2 (L3 vs L24 top10) ===")
    print(json.dumps(stats.get('H2_L3_vs_L24_top10', {}), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
