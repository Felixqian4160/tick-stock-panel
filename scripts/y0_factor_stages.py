"""Y0: 因子阶段识别 — 对 K12 池每个因子算日频滚动 IC（20日/60日），识别蓄势/爆发/颓废阶段。

阶段定义（只用已发生数据，不预测）：
- 爆发 (burst):    IC_20 > +thr 且 IC_60 > +thr           （短长窗口同向强）
- 蓄势 (accum):    IC_60 > +thr 但 IC_20 <= +thr           （长期有信息，短期未爆发）
- 颓废 (decay):    IC_60 < -thr 且 IC_20 < -thr           （双向转负）
- 不明 (na):       其他

输出: data/research/multiperiod_funnel_20261121/Y0_factor_stages/stages.csv
     data/research/multiperiod_funnel_20261121/Y0_factor_stages/summary.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path('/media/felix/f/quant/tsp/tick-stock-panel')
OUT = PROJ / 'data/research/multiperiod_funnel_20261121/Y0_factor_stages'
OUT.mkdir(parents=True, exist_ok=True)

THR = 0.05          # IC 强度门槛
IC_WIN_SHORT = 20   # 交易日
IC_WIN_LONG = 60
FWD = 20            # 未来 20 日收益


def load_pool():
    p = PROJ / 'data/research/multiperiod_funnel_20261121/l3_opt_thr07_k12_pools_2014_2026_full_data.json'
    d = json.loads(p.read_text())
    factors = set()
    for _y, pool in d.items():
        factors |= set(pool.keys())
    return sorted(factors), d


def load_panel_year(year, factors):
    p = PROJ / f'data/factor_values/{year}.parquet'
    if not p.exists():
        return None
    cols = pl.scan_parquet(p).collect_schema().names()
    datecol = 'trade_date' if 'trade_date' in cols else 'date'
    keep = [c for c in [datecol, 'symbol', 'close'] if c in cols]
    keep += [f for f in factors if f in cols]
    if len(keep) < 3:
        return None
    d = pl.read_parquet(p, columns=keep)
    if datecol != 'trade_date':
        d = d.rename({datecol: 'trade_date'})
    return d, [f for f in factors if f in cols]


def main():
    factors, pools = load_pool()
    print(f"K12 池唯一因子: {len(factors)}", flush=True)

    rows = []
    for year in range(2015, 2027):
        got = load_panel_year(year, factors)
        if got is None:
            print(f"{year}: 无数据", flush=True)
            continue
        d, avail = got
        if not avail:
            print(f"{year}: 无可用因子列", flush=True)
            continue

        # 按 symbol 排序算 fwd 收益（只用该股自己，无跨股票泄漏）
        d = d.sort(['symbol', 'trade_date'])
        d = d.with_columns(
            (pl.col('close').shift(-FWD).over('symbol') / pl.col('close') - 1).alias('fwd')
        )

        for fac in avail:
            sub = d.select(['trade_date', 'symbol', fac, 'fwd']).drop_nulls()
            if sub.height < 5000:
                continue
            # 每日横截面 rank IC
            daily = []
            for dt, g in sub.group_by('trade_date'):
                if g.height < 50:
                    continue
                r1 = g[fac].rank()
                r2 = g['fwd'].rank()
                if r1.std() == 0 or r2.std() == 0:
                    continue
                ic = float(np.corrcoef(r1.to_numpy(), r2.to_numpy())[0, 1])
                if np.isfinite(ic):
                    daily.append((dt, ic))
            if len(daily) < 60:
                continue
            daily.sort(key=lambda x: x[0])
            ics = np.array([float(v) for _d, v in daily], dtype=np.float64)
            dates = [str(d0) for d0, _v in daily]

            # 滚动 IC
            ic20 = np.full(len(ics), np.nan)
            ic60 = np.full(len(ics), np.nan)
            for i in range(len(ics)):
                if i + 1 >= IC_WIN_SHORT:
                    ic20[i] = ics[i + 1 - IC_WIN_SHORT:i + 1].mean()
                if i + 1 >= IC_WIN_LONG:
                    ic60[i] = ics[i + 1 - IC_WIN_LONG:i + 1].mean()

            # 阶段判定
            for i in range(len(ics)):
                a, b = ic20[i], ic60[i]
                if not (np.isfinite(a) and np.isfinite(b)):
                    continue
                if a > THR and b > THR:
                    stage = 'burst'
                elif b > THR and a <= THR:
                    stage = 'accum'
                elif a < -THR and b < -THR:
                    stage = 'decay'
                else:
                    stage = 'na'
                rows.append({
                    'year': year, 'factor': fac, 'date': str(dates[i]),
                    'ic': round(float(ics[i]), 5),
                    'ic20': round(float(a), 5), 'ic60': round(float(b), 5),
                    'stage': stage,
                })
        print(f"{year}: {len(avail)} 因子完成", flush=True)

    df = pl.DataFrame(rows)
    df.write_csv(OUT / 'stages.csv')
    print(f"\n写出 {OUT/'stages.csv'}  ({df.height} 行)", flush=True)

    # 汇总
    summ = {}
    for stage in ['burst', 'accum', 'decay', 'na']:
        sub = df.filter(pl.col('stage') == stage)
        summ[stage] = {
            'n_rows': sub.height,
            'n_factors': sub['factor'].n_unique(),
            'mean_ic': round(float(sub['ic'].mean()), 5) if sub.height else None,
        }
    # 每因子阶段分布（主阶段 = 行数最多）
    per_fac = {}
    for fac, g in df.group_by('factor'):
        cnt = g.group_by('stage').len().sort('len', descending=True)
        dom = cnt['stage'][0] if cnt.height else 'na'
        per_fac[fac[0] if isinstance(fac, tuple) else fac] = {
            'dominant': dom,
            'n_rows': g.height,
            **{s: int(g.filter(pl.col('stage') == s).height) for s in ['burst', 'accum', 'decay', 'na']},
        }
    summ['per_factor'] = per_fac
    (OUT / 'summary.json').write_text(json.dumps(summ, ensure_ascii=False, indent=1))

    print("\n=== 阶段分布 ===")
    for s in ['burst', 'accum', 'decay', 'na']:
        v = summ[s]
        print(f"{s:7s}: {v['n_rows']:7d} 行, {v['n_factors']:4d} 因子, meanIC={v['mean_ic']}")


if __name__ == '__main__':
    main()
