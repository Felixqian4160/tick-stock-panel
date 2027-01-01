"""第五轮诊断：定位 OOS 回撤、量化上界、暴露规则可用空间。

只读 out/ 缓存（由 scripts/adaptive_lab.py 生成），不写 TSP 数据。
运行: ../backend/.venv/bin/python scripts/r5_diag.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics, simulate  # noqa: E402
from regime_core import HOLD, IS_END, IS_START, OOS_END, OOS_START  # noqa: E402

OUT = BRIDGE / "out"
OFFSETS = (0, 1, 2, 3, 4)


def load():
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    sc = np.load(OUT / "_score_icw_small.npy")
    return ret, dates, sc


def holdings_from_score(score, offset, m_pos):
    ny, ns = score.shape
    hit = np.zeros((ny, ns), dtype=bool)
    for t in range(0, ny - 1):
        if (t - offset) % HOLD != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m_pos]]
        hit[t, top] = True
    return hit


def breadth_series(dates):
    from adaptive_lab import load_all
    _ret, _d, _mkt, breadth = load_all()
    return breadth


def main():
    ret, dates, sc = load()
    breadth = breadth_series(dates)
    # 基线：m50 + breadth(0.55 -> 1.0/0.40)
    cfg_thr, cfg_off, m_pos = 0.55, 0.40, 50
    rows = []
    for k in OFFSETS:
        hit = holdings_from_score(sc, k, m_pos)
        port, _ = simulate(ret, hit, k, HOLD, 10 ** 9, tranche=HOLD)
        br = np.r_[np.nan, breadth[:-1]]
        w = np.where(br > cfg_thr, 1.0, cfg_off)
        dw = np.abs(np.diff(np.r_[1.0, w]))
        port_o = apply_exposure(port, w) - COST_RATE * dw
        mask = (dates >= OOS_START) & (dates <= OOS_END)
        p = port_o[mask]
        nav = np.concatenate([[1.0], np.cumprod(1 + p)])
        peak = np.maximum.accumulate(nav)
        dd = nav / peak - 1
        i = int(np.argmin(dd))
        ddates = dates[mask]
        # 峰值日
        j = int(np.argmax(nav[: i + 1]))
        rows.append({
            "offset": k, "oos_cagr": metrics(port_o, dates, OOS_START, OOS_END)["cagr"],
            "oos_mdd": float(dd.min()), "trough": str(ddates[i - 1]), "peak": str(ddates[max(j - 1, 0)]),
            "vol_ann": float(np.std(p, ddof=1) * np.sqrt(252)),
            "days_to_trough": int(i - j),
        })
        if k == 0:
            np.save(OUT / "_r5_port_base_o0.npy", port_o)
            np.save(OUT / "_r5_w_base_o0.npy", w)
            np.save(OUT / "_r5_breadth.npy", breadth)
            print("OOS 段明细（offset 0）：")
            print(f"  期间 {ddates[0]} ~ {ddates[-1]}  天数 {p.size}")
            print(f"  峰值 {ddates[max(j-1,0)]} → 谷底 {ddates[i-1]}，回撤 {dd.min():.4f}，历时 {i-j} 日")
            # 回撤期暴露分布
            seg = slice(max(j - 1, 0), i)
            print(f"  回撤期平均暴露 {w[mask][seg].mean():.3f} | breadth 均值 {np.nanmean(breadth[mask][seg]):.3f}")
            # 按月收益
            import collections
            mon = collections.OrderedDict()
            for d, v in zip(ddates, p, strict=False):
                mon.setdefault(d[:7], []).append(v)
            print("  月度收益：")
            for mth, vs in mon.items():
                print(f"    {mth} {np.prod(1 + np.array(vs)) - 1:+.4f}")
    print(json.dumps(rows, ensure_ascii=False, indent=2))

    # 上界 1：完美预知（每日知道当日收益符号，亏钱日空仓）——不可实现，仅作上界
    mask = (dates >= OOS_START) & (dates <= OOS_END)
    print("\n上界分析（用基线 offset0 的未加暴露收益）：")
    # 重建未加暴露收益
    hit = holdings_from_score(sc, 0, m_pos)
    raw, _ = simulate(ret, hit, 0, HOLD, 10 ** 9, tranche=HOLD)
    raw_m = raw[mask]
    print(f"  未加暴露 OOS: cagr {metrics(raw, dates, OOS_START, OOS_END)['cagr']:+.4f} "
          f"mdd {metrics(raw, dates, OOS_START, OOS_END)['mdd']:+.4f}")
    # 上界：只在下跌日空仓（完美择时）
    perfect = np.where(raw_m > 0, raw_m, 0.0)
    nav = np.concatenate([[1.0], np.cumprod(1 + perfect)])
    peak = np.maximum.accumulate(nav)
    print(f"  完美择时（跌日空仓）：cagr {nav[-1] ** (252 / perfect.size) - 1:+.4f} mdd {np.min(nav/peak-1):+.4f}")
    # 上界：事后最优常数暴露 alpha（MDD 恰好 8%）
    best: tuple[float, float, float] | None = None
    for a in np.linspace(0.1, 1.0, 91):
        pa = raw_m * a
        nav = np.concatenate([[1.0], np.cumprod(1 + pa)])
        peak = np.maximum.accumulate(nav)
        mdd = float(np.min(nav / peak - 1))
        cagr = float(nav[-1] ** (252 / pa.size) - 1)
        if mdd >= -0.08:
            best = (a, cagr, mdd)
    assert best is not None, "常数缩放在 c<=1 内无法把 MDD 压到 8%"
    print(f"  常数暴露使 MDD=8%：暴露 {best[0]:.2f} → cagr {best[1]:+.4f}（远低于 15%，说明常数缩放不够）")

    # 上界 2：因果 DD 闸门（portfolio drawdown ladder）理论效果
    for dd_a, dd_b, la, lb in [(0.04, 0.06, 0.6, 0.3), (0.05, 0.08, 0.5, 0.2), (0.03, 0.05, 0.5, 0.25)]:
        for k in (0,):
            hit = holdings_from_score(sc, k, m_pos)
            port, _ = simulate(ret, hit, k, HOLD, 10 ** 9, tranche=HOLD)
            br = np.r_[np.nan, breadth[:-1]]
            wb = np.where(br > cfg_thr, 1.0, cfg_off)
            nav_f = np.cumprod(1 + apply_exposure(port, wb))
            peak_f = np.maximum.accumulate(nav_f)
            ddf = np.r_[0.0, (1 - nav_f / np.maximum(peak_f, 1e-9))[:-1]]
            wdd = np.where(ddf > dd_b, lb, np.where(ddf > dd_a, la, 1.0))
            w = np.minimum(wb, wdd)
            dw = np.abs(np.diff(np.r_[1.0, w]))
            port_o = apply_exposure(port, w) - COST_RATE * dw
            mo = metrics(port_o, dates, OOS_START, OOS_END)
            mi = metrics(port_o, dates, IS_START, IS_END)
            print(f"  DD闸 {dd_a}/{dd_b}->{la}/{lb}: IS {mi['cagr']:+.4f}/{mi['mdd']:+.4f} "
                  f"OOS {mo['cagr']:+.4f}/{mo['mdd']:+.4f} Sh {mo['sharpe']:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
