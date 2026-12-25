"""K=25 m30 ICW 的 5 offset 稳健性汇总 — 计算无偏预期 (均值)"""
import json
import numpy as np
import statistics

YS = [2020, 2021, 2022, 2023, 2024, 2025]
# o0 = 无 offset 后缀; o1-o4 = _oN 后缀
SRC = {
    "o0": "/tmp/k25m30_",
    "o1": "/tmp/k25m30_o1_",
    "o2": "/tmp/k25m30_o2_",
    "o3": "/tmp/k25m30_o3_",
    "o4": "/tmp/k25m30_o4_",
}


def chain(prefix):
    ad, an = [], []
    pf = 1e6
    for y in YS:
        ec = json.load(open(f"{prefix}{y}.json"))["equity_curve"]
        d = [e["date"] for e in ec]
        v = [float(e["value"]) for e in ec]
        sc = pf / v[0]
        ad += d
        an += [x * sc for x in v]
        pf = v[-1] * sc
    return ad, np.array(an)


print("=== K=25 m=30 ICW L=60 — 5 offset 稳健性验证 ===")
print("offset  CAGR     最差MDD  Sharpe   正年  2022")
print("-" * 62)
cagrs, mdds, shs, poss, y22s = [], [], [], [], []
for k, p in SRC.items():
    try:
        d, n = chain(p)
    except FileNotFoundError:
        print(f"{k}: 缺数据")
        continue
    r = np.full(len(n), np.nan)
    r[1:] = n[1:] / n[:-1] - 1
    yrs = len(n) / 243
    cagr = (n[-1] / 1e6) ** (1 / yrs) - 1
    dd = n / np.maximum.accumulate(n) - 1
    mdd = dd.min()
    sh = np.nanmean(r[1:]) / np.nanstd(r[1:]) * np.sqrt(243)
    pos = 0
    y2022 = None
    for y in YS:
        idx = [i for i, dt in enumerate(d) if dt.startswith(str(y))]
        cy = np.prod([1 + r[i] for i in idx if not np.isnan(r[i])]) - 1
        if cy > 0:
            pos += 1
        if y == 2022:
            y2022 = cy
    cagrs.append(cagr); mdds.append(mdd); shs.append(sh); poss.append(pos); y22s.append(y2022)
    print(f"{k}     {cagr*100:+6.2f}%  {mdd*100:6.1f}%  {sh:6.3f}   {pos}/6  {y2022*100:+6.1f}%")

if cagrs:
    print("-" * 62)
    print(f"无偏均值 CAGR: {statistics.mean(cagrs)*100:+.2f}%  (最差 {min(cagrs)*100:+.2f}% / 最好 {max(cagrs)*100:+.2f}%)")
    print(f"最差 MDD: {min(mdds)*100:.1f}%")
    print(f"Sharpe 均值: {statistics.mean(shs):.3f}")
    print(f"正年合计: {sum(poss)}/{len(poss)*6}")
    print(f"2022 均值: {statistics.mean(y22s)*100:+.2f}%")
