#!/usr/bin/env python3
"""R15：27 个社区开源 Pine 脚本（GPL-3.0，pinecoders/tradingview-pinescript-indicators）
→ numpy 向量化实现（同一个 (ny, ns) 契约）。

每个函数签名 f(d, **params)，d = {"open","high","low","close","volume",...}。
公式按 vendor 快照里的 .pine 源码逐行翻译（文件见 vendor/tradingview/...）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import tv_indicators as ti

EPS = ti.EPS


def c_dema(d, n=14):
    e1 = ti.ema(d["close"], n)
    return 2.0 * e1 - ti.ema(e1, n)


def c_alma(d, n=9):
    return ti.alma(d["close"], n, 0.85, 6.0)


def c_lwma(d, n=14):
    return ti.wma(d["close"], n)


def c_ao(d, fast=5, slow=34):
    return ti.ao(d["high"], d["low"], fast, slow)


def c_cmo(d, n=9):
    return ti.cmo(d["close"], n)


def c_coppock(d, n=10, l1=14, l2=11):
    return ti.wma(ti.roc(d["close"], l1) + ti.roc(d["close"], l2), n)


def c_demarker(d, n=14):
    demax = np.maximum(ti.change(d["high"], 1), 0.0)
    demin = -np.minimum(ti.change(d["low"], 1), 0.0)
    a = ti.sma(demax, n)
    b = ti.sma(demin, n)
    return a / np.maximum(a + b, EPS)


def c_kairi(d, n=14):
    ma = ti.sma(d["close"], n)
    return 100.0 * (d["close"] - ma) / np.maximum(ma, EPS)


def c_ppo(d, fast=12, slow=26, sig=9):
    return ti.ppo(d["close"], fast, slow, sig)[0]


def c_pgo(d, n=14):
    return ti.pgo(d["close"], d["high"], d["low"], n)


def c_damping(d, n=5):
    s = ti.sma(d["high"] - d["low"], n)
    return ti._shift(s, 1) / np.maximum(ti._shift(s, 6), EPS)


def c_natr(d, n=14):
    return 100.0 * ti.atr(d["high"], d["low"], d["close"], n) / np.maximum(d["close"], EPS)


def c_volratio(d, n=14):
    hi = np.maximum(ti.highest(d["high"], n), ti._shift(d["close"], n + 1))
    lo = np.minimum(ti.lowest(d["low"], n), ti._shift(d["close"], n + 1))
    return ti.tr(d["high"], d["low"], d["close"]) / np.maximum(hi - lo, EPS)


def c_mayer(d, n=200):
    return d["close"] / np.maximum(ti.sma(d["close"], n), EPS)


def c_klinger(d, fast=34, slow=55, sig=13):
    h, l, c, v = d["high"], d["low"], d["close"], d["volume"]  # noqa: E741
    hlc3 = (h + l + c) / 3.0
    mom = ti.change(hlc3, 1)
    dm = h - l
    ny, ns = c.shape
    trend = np.zeros(ns)
    cm = np.zeros(ns)
    prev_dm = np.zeros(ns)
    vf = np.zeros((ny, ns))
    for t in range(ny):
        mt = np.where(np.isfinite(mom[t]), mom[t], 0.0)
        tr = np.where(mt > 0, 1.0, np.where(mt < 0, -1.0, trend))
        dmt = np.where(np.isfinite(dm[t]), dm[t], 0.0)
        cm = np.where(tr == trend, cm + dmt, dmt + prev_dm)
        trend = tr
        prev_dm = dmt
        vf[t] = np.where(cm != 0, 100.0 * np.nan_to_num(v[t]) * trend
                         * np.abs(2.0 * dmt / np.maximum(cm, EPS) - 1.0), 0.0)
    return ti.ema(vf, fast) - ti.ema(vf, slow)


def c_nvi(d, initial=100.0):
    c, v = d["close"], d["volume"]
    dv = ti.change(v, 1)
    ny, ns = c.shape
    out = np.full((ny, ns), initial)
    cur = np.full(ns, initial)
    for t in range(1, ny):
        ratio = c[t] / np.maximum(c[t - 1], EPS)
        cur = np.where(np.isfinite(dv[t]) & (dv[t] < 0) & np.isfinite(ratio), cur * ratio, cur)
        out[t] = cur
    return out


def c_pvi(d, initial=100.0):
    c, v = d["close"], d["volume"]
    dv = ti.change(v, 1)
    ny, ns = c.shape
    out = np.full((ny, ns), initial)
    cur = np.full(ns, initial)
    for t in range(1, ny):
        ratio = c[t] / np.maximum(c[t - 1], EPS)
        cur = np.where(np.isfinite(dv[t]) & (dv[t] > 0) & np.isfinite(ratio), cur * ratio, cur)
        out[t] = cur
    return out


def c_pvt(d):
    c, v = d["close"], d["volume"]
    r = ti.change(c, 1) / np.maximum(ti._shift(c, 1), EPS)
    x = np.where(np.isfinite(r) & np.isfinite(v), v * r, 0.0)
    return np.cumsum(x, axis=0)


def c_netvol(d):
    return np.sign(ti.change(d["close"], 1)) * np.where(np.isnan(d["volume"]), 0.0, d["volume"])


def c_kurtosis(d, mom_len=3, fast=66, slow=3):
    c = d["close"]
    k = ti.change(c, mom_len) - ti.change(ti._shift(c, 1), mom_len)
    fk = ti.ema(k, fast)
    fsk = ti.sma(fk, slow)
    return fk - fsk


def _kendall(x, y, n=20):
    """滚动 Kendall tau（close vs volume，同一标的两序列；原脚本是跨品种，已披露适配）。"""
    xw = np.lib.stride_tricks.sliding_window_view(x, n, axis=0)
    yw = np.lib.stride_tricks.sliding_window_view(y, n, axis=0)
    tot = np.zeros(xw.shape[:2])
    for i in range(n):
        for j in range(i + 1, n):
            tot = tot + np.sign(xw[..., i] - xw[..., j]) * np.sign(yw[..., i] - yw[..., j])
    out = np.full(x.shape, np.nan)
    out[n - 1:] = tot / (n * (n - 1) / 2)
    return out


def c_kendall(d, n=20):
    x = d["close"]
    y = np.where(np.isnan(d["volume"]), 0.0, d["volume"])
    xw = np.lib.stride_tricks.sliding_window_view(x, n, axis=0)
    yw = np.lib.stride_tricks.sliding_window_view(y, n, axis=0)
    tot = np.zeros(xw.shape[:2])
    for i in range(n):
        for j in range(i + 1, n):
            tot = tot + np.sign(xw[..., i] - xw[..., j]) * np.sign(yw[..., i] - yw[..., j])
    out = np.full(x.shape, np.nan)
    out[n - 1:] = tot / (n * (n - 1) / 2)
    return out


def c_mad(d, n=14):
    return ti.dev(d["close"], n)


def c_accel_bands(d, n=20, factor=0.001):
    h, l, c = d["high"], d["low"], d["close"]  # noqa: E741
    mult = 4000.0 * factor * (h - l) / np.maximum(h + l, EPS)
    up = ti.sma(h * (1.0 + mult), n)
    lo = ti.sma(l * (1.0 - mult), n)
    basis = ti.sma(c, n)
    return (c - basis) / np.maximum(up - lo, EPS)


def c_iqr_bands(d, n=14, mult=1.5):
    c = d["close"]
    q1 = pd.DataFrame(c).rolling(n, min_periods=n).quantile(0.25).to_numpy()
    q3 = pd.DataFrame(c).rolling(n, min_periods=n).quantile(0.75).to_numpy()
    return (c - q1) / np.maximum(q3 - q1, EPS)


def c_zscore(d, n=14):
    return (d["close"] - ti.sma(d["close"], n)) / np.maximum(ti.stdev(d["close"], n), EPS)


def c_ulcer(d, n=14, smooth=14):
    return ti.ulcer(d["close"], n)


def _mnma(src, n):
    alpha = 2.0 / (n + 1.0)
    e1 = ti.ema(src, n)
    e2 = ti.ema(e1, n)
    return ((2.0 - alpha) * e1 - e2) / max(1.0 - alpha, EPS)


def c_vortex_bands(d, n=20, mult=2.0):
    hlc3 = (d["high"] + d["low"] + d["close"]) / 3.0
    basis = _mnma(hlc3, n)
    dv = mult * _mnma(hlc3 - basis, n)
    return (d["close"] - basis) / np.maximum(np.abs(dv), EPS)


COMMUNITY = {
    "c_dema": (c_dema, "Double Exponential Moving Average (DEMA)"),
    "c_alma": (c_alma, "Arnaud Legoux Moving Average (ALMA)"),
    "c_lwma": (c_lwma, "Linear Weighted Moving Average (LWMA)"),
    "c_ao": (c_ao, "Awesome Oscillator (AO)"),
    "c_cmo": (c_cmo, "Chande Momentum Oscillator (CMO)"),
    "c_coppock": (c_coppock, "Coppock Curve"),
    "c_demarker": (c_demarker, "DeMarker"),
    "c_kairi": (c_kairi, "Kairi Relative Index"),
    "c_ppo": (c_ppo, "Percentage Price Oscillator (PPO)"),
    "c_pgo": (c_pgo, "Pretty Good Oscillator (PGO)"),
    "c_damping": (c_damping, "Damping Index"),
    "c_natr": (c_natr, "Normalized Average True Range (NATR)"),
    "c_volratio": (c_volratio, "Volatility Ratio"),
    "c_mayer": (c_mayer, "Mayer Multiple"),
    "c_klinger": (c_klinger, "Klinger Volume Oscillator (KVO)"),
    "c_nvi": (c_nvi, "Negative Volume Index (NVI)"),
    "c_pvi": (c_pvi, "Positive Volume Index (PVI)"),
    "c_pvt": (c_pvt, "Price Volume Trend (PVT)"),
    "c_netvol": (c_netvol, "Net Volume"),
    "c_kurtosis": (c_kurtosis, "Kurtosis Indicator"),
    "c_kendall": (c_kendall, "Kendall Rank Correlation Coefficient"),
    "c_mad": (c_mad, "Mean Absolute Deviation (MAD)"),
    "c_accel_bands": (c_accel_bands, "Acceleration Bands"),
    "c_iqr_bands": (c_iqr_bands, "Interquartile Range Bands"),
    "c_zscore": (c_zscore, "Z-Score"),
    "c_ulcer": (c_ulcer, "Ulcer Index"),
    "c_vortex_bands": (c_vortex_bands, "Vortex Bands"),
}
