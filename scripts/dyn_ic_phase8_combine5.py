"""5 相位等权合成分析: 链式拼接各 offset 逐日净值, 等权日度再平衡, 算组合 MDD/Sharpe/CAGR"""
import json
import numpy as np
from datetime import datetime

YS = [2020, 2021, 2022, 2023, 2024, 2025]
OFFS = {"o0": "/tmp/icw_", "o1": "/tmp/o1_", "o2": "/tmp/o2_", "o3": "/tmp/o3_", "o4": "/tmp/o4_"}


def load_curve(prefix, year):
    d = json.load(open(f"{prefix}{year}.json"))
    ec = d["equity_curve"]
    dates = [e["date"] for e in ec]
    vals = [float(e["value"]) for e in ec]
    return dates, vals


def chain(prefix):
    """链式拼接 6 年, 每年净值按上一年的期末续接"""
    all_dates, all_nav = [], []
    prev_final = 1_000_000.0
    for y in YS:
        dates, vals = load_curve(prefix, y)
        # 每年回测起点是 1e6, 归一到上一年的期末
        base = vals[0]
        scale = prev_final / base
        for dt, v in zip(dates, vals):
            all_dates.append(dt)
            all_nav.append(v * scale)
        prev_final = vals[-1] * scale
    return all_dates, np.array(all_nav)


# 各 offset 连续净值
curves = {}
for k, p in OFFS.items():
    d, n = chain(p)
    curves[k] = (d, n)
    print(f"{k}: {len(n)} 交易日, 期末净值 {n[-1]:,.0f} ({(n[-1]/1e6-1)*100:+.1f}%)")

# 对齐日期(取交集, 用 o0 为基准日历)
base_dates = curves["o0"][0]
date_idx = {dt: i for i, dt in enumerate(base_dates)}
navs = {}
for k, (d, n) in curves.items():
    # 每个 offset 的日期应与 o0 高度重合(同一交易日历)
    m = {dt: v for dt, v in zip(d, n)}
    navs[k] = np.array([m.get(dt, np.nan) for dt in base_dates])

# 转日收益
rets = {}
for k, nav in navs.items():
    r = np.full(len(nav), np.nan)
    r[1:] = nav[1:] / nav[:-1] - 1
    rets[k] = r

# 组合日收益 = 5 相位等权均值(忽略 nan)
mat = np.vstack([rets[k] for k in OFFS])
with np.errstate(all="ignore"):
    port_r = np.nanmean(mat, axis=0)
port_r[0] = 0.0

# 组合净值
port_nav = 1e6 * np.cumprod(1 + port_r)

# 指标
total = port_nav[-1] / 1e6 - 1
years = len(port_nav) / 243.0  # 近似年化因子
cagr = (port_nav[-1] / 1e6) ** (1 / years) - 1
dd = port_nav / np.maximum.accumulate(port_nav) - 1
mdd = dd.min()
sharpe = port_r[1:].mean() / port_r[1:].std() * np.sqrt(243)

print(f"\n=== 5 相位等权组合 (日度再平衡) ===")
print(f"交易日: {len(port_nav)}  期末净值: {port_nav[-1]:,.0f}")
print(f"总收益: {total*100:+.1f}%   CAGR: {cagr*100:+.2f}%")
print(f"最差 MDD: {mdd*100:.2f}%   Sharpe: {sharpe:.3f}")
print(f"正年: ", end="")
pos = 0
for y in YS:
    yr_r = [port_r[i] for i, dt in enumerate(base_dates) if dt.startswith(str(y))]
    cy = np.prod([1 + x for x in yr_r]) - 1
    if cy > 0:
        pos += 1
    print(f"{y}:{cy*100:+.1f}%", end=" ")
print(f"\n正年数: {pos}/6")

# 对比单相位
print(f"\n=== 对比 ===")
print(f"单相位 o0 (winner): CAGR 21.85% / MDD -24.0% / Sharpe 0.895")
print(f"单相位均值 (无偏): CAGR 18.53% / MDD -23.6% / Sharpe 0.826")
print(f"5 相位组合:        CAGR {cagr*100:.2f}% / MDD {mdd*100:.1f}% / Sharpe {sharpe:.3f}")
