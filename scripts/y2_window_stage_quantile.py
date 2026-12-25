"""Y2: 窗口 × 阶段 × 分位段 三维表。

验证 H3: 爆发期(burst)因子 30-60% 优于 top10%; 蓄势期(accum) top10 可能更优。
窗口归属用池文件；阶段来自 Y0 的 stages.csv（按 date+factor 关联）。
"""
import json
import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path('/media/felix/f/quant/tsp/tick-stock-panel')
BASE = PROJ / 'data/research/multiperiod_funnel_20261121'
OUT = BASE / 'Y2_window_stage_quantile'
OUT.mkdir(parents=True, exist_ok=True)

POOLS = {
    'L3':  BASE / 'l3_opt_thr07_k12_pools_2014_2026_full_data.json',
    'L12': BASE / 'L3_multi_period_pools_20261123/lb12_k12_pools.json',
    'L24': BASE / 'l24k12_year_pools.json',
}


def pool_map(path):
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
    stages = pl.read_csv(BASE / 'Y0_factor_stages/stages.csv')
    curves = pl.read_csv(BASE / 'Y1_quantile_curves/curves.csv')
    print(f"stages {stages.height} 行, curves {curves.height} 行", flush=True)

    # 关联 stages（date 是 str，factor）
    stages2 = stages.select(['date', 'factor', 'stage', 'ic20', 'ic60'])
    curves2 = curves.select(['year', 'date', 'factor', 'bucket', 'mean_fwd'])
    j = curves2.join(stages2, on=['date', 'factor'], how='inner')
    print(f"关联后 {j.height} 行", flush=True)
    if j.height == 0:
        print("WARN: 关联为空，检查 date 格式")
        print(stages2.head(2))
        print(curves2.head(2))
        return

    # 三维聚合: stage × bucket × [window membership]
    pools = {k: pool_map(v) for k, v in POOLS.items()}
    rows = []
    for win, pm in pools.items():
        sub = j.filter(pl.col('factor').is_in(list(pm.keys())))
        if sub.height == 0:
            continue
        agg = (sub.group_by(['stage', 'bucket'])
                  .agg([pl.col('mean_fwd').mean().alias('avg_fwd'),
                        pl.col('mean_fwd').std().alias('std_fwd'),
                        pl.len().alias('n')]))
        for r in agg.iter_rows(named=True):
            rows.append({'window': win, **r})

    out = pl.DataFrame(rows)
    out.write_csv(OUT / 'matrix.csv')
    print(f"\n写出 matrix.csv ({out.height} 行)", flush=True)

    # H3 检验: burst 下 mid3060 vs top10; accum 下 top10 vs mid3060
    print("\n=== 三维表（avg_fwd %/20d）===")
    for win in ['L3', 'L12', 'L24']:
        sub = out.filter(pl.col('window') == win)
        if sub.height == 0:
            continue
        print(f"\n[{win}]")
        print(f"{'stage':8s} {'top10':>10s} {'mid3060':>10s} {'bot10':>10s} {'mid-top':>10s}")
        for st in ['burst', 'accum', 'decay', 'na']:
            g = sub.filter(pl.col('stage') == st)
            if g.height == 0:
                continue
            v = {r['bucket']: r['avg_fwd'] for r in g.iter_rows(named=True)}
            top = v.get('top10'); mid = v.get('mid3060'); bot = v.get('bot10')
            d = (mid - top) if (top is not None and mid is not None) else None
            print(f"{st:8s} {top*100 if top else 0:9.4f}% {mid*100 if mid else 0:9.4f}% "
                  f"{bot*100 if bot else 0:9.4f}% {d*100 if d is not None else 0:+9.4f}pp")

    # H3 判定
    print("\n=== H3 判定 ===")
    for win in ['L3', 'L12', 'L24']:
        sub = out.filter(pl.col('window') == win)
        if sub.height == 0:
            continue
        for st, hypo in [('burst', 'mid>top'), ('accum', 'top>mid')]:
            g = sub.filter(pl.col('stage') == st)
            v = {r['bucket']: r['avg_fwd'] for r in g.iter_rows(named=True)}
            top = v.get('top10'); mid = v.get('mid3060')
            if top is None or mid is None:
                continue
            if hypo == 'mid>top':
                ok = mid > top
                print(f"  {win}/{st}: mid {mid*100:.4f}% vs top {top*100:.4f}% → "
                      f"{'✅ mid更优' if ok else '❌ top更优'} (Δ{(mid-top)*100:+.4f}pp)")
            else:
                ok = top > mid
                print(f"  {win}/{st}: top {top*100:.4f}% vs mid {mid*100:.4f}% → "
                      f"{'✅ top更优' if ok else '❌ mid更优'} (Δ{(top-mid)*100:+.4f}pp)")

    # 同时输出样本量
    print("\n=== 样本量（n rows）===")
    for win in ['L3', 'L12', 'L24']:
        sub = out.filter(pl.col('window') == win)
        if sub.height == 0:
            continue
        print(f"[{win}] " + ", ".join(
            f"{r['stage']}/{r['bucket']}={r['n']}"
            for r in sub.filter(pl.col('bucket') == 'top10').iter_rows(named=True)))


if __name__ == '__main__':
    main()
