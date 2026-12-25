"""T3: IDIO20 在 TSP 的可行性 — 用 uf_gith_idiovola_clmx 近似，算 IC。"""
import polars as pl
import numpy as np
from pathlib import Path

PROJ = Path('/media/felix/f/quant/tsp/tick-stock-panel')
FAC = 'uf_gith_idiovola_clmx'

def scan_cols(year):
    p = PROJ / f'data/factor_values/{year}.parquet'
    if not p.exists():
        return []
    return pl.scan_parquet(p).collect_schema().names()


print("=" * 70)
print("T3  IDIO 因子在 TSP 数据上的可用性")
print("=" * 70)

# 1. 覆盖率
print("\n--- 1. 覆盖率（2018-2024）---")
print("年     行数     null数     null%     均值        标准差")
for y in range(2018, 2025):
    p = PROJ / f'data/factor_values/{y}.parquet'
    if not p.exists():
        print(f"{y}   文件不存在")
        continue
    cols = scan_cols(y)
    if FAC not in cols:
        print(f"{y}   无该因子列")
        continue
    d = pl.read_parquet(p, columns=[FAC])
    n = d.height
    nn = d[FAC].null_count()
    v = d[FAC].drop_nulls()
    print(f"{y}  {n:7d}  {nn:7d}  {nn/n*100:6.2f}%  {v.mean():10.6f}  {v.std():10.6f}")

# 2. 与收益的相关性（IC）：横截面 rank corr
print("\n--- 2. IC（横截面 Spearman，未来 20 日）---")
for y in [2020, 2022, 2024]:
    p = PROJ / f'data/factor_values/{y}.parquet'
    if not p.exists():
        continue
    cols = scan_cols(y)
    datecol = 'trade_date' if 'trade_date' in cols else 'date'
    need = [datecol, 'symbol', FAC, 'close']
    need = [c for c in need if c in cols]
    if len(need) < 4:
        print(f"{y}  缺列: 有 {[c for c in ['trade_date','date','symbol',FAC,'close'] if c in cols]}")
        continue
    d = pl.read_parquet(p, columns=need).sort([ 'symbol', datecol])
    # 每股票算 fwd20
    d = d.with_columns(
        (pl.col('close').shift(-20).over('symbol') / pl.col('close') - 1).alias('fwd20')
    ).drop_nulls(['fwd20', FAC])

    ics = []
    for dt, g in d.group_by(datecol):
        if g.height < 50:
            continue
        r1 = g[FAC].rank()
        r2 = g['fwd20'].rank()
        if r1.std() == 0 or r2.std() == 0:
            continue
        ic = float(np.corrcoef(r1.to_numpy(), r2.to_numpy())[0, 1])
        if np.isfinite(ic):
            ics.append(ic)
    if ics:
        arr = np.array(ics)
        print(f"{y}  天数 {len(arr):4d}  mean IC {arr.mean():+.4f}  std {arr.std():.4f}  "
              f"IR {arr.mean()/arr.std() if arr.std()>0 else 0:+.3f}  正比例 {(arr>0).mean()*100:.1f}%")

print("\n" + "=" * 70)
print("说明：旧策略 V16/V17 的 IDIO20 = 20日特质波动率（剔除市场beta后的残差波动），")
print("      本项目只有 uf_gith_idiovola_clmx（GitHub 移植版），定义可能不同。")
print("      若 IC 不显著或无单调性，不能直接替代。")
print("=" * 70)
