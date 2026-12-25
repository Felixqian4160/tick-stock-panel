#!/usr/bin/env python3
"""R16 四、TV 资产扩展：从 vendor 剩余 123 个「非 Pine 独有特性」的 .pine 中再移植 14 个。

每个函数签名 f(d, n=...) -> (ny, ns) float；全部只用历史数据（见 test_r16_tv_expand.py 的防重绘测试）。
"""
from __future__ import annotations

# ruff: noqa: N806
from pathlib import Path

import numpy as np
import pandas as pd
import tv_indicators as ti

EPS = ti.EPS


def _swv(x, n):
    from numpy.lib.stride_tricks import sliding_window_view
    return sliding_window_view(x, n, axis=0)


def e_adema(d, n=14):
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    ema = c[0].copy()
    for t in range(ny):
        a = 2.0 / (t + 1.0)
        ema = a * c[t] + (1 - a) * ema
        out[t] = ema
    return out


def e_lsma(d, n=14):
    """Least Squares Moving Average：滚动线性回归末端拟合值。"""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    t = np.arange(n, dtype=float)
    tm = t.mean()
    den = ((t - tm) ** 2).sum()
    v = _swv(c, n)  # (ny-n+1, ns, n)
    slope = ((v - v.mean(axis=-1, keepdims=True)) * (t - tm)).sum(axis=-1) / den
    intercept = v.mean(axis=-1) - slope * tm
    out[n - 1:] = intercept + slope * t[-1]
    return out


def e_vhf(d, n=28):
    c = d["close"]
    num = ti.highest(c, n) - ti.lowest(c, n)
    den = pd.DataFrame(np.abs(ti.change(c, 1))).rolling(n, min_periods=n).sum().to_numpy()
    return num / np.maximum(den, EPS)


def e_gapo(d, n=5):
    h, l = d["high"], d["low"]  # noqa: E741
    return np.log(np.maximum(ti.highest(h, n) - ti.lowest(l, n), EPS)) / np.log(max(n, 2))


def e_mgm(d, n=14):
    c = d["close"]
    pos = np.where(c > 0, c, np.nan)
    return np.exp(pd.DataFrame(np.log(pos)).rolling(n, min_periods=n).mean().to_numpy())


def e_rms(d, n=14):
    c = d["close"]
    return np.sqrt(pd.DataFrame(c * c).rolling(n, min_periods=n).mean().to_numpy())


def e_rwi(d, n=14):
    h, l, c = d["high"], d["low"], d["close"]  # noqa: E741
    a = ti.atr(h, l, c, n) * np.sqrt(n)
    hi = (h - ti._shift(l, n)) / np.maximum(a, EPS)
    lo = (ti._shift(h, n) - l) / np.maximum(a, EPS)
    return hi - lo


def e_dwma(d, n=10):
    c = d["close"]
    return ti.wma(ti.wma(c, n), n)


def e_lma(d, n=14):
    c = d["close"]
    return 2.0 * ti.wma(c, n) - ti.sma(c, n)


def e_median(d, n=14):
    return pd.DataFrame(d["close"]).rolling(n, min_periods=n).median().to_numpy()


def e_tma(d, n=20):
    c = d["close"]
    a = int(np.ceil(n / 2))
    b = int(np.floor(n / 2)) + 1
    return ti.sma(ti.sma(c, a), b)


def e_disparity(d, n=14):
    c = d["close"]
    ma = ti.sma(c, n)
    return 100.0 * (c - ma) / np.maximum(ma, EPS)


def e_ac(d, fast=5, slow=34, smooth=5):
    hl2 = (d["high"] + d["low"]) / 2.0
    ao = ti.sma(hl2, fast) - ti.sma(hl2, slow)
    return ao - ti.sma(ao, smooth)


def e_trd(d):
    h, l, c = d["high"], d["low"], d["close"]  # noqa: E741
    mx = np.fmax(np.fmax(h, ti._shift(h, 1)), ti._shift(c, 2))
    mn = np.fmin(np.fmin(l, ti._shift(l, 1)), ti._shift(c, 2))
    return mx - mn



def e_ahma(d, n=9):
    """Ahrens Moving Average: ahma = ahma[1] + (src - (ahma[1] + ahma[n])/2)/n."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    prev = np.zeros(ns)
    for t in range(ny):
        lag = out[t - n] if t - n >= 0 else np.zeros(ns)
        lag = np.where(np.isnan(lag), 0.0, lag)
        prev = prev + (c[t] - (prev + lag) / 2.0) / n
        out[t] = prev
    return out


def e_madb(d, n=20, mult=2.0):
    """Mean Absolute Deviation Bands → 归一化带内位置 (close-basis)/(mult*MAD)."""
    c = d["close"]
    basis = ti.sma(c, n)
    dev = ti.sma(np.abs(c - basis), n)
    den = mult * dev
    return np.where(np.isfinite(den) & (den > 0), (c - basis) / den, np.nan)


def e_distwma(d, n=14):
    """Distance Weighted MA: weight_i = 1 / sum_j |x_i - x_j|."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(c, n, axis=0)      # (ny-n+1, ns, n)
    num = np.zeros(v.shape[:2])
    den = np.zeros(v.shape[:2])
    for i in range(n):
        xi = v[:, :, i]
        dsum = np.zeros_like(xi)
        for j in range(n):
            dsum += np.abs(xi - v[:, :, j])
        w = np.where(dsum > 0, 1.0 / np.maximum(dsum, 1e-300), 0.0)
        num += xi * w
        den += w
    out[n - 1:] = np.where(den > 0, num / np.maximum(den, 1e-300), v.mean(axis=-1))
    return out



def e_cma(d, n=35):
    """Corrected Moving Average (Pine: cma = cmaPrev + k*(sma-cmaPrev), k=max(0,2-1/v3))."""
    c = d["close"]
    sma = ti.sma(c, n)
    v1 = ti.variance(c, n) * (n - 1) / n
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    prev = np.full(ns, np.nan)
    for t in range(ny):
        s = sma[t]
        if not np.isfinite(s).any():
            continue
        cp = np.where(np.isfinite(prev), prev, s)
        v2 = (cp - s) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            v3 = np.where((v1[t] == 0) | (v2 == 0), 1.0, v2 / (v1[t] + v2))
            k = np.maximum(0.0, 2 - 1 / v3)
        cur = cp + k * (s - cp)
        out[t] = cur
        prev = cur
    return out


def _fib_weights(n):
    w = np.zeros(n)
    a, b = 0.0, 1.0
    for i in range(n):
        w[i] = b
        a, b = b, a + b
    return w


def e_fwma(d, n=14):
    """Fibonacci Weighted MA: lag i weight F(n-i)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    w = _fib_weights(n)          # oldest→newest weight = F(1)..F(n)
    v = sliding_window_view(c, n, axis=0)
    out[n - 1:] = (v * w).sum(-1) / w.sum()
    return out


def e_swma_s(d, n=14):
    """Sine Weighted MA: lag i weight sin((i+1)pi/(n+1))."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    w = np.sin(np.arange(1, n + 1) * np.pi / (n + 1))[::-1]   # oldest→newest
    v = sliding_window_view(c, n, axis=0)
    out[n - 1:] = (v * w).sum(-1) / w.sum()
    return out


def e_sewma(d, n=14):
    """Self-Weighted MA: weight_i = src[n+i], sum_i src[i]*src[n+i] / sum_i src[n+i]."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < 2 * n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(c, 2 * n, axis=0)
    num = np.zeros(v.shape[:2])
    den = np.zeros(v.shape[:2])
    for i in range(n):
        s = v[:, :, 2 * n - 1 - i]
        w = v[:, :, n - 1 - i]
        num += w * s
        den += w
    out[2 * n - 1:] = np.where(np.abs(den) > 1e-300, num / den, np.nan)
    return out


def e_mhlma(d, n=14, rng=10):
    """Middle-High-Low MA: mhl = (highest(high,rng)+lowest(low,rng))/2, then EMA(mhl,n)."""
    mhl = (ti.highest(d["high"], rng) + ti.lowest(d["low"], rng)) / 2.0
    return ti.ema(mhl, n)


def e_hema(d, n=20):
    """Holt EMA: hema=(1-a)(hema[1]+b[1])+a*src; b=(1-g)b[1]+g*(hema-hema[1])."""
    c = d["close"]
    ny, ns = c.shape
    a = 2.0 / (n + 1)
    g = a
    out = np.full((ny, ns), np.nan)
    hema = np.zeros(ns)
    b = np.zeros(ns)
    for t in range(ny):
        hp = hema if t > 0 else np.zeros(ns)
        b_prev = b if t > 0 else np.zeros(ns)
        b_for_hema = b_prev if t > 0 else c[t]
        new_hema = (1 - a) * (hp + b_for_hema) + a * c[t]
        new_b = (1 - g) * b_prev + g * (new_hema - hp)
        hema, b = new_hema, new_b
        out[t] = hema
    return out



def e_mhm(d, n=14):
    """Moving Harmonic Mean: length / sum(1/src)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(c, n, axis=0)
    vv = np.where(np.isnan(v), 1.0, v)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = np.where(vv == 0, np.nan, 1.0 / vv).sum(-1)
    out[n - 1:] = np.where(np.isfinite(den) & (np.abs(den) > 1e-300), n / den, np.nan)
    return out


def e_trimean(d, n=14):
    """Trimean: (P25 + 2*median + P75)/4 (nearest-rank percentile)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(c, n, axis=0)
    s = np.sort(v, axis=-1)
    k = [max(0, min(n - 1, int(np.ceil(p / 100.0 * n)) - 1)) for p in (25, 50, 75)]
    q1, med, q3 = s[:, :, k[0]], s[:, :, k[1]], s[:, :, k[2]]
    out[n - 1:] = (q1 + 2.0 * med + q3) / 4.0
    return out


def e_pema(d, n=20):
    """Pentuple EMA: 8*e1 - 28*e2 + 56*e3 - 70*e4 + 56*e5 - 28*e6 + 8*e7 - e8."""
    e = [ti.ema(d["close"], n)]
    for _ in range(7):
        e.append(ti.ema(e[-1], n))
    return 8 * e[0] - 28 * e[1] + 56 * e[2] - 70 * e[3] + 56 * e[4] - 28 * e[5] + 8 * e[6] - e[7]


def e_qma(d, n=14):
    """Quick MA: triangular-ish weights, peak at length/3."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    peak = n / 3.0
    w = np.zeros(n)
    for i in range(1, n + 1):
        w[i - 1] = i / peak if i <= peak else (n + 1 - i) / (n + 1 - peak)
    v = sliding_window_view(c, n, axis=0)
    wv = w[::-1]
    out[n - 1:] = (v * wv).sum(-1) / wv.sum()
    return out


def e_zlema(d, n=14):
    """Zero Lag EMA: ema(src + (src - src[lag]), n), lag = floor((n-1)/2)."""
    c = d["close"]
    lag = (n - 1) // 2
    if lag == 0:
        return ti.ema(c, n)
    shifted = np.full_like(c, np.nan)
    shifted[lag:] = c[:-lag]
    return ti.ema(c + (c - shifted), n)


def e_spma15(d, n=15):
    """Spencer 15-point weighted MA (symmetric weights sum 320)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    w = np.array([-3, -6, -5, 3, 21, 46, 67, 74, 67, 46, 21, 3, -5, -6, -3], float)
    v = sliding_window_view(c, n, axis=0)
    out[n - 1:] = (v * w[::-1]).sum(-1) / w.sum()
    return out



def _rsum(x, n):
    """Rolling sum over n bars (NaN propagates → NaN rows)."""
    from numpy.lib.stride_tricks import sliding_window_view
    ny, ns = x.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    w = sliding_window_view(x, n, axis=0)
    with np.errstate(invalid="ignore"):
        out[n - 1:] = w.sum(-1)
    return out


def e_dosc(d, n=14, fast=5, mid=3, sm=9):
    """Derivative Oscillator: smoothedRSI - sma(smoothedRSI, sm)."""
    s = ti.ema(ti.ema(ti.rsi(d["close"], n), fast), mid)
    return s - ti.sma(s, sm)


def e_didi(d, short=3, med=8, long=20):
    """Didi Index: sma(src,short)/sma(src,med) - sma(src,long)/sma(src,med)."""
    c = d["close"]
    m = ti.sma(c, med)
    return ti.sma(c, short) / m - ti.sma(c, long) / m


def _rvi_orig(x, stdev_len, smooth_len):
    sd = ti.stdev(x, stdev_len)
    ch = ti.change(x, 1)
    up = np.where(np.isnan(ch), np.nan, np.where(ch >= 0, sd, 0.0))
    dn = np.where(np.isnan(ch), np.nan, np.where(ch >= 0, 0.0, sd))
    up_sum = ti.ema(up, smooth_len)
    dn_sum = ti.ema(dn, smooth_len)
    return 100.0 * up_sum / np.maximum(up_sum + dn_sum, 1e-12)


def e_inertia(d, stdev_len=21, rvi_len=14, smooth_len=14):
    """Dorsey Inertia: linreg(avg(rvi(high), rvi(low)), smooth)."""
    r = 0.5 * (_rvi_orig(d["high"], stdev_len, rvi_len) + _rvi_orig(d["low"], stdev_len, rvi_len))
    return r - ti.linreg(r, smooth_len)


def e_tii(d, major=60, minor=30):
    """Trend Intensity Index: 100*posSum/(posSum+negSum) over minor bars."""
    from numpy.lib.stride_tricks import sliding_window_view
    c = d["close"]
    sma = ti.sma(c, major)
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < minor:
        return out
    vc = sliding_window_view(c, minor, axis=0)
    vs = sliding_window_view(sma, minor, axis=0)
    pos = np.where(vc > vs, vc - vs, 0.0)
    neg = np.where(vc > vs, 0.0, vs - vc)
    p = np.nansum(pos, axis=-1)
    n_ = np.nansum(neg, axis=-1)
    den = p + n_
    out[minor - 1:] = np.where(den > 1e-12, 100.0 * p / np.maximum(den, 1e-12), np.nan)
    return out


def e_tdi(d, n=20):
    """Trend Detection Index: |sum(mom)| - (sum(|mom|,2n) - sum(|mom|,n))."""
    m = ti.change(d["close"], n)
    s_n = _rsum(m, n)
    a_n = _rsum(np.abs(m), n)
    a_2n = _rsum(np.abs(m), 2 * n)
    return np.abs(s_n) - (a_2n - a_n)


def e_tpi(d, length=45, powers=10):
    """Total Power Indicator (signed bull-bear count as %): 100*(bullCount-bearCount)/length."""
    e = ti.ema(d["close"], powers)
    bull = (d["high"] - e > 0).astype(float)
    bear = (d["low"] - e < 0).astype(float)
    return 100.0 * (_rsum(bull, length) - _rsum(bear, length)) / length



def _safe_ratio_rsi(up, dn):
    with np.errstate(invalid="ignore", divide="ignore"):
        rs = up / dn
        base = 100.0 - 100.0 / (1.0 + rs)
    out = np.where(dn == 0, 100.0, np.where(up == 0, 0.0, base))
    return np.where(np.isfinite(out), out, np.nan)


def e_rrsi(d, n=14):
    """Rapid RSI: sum(max(chg,0),n) vs sum(max(-chg,0),n)."""
    ch = ti.change(d["close"], 1)
    up = _rsum(np.where(ch > 0, ch, 0.0), n)
    dn = _rsum(np.where(ch < 0, -ch, 0.0), n)
    return _safe_ratio_rsi(up, dn)


def e_rmi(d, n=14, mom_len=3):
    """Relative Momentum Index: RSI on momentum over mom_len."""
    ch = ti.change(d["close"], mom_len)
    up = ti.rma(np.where(ch > 0, ch, 0.0), n)
    dn = ti.rma(np.where(ch < 0, -ch, 0.0), n)
    return _safe_ratio_rsi(up, dn)


def e_sroc(d, roc_len=21, smooth=13):
    """Smoothed Rate of Change: 100*(ma - ma[roc_len])/ma[roc_len]."""
    ma = ti.ema(d["close"], smooth)
    prev = np.full_like(ma, np.nan)
    prev[roc_len:] = ma[:-roc_len]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(prev == 0, 100.0, 100.0 * (ma - prev) / prev)


def e_rosc(d, n=63):
    """Regression Oscillator: 100*(src/linreg - 1)."""
    c = d["close"]
    fit = c - ti.linreg(c, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(fit == 0, 0.0, 100.0 * (c / fit - 1.0))


def e_repulse(d, n=5):
    """Repulse: ema(bullPower,5n) - ema(bearPower,5n)."""
    c = d["close"]
    hh = ti.highest(d["high"], n)
    ll = ti.lowest(d["low"], n)
    op = np.full_like(c, np.nan)
    op[n - 1:] = d["open"][: c.shape[0] - (n - 1)]
    with np.errstate(invalid="ignore", divide="ignore"):
        bull = 100.0 * (3 * c - 2 * ll - op) / c
        bear = 100.0 * (op + 2 * hh - 3 * c) / c
    return ti.ema(bull, 5 * n) - ti.ema(bear, 5 * n)


def e_stiffness(d, ma_len=100, stiff_len=60, smooth=3):
    """Stiffness: ema(100*sum(c>sma-0.2*stdev, stiff_len)/stiff_len, smooth)."""
    c = d["close"]
    bound = ti.sma(c, ma_len) - 0.2 * ti.stdev(c, ma_len)
    cnt = _rsum((c > bound).astype(float), stiff_len)
    return ti.ema(cnt * 100.0 / stiff_len, smooth)


def e_trendscore(d, from_i=11, to_i=20):
    """Trendscore: sum over lags 11..20 of +1 (c >= c[i]) else -1."""
    c = d["close"]
    acc = np.zeros_like(c)
    for i in range(from_i, to_i + 1):
        sh = np.full_like(c, np.nan)
        sh[i:] = c[:-i]
        sh = np.where(np.isnan(sh), 0.0, sh)
        acc += np.where(c >= sh, 1.0, -1.0)
    return acc


def e_rocket_rsi(d, n=10, smooth=8):
    """Rocket RSI: SSF-smoothed momentum → normalized RSI → logit."""
    c = d["close"]
    ny, ns = c.shape
    a1 = np.exp(-1.414 * np.pi / smooth)
    b1 = 2.0 * a1 * np.cos(1.414 * 180.0 / smooth)
    c2 = b1
    c3 = -a1 * a1
    c1 = 1.0 - c2 - c3
    mom = ti.change(c, n - 1)
    ssf = np.zeros((ny, ns))
    lag1 = np.zeros((ny, ns))
    ssf_prev1 = np.zeros(ns)
    ssf_prev2 = np.zeros(ns)
    mom_prev = np.zeros(ns)
    for t in range(ny):
        m = mom[t]
        m1 = np.where(np.isnan(m), 0.0, m)
        mp = mom_prev if t > 0 else np.zeros(ns)
        cur = c1 * (m1 + mp) / 2.0 + c2 * ssf_prev1 + c3 * ssf_prev2
        ssf[t] = cur
        ssf_prev2 = ssf_prev1
        ssf_prev1 = cur
        mom_prev = m1
    _ = lag1
    ch = np.zeros_like(ssf)
    ch[1:] = ssf[1:] - ssf[:-1]
    up = _rsum(np.where(ch > 0, ch, 0.0), n)
    dn = _rsum(np.where(ch > 0, 0.0, np.abs(ch)), n)
    with np.errstate(invalid="ignore", divide="ignore"):
        tmp = np.where((up + dn) != 0, (up - dn) / (up + dn), np.nan)
    prev = np.zeros(ns)
    for tt in range(ny):
        row = tmp[tt]
        fill = np.where(np.isfinite(row), row, prev)
        tmp[tt] = fill
        prev = fill
    tmp = np.clip(tmp, -0.999, 0.999)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = 0.5 * np.log((1 + tmp) / (1 - tmp))
    return out



def e_pwma(d, n=14, power=2):
    """Parabolic Weighted MA: lag i weight (n-i)^power."""
    from numpy.lib.stride_tricks import sliding_window_view
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    w = np.arange(1, n + 1, dtype=float) ** power     # oldest→newest: lag n-1 → 1^p
    v = sliding_window_view(c, n, axis=0)
    out[n - 1:] = (v * w).sum(-1) / w.sum()
    return out


def e_idwma(d, n=14):
    """Inverse Distance WMA: weight_i = sum_j |x_i - x_j| (pairwise distance sum)."""
    from numpy.lib.stride_tricks import sliding_window_view
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    v = sliding_window_view(c, n, axis=0)
    num = np.zeros(v.shape[:2])
    den = np.zeros(v.shape[:2])
    for i in range(n):
        xi = v[:, :, i]
        w = np.zeros_like(xi)
        for j in range(n):
            w += np.abs(xi - v[:, :, j])
        num += np.where(np.isnan(xi), 0.0, xi) * w
        den += w
    out[n - 1:] = np.where(den != 0, num / np.where(den != 0, den, 1.0), v[:, :, -1])
    return out


def e_wmma(d, n=14):
    """Wilder Modified MA = rma(src, n)."""
    return ti.rma(d["close"], n)


def e_shmma(d, n=14):
    """Sharp Modified MA: 3*wma - 2*sma."""
    c = d["close"]
    return 3.0 * ti.wma(c, n) - 2.0 * ti.sma(c, n)


def _hwma_weight(m, j):
    m1, m2, m3 = m + 1.0, m + 2.0, m + 3.0
    j2 = j * j
    m22 = m2 * m2
    num = 315.0 * (m1 * m1 - j2) * (m22 - j2) * (m3 * m3 - j2) * (3.0 * m22 - 11.0 * j2 - 16.0)
    den = 8.0 * m2 * (m22 - 1.0) * (4.0 * m22 - 1.0) * (4.0 * m22 - 9.0) * (4.0 * m22 - 25.0)
    return num / den if den != 0 else 0.0


def e_hwma(d, n=7):
    """Henderson Weighted MA (cubic weight kernel)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    from numpy.lib.stride_tricks import sliding_window_view
    m = (n - 1) / 2.0
    w = np.array([_hwma_weight(m, i - m) for i in range(n)], float)  # lag i (i=0 newest)
    wv = w[::-1]
    v = sliding_window_view(c, n, axis=0)
    out[n - 1:] = (v * wv).sum(-1) / wv.sum()
    return out


def e_mcginley(d, n=14, k=0.6):
    """McGinley Dynamic: md = md[1] + (src-md[1])/(k*n*(src/md[1])^4)."""
    c = d["close"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    prev = c[0].copy()
    out[0] = prev
    for t in range(1, ny):
        with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
            ratio = c[t] / prev
            denom = k * n * ratio ** 4
            cur = prev + (c[t] - prev) / denom
        cur = np.where(np.isfinite(cur), cur, prev)
        out[t] = cur
        prev = cur
    return out


def e_regema(d, n=14, lam=0.5):
    """Regularized EMA: rema=(r1 + a*(src-r1) + lam*(2*r1-r2))/(lam+1)."""
    c = d["close"]
    ny, ns = c.shape
    a = 2.0 / (n + 1.0)
    out = np.full((ny, ns), np.nan)
    prev1 = c[0].copy()
    prev2 = c[0].copy()
    out[0] = prev1
    for t in range(1, ny):
        r1 = prev1
        r2 = prev2
        cur = (r1 + a * (c[t] - r1) + lam * (2 * r1 - r2)) / (lam + 1.0)
        out[t] = cur
        prev2 = prev1
        prev1 = cur
    return out


def e_pvo(d, fast=12, slow=26, sig=9):
    """Percentage Volume Oscillator: 100*(ema(v,fast)-ema(v,slow))/ema(v,slow)."""
    v = d["volume"].astype(float)
    f = ti.ema(v, fast)
    s = ti.ema(v, slow)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(s != 0, 100.0 * (f - s) / s, np.nan)


def e_cog(d, n=10):
    """Center of Gravity Oscillator: -sum(i*src[i-1]) / sum(src[i-1]) on hl2."""
    from numpy.lib.stride_tricks import sliding_window_view
    hl2 = (d["high"] + d["low"]) / 2.0
    ny, ns = hl2.shape
    out = np.full((ny, ns), np.nan)
    if ny < n:
        return out
    w = np.arange(n, 0, -1, dtype=float)     # oldest→newest: lag n-1 weight 1 ... lag0 weight n
    v = sliding_window_view(hl2, n, axis=0)
    num = (v * w).sum(-1)
    den = v.sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        out[n - 1:] = np.where(den != 0, -num / den, np.nan)
    return out


def e_rmta(d, n=14):
    """Recursive Moving Trend Average."""
    c = d["close"]
    ny, ns = c.shape
    a = 2.0 / (n + 1.0)
    out = np.full((ny, ns), np.nan)
    b = np.zeros(ns)
    r = np.zeros(ns)
    for t in range(ny):
        bp = b if t > 0 else c[t]
        bn = (1 - a) * bp + c[t]
        bprev = b if t > 0 else np.zeros(ns)
        rp = r if t > 0 else c[t]
        rn = (1 - a) * rp + a * (c[t] + bn - bprev)
        b, r = bn, rn
        out[t] = r
    return out



def e_asi(d, limit=10000.0):
    """Accumulative Swing Index (Wilder) cumulative sum."""
    h, lo, c, o = d["high"], d["low"], d["close"], d["open"]
    c1 = np.full_like(c, np.nan)
    c1[1:] = c[:-1]
    o1 = np.full_like(c, np.nan)
    o1[1:] = o[:-1]
    hc1 = np.abs(h - c1)
    lc1 = np.abs(lo - c1)
    hl = np.abs(h - lo)
    c1o1 = np.abs(c1 - o1)
    k = np.maximum(hc1, lc1)
    cond1 = hc1 >= np.maximum(lc1, hl)
    cond2 = lc1 >= np.maximum(hc1, hl)
    r = np.where(cond1, hc1 - 0.5 * lc1 + 0.25 * c1o1,
                 np.where(cond2, lc1 - 0.5 * hc1 + 0.25 * c1o1, hl + 0.25 * c1o1))
    with np.errstate(invalid="ignore", divide="ignore"):
        si = 50.0 * ((c - c1 + 0.5 * (c - o) + 0.25 * (c1 - o1)) / r) * k / limit
    return ti.cum(si)


def e_arsi(d, n=14):
    """Asymmetrical RSI: alpha = 1/upCount (or 1/downCount) adaptive smoothing."""
    c = d["close"]
    ny, ns = c.shape
    r = ti.roc(c, 1)
    pos = np.where(r >= 0, r, 0.0)
    neg = np.where(r < 0, -r, 0.0)
    upc = _rsum((r >= 0).astype(float), n)
    dnc = n - upc
    up = np.zeros((ny, ns))
    dn = np.zeros((ny, ns))
    pu = np.zeros(ns)
    pd_ = np.zeros(ns)
    for tt in range(ny):
        ua = np.where(upc[tt] > 0, 1.0 / np.where(upc[tt] > 0, upc[tt], 1.0), 0.0)
        da = np.where(dnc[tt] > 0, 1.0 / np.where(dnc[tt] > 0, dnc[tt], 1.0), 0.0)
        cu = ua * pos[tt] + (1 - ua) * pu
        cd = da * neg[tt] + (1 - da) * pd_
        up[tt] = cu
        dn[tt] = cd
        pu = cu
        pd_ = cd
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where((up + dn) > 0, 100.0 * up / (up + dn), np.nan)


def e_dmi_dyn(d, rsi_len=14, stdev_len=5, ma_len=10, lower=5, upper=30):
    """Dynamic Momentum Index: RSI with adaptive length = clip(round(rsi_len/V))."""
    c = d["close"]
    ny, ns = c.shape
    st = ti.stdev(c, stdev_len)
    with np.errstate(invalid="ignore", divide="ignore"):
        v = st / ti.sma(st, ma_len)
        tt = np.clip(np.round(rsi_len / np.where(v > 0, v, np.nan)), lower, upper)
    tt = np.where(np.isnan(tt), rsi_len, tt)
    ch = ti.change(c, 1)
    up = np.where(ch > 0, ch, 0.0)
    dn = np.where(ch < 0, -ch, 0.0)
    ur = np.zeros((ny, ns))
    dr = np.zeros((ny, ns))
    for t_ in range(1, ny):
        k = tt[t_]
        ur[t_] = ((k - 1) * ur[t_ - 1] + np.where(np.isnan(up[t_]), 0.0, up[t_])) / k
        dr[t_] = ((k - 1) * dr[t_ - 1] + np.where(np.isnan(dn[t_]), 0.0, dn[t_])) / k
    with np.errstate(invalid="ignore", divide="ignore"):
        rs = ur / np.where(dr != 0, dr, np.nan)
    out = np.where(dr == 0, 100.0, np.where(ur == 0, 0.0, 100 - 100 / (1 + rs)))
    return np.where(tt == tt, out, np.nan)


def e_ergodic(d, s1=8, s2=5, sig=5):
    """Ergodic Oscillator: ema(ema(ema(100*tsi,sig),5)) of momentum ts."""
    m = ti.change(d["close"], 1)
    e1 = ti.ema(m, s1)
    e1a = ti.ema(np.abs(m), s1)
    e2 = ti.ema(e1, s2)
    e2a = ti.ema(np.abs(e1a), s2)
    tsi = 100.0 * e2 / np.maximum(e2a, 1e-12)
    signal = ti.ema(tsi, sig)
    return ti.ema(signal, 5)


def e_imi(d, n=14):
    """Intraday Momentum Index (close vs open)."""
    c, o = d["close"], d["open"]
    gain = np.where(c > o, c - o, 0.0)
    loss = np.where(c > o, 0.0, o - c)
    us = _rsum(gain, n)
    ds = _rsum(loss, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where((us + ds) > 0, 100.0 * us / np.where((us + ds) > 0, us + ds, 1.0), np.nan)


def e_pmo(d, first=35, second=20, sig=10):
    """Price Momentum Oscillator (recursive EMA of ROC)."""
    c = d["close"]
    ny, ns = c.shape
    roc = ti.roc(c, 1)
    a1, a2 = 2.0 / first, 2.0 / second
    out = np.zeros((ny, ns))
    m = np.zeros(ns)
    pm = np.zeros(ns)
    for t_ in range(ny):
        r = np.where(np.isnan(roc[t_]), 0.0, roc[t_])
        m = m + (r - m) * a1
        pm = pm + (10.0 * m - pm) * a2
        out[t_] = pm
    return out


def e_smi(d, q=13, r=25, s=2):
    """Stochastic Momentum Index: 100*ema(ema(c-mid,r),s)/(0.5*ema(ema(hh-ll,r),s))."""
    c = d["close"]
    hh = ti.highest(d["high"], q)
    ll = ti.lowest(d["low"], q)
    num = ti.ema(ti.ema(c - 0.5 * (hh + ll), r), s)
    den = 0.5 * ti.ema(ti.ema(hh - ll, r), s)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den != 0, 100.0 * num / np.where(den != 0, den, 1.0), np.nan)


def e_vmacd(d, fast=12, slow=26, sig=9):
    """V-MACD on volume (return line)."""
    v = d["volume"].astype(float)
    line, _signal, _hist = ti.macd(v, fast, slow, sig)
    return line


def e_vwmacd(d, fast=12, slow=26, sig=9):
    """VW-MACD: vwma(close) difference."""
    c = d["close"]
    v = d["volume"].astype(float)
    return ti.vwma(c, v, fast) - ti.vwma(c, v, slow)


def e_rss(d, rsi_len=14, fast=10, slow=40, smooth=5):
    """Relative Spread Strength: rsi(ema(fast)-ema(slow)) smoothed by sma."""
    c = d["close"]
    spread = ti.ema(c, fast) - ti.ema(c, slow)
    return ti.sma(ti.rsi(spread, rsi_len), smooth)


# ── R17 batch A（bands + 简单 oscillators，8 个）─────────────────────────────
def e_kband(d, n=30, reg=20, mult=1.75):
    """Kirshenbaum Bands → (close-basis)/(mult*sqrt(sma((src-linreg)^2,reg)))."""
    c = d["close"]
    resid = ti.linreg(c, reg)
    se = mult * np.sqrt(np.maximum(ti.sma(resid ** 2, reg), 0.0))
    basis = ti.ema(c, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(se) & (se > 0), (c - basis) / se, np.nan)


def e_machan(d, n=20):
    """Moving Average Channel → 通道内位置 (close - sma(low))/(sma(high)-sma(low))."""
    c = d["close"]
    up = ti.sma(d["high"], n)
    lo = ti.sma(d["low"], n)
    den = up - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(den) & (den != 0), (c - lo) / den, np.nan)


def e_starc(d, n=6, mult=1.33):
    """STARC Bands → (close-basis)/(mult*atr)。pine 原文 atr(length) 用 length。"""
    c = d["close"]
    basis = ti.sma(c, n)
    a = ti.atr(d["high"], d["low"], c, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(a) & (a > 0), (c - basis) / (mult * a), np.nan)


def e_ao(d, fast=5, slow=34):
    """Awesome Oscillator: sma(hl2, fast) - sma(hl2, slow)."""
    return ti.ao(d["high"], d["low"], fast, slow)


def e_cmo(d, n=9):
    """Chande Momentum Oscillator."""
    return ti.cmo(d["close"], n)


def e_coppock(d, n=10, long=14, short=11):
    """Coppock Curve: wma(roc(c,long)+roc(c,short), n)."""
    c = d["close"]
    return ti.wma(ti.roc(c, long) + ti.roc(c, short), n)


def e_demarker(d, n=14):
    """DeMarker: sma(demax,n)/(sma(demax,n)+sma(demin,n))."""
    h = d["high"]
    lo = d["low"]
    demax = np.maximum(ti.change(h), 0.0)
    demin = -np.minimum(ti.change(lo), 0.0)
    a = ti.sma(demax, n)
    b = ti.sma(demin, n)
    den = a + b
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(den) & (den > 0), a / den, np.nan)


def e_kri(d, n=14):
    """Kairi Relative Index: 100*(close - sma(close,n))/sma(close,n)."""
    c = d["close"]
    s = ti.sma(c, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(s) & (s != 0), 100.0 * (c - s) / s, np.nan)


# ── R17 batch B（movings 5 个）──────────────────────────────────────────────
def e_dema(d, n=14):
    """DEMA: 2*ema - ema(ema)."""
    e1 = ti.ema(d["close"], n)
    return 2 * e1 - ti.ema(e1, n)


def e_lwma(d, n=14):
    """Linear Weighted MA (= ti.wma)."""
    return ti.wma(d["close"], n)


def e_qema(d, n=20):
    """QEMA: 5*e1 - 10*e2 + 10*e3 - 5*e4 + e5."""
    e = d["close"]
    es = []
    for _ in range(5):
        e = ti.ema(e, n)
        es.append(e)
    return 5 * es[0] - 10 * es[1] + 10 * es[2] - 5 * es[3] + es[4]


_SPMA21_W = np.array([-1, -3, -5, -5, -2, 6, 18, 33, 47, 57, 60,
                      57, 47, 33, 18, 6, -2, -5, -5, -3, -1], dtype=float)


def e_spma21(d):
    """Spencer 21-point MA: 21-tap weighted average (sum of weights=350)."""
    from numpy.lib.stride_tricks import sliding_window_view
    c = d["close"]
    w = _SPMA21_W[::-1]          # window 内 index 0 → t-20; 权重对齐到「当前=60」
    v = sliding_window_view(c, 21, axis=0)
    out = np.full_like(c, np.nan, dtype=float)
    out[20:] = (v * w).sum(axis=-1) / _SPMA21_W.sum()
    return out


def e_t3(d, n=5, factor=0.7):
    """T3 (Tillson): 三次 GD 平滑, GD(x)=ema(x,n)*(1+factor)-ema(ema(x,n),n)*factor."""
    def gd(x):
        e1 = ti.ema(x, n)
        return e1 * (1 + factor) - ti.ema(e1, n) * factor
    return gd(gd(gd(d["close"])))


# ── R17 batch C（movings 5 个）──────────────────────────────────────────────
def e_mnma(d, n=20):
    """McNicholl MA: ((2-alpha)*ema1 - ema2)/(1-alpha), alpha=2/(n+1)."""
    c = d["close"]
    alpha = 2.0 / (n + 1)
    e1 = ti.ema(c, n)
    e2 = ti.ema(e1, n)
    return ((2 - alpha) * e1 - e2) / (1 - alpha)


def e_mhma(d, n=20):
    """Multiple Hull MA (1st leg): wma(2*wma(c,n/2)-wma(c,n), round(sqrt(n)))."""
    c = d["close"]
    h = n // 2
    inner = 2 * ti.wma(c, h) - ti.wma(c, n)
    return ti.wma(inner, round(float(np.sqrt(n))))


def e_rmf(d, median_n=5, lowpass=12):
    """Recursive Median Filter: rmf = alpha*median + (1-alpha)*rmf[1]."""
    c = d["close"]
    med = pd.DataFrame(c).rolling(median_n, min_periods=median_n).median().to_numpy()
    pi = 2 * np.arcsin(1.0)
    arg = 2 * pi / lowpass
    cosv = np.cos(arg)
    al = (cosv + np.sin(arg) - 1) / cosv if cosv != 0 else 0.0
    out = np.full_like(c, np.nan, dtype=float)
    prev = np.zeros(c.shape[1])
    for t in range(c.shape[0]):
        m = med[t]
        cur = al * m + (1 - al) * prev
        cur = np.where(np.isfinite(m), cur, prev)
        out[t] = cur
        prev = cur
    return out


def e_gf(d, n=14, poles=4):
    """Gaussian Filter (poles 1-4), recursive."""
    c = d["close"]
    ny = c.shape[0]
    pi = 2 * np.arcsin(1.0)
    beta = (1 - np.cos(2 * pi / n)) / (2 ** (1.0 / poles) - 1)
    al = -beta + np.sqrt(beta ** 2 + 2 * beta)
    a = 1 - al
    out = np.full_like(c, np.nan, dtype=float)
    for t in range(ny):
        f1 = out[t - 1] if (t - 1 >= 0 and np.isfinite(out[t - 1]).all()) else c[t]
        f2 = out[t - 2] if (t - 2 >= 0 and np.isfinite(out[t - 2]).all()) else f1
        f3 = out[t - 3] if (t - 3 >= 0 and np.isfinite(out[t - 3]).all()) else f2
        f4 = out[t - 4] if (t - 4 >= 0 and np.isfinite(out[t - 4]).all()) else f3
        if poles == 1:
            out[t] = al * c[t] + a * f1
        elif poles == 2:
            out[t] = al ** 2 * c[t] + 2 * a * f1 - a ** 2 * f2
        elif poles == 3:
            out[t] = al ** 3 * c[t] + 3 * a * f1 - 3 * a ** 2 * f2 + a ** 3 * f3
        else:
            out[t] = al ** 4 * c[t] + 4 * a * f1 - 6 * a ** 2 * f2 + 4 * a ** 3 * f3 - a ** 4 * f4
    return out


def e_evwma(d, n=14):
    """Elastic Volume Weighted MA: ev = ((sumV - v)*ev[1] + v*close)/sumV."""
    c = d["close"]
    v = d["volume"].astype(float)
    vs = pd.DataFrame(v).rolling(n, min_periods=n).sum().to_numpy()
    ny, ns = c.shape
    out = np.full_like(c, np.nan, dtype=float)
    prev = np.zeros(ns)
    for t in range(ny):
        s = vs[t]
        with np.errstate(invalid="ignore", divide="ignore"):
            cur = np.where(np.isfinite(s) & (s > 0), ((s - v[t]) * prev + v[t] * c[t]) / s, np.nan)
        cur = np.where(np.isfinite(cur), cur, prev)
        out[t] = cur
        prev = cur
    return out


# ── R17 batch D（movings 4 个）──────────────────────────────────────────────
def e_vidya(d, n=14):
    """VIDYA: alpha=2/(n+1), k=abs(CMO)/100? pine: cmo=(up-dn)/(up+dn) (no *100)."""
    c = d["close"]
    mom = ti.change(c)
    up = pd.DataFrame(np.maximum(mom, 0.0)).rolling(n, min_periods=n).sum().to_numpy()
    dn = pd.DataFrame(np.maximum(-mom, 0.0)).rolling(n, min_periods=n).sum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        cmo = np.abs((up - dn) / (up + dn))
    alpha = 2.0 / (n + 1)
    ny, ns = c.shape
    out = np.full_like(c, np.nan, dtype=float)
    prev = np.zeros(ns)
    for t in range(ny):
        k = alpha * cmo[t]
        k = np.where(np.isfinite(k), k, 0.0)
        cur = c[t] * k + prev * (1 - k)
        cur = np.where(np.isfinite(cur), cur, prev)
        out[t] = cur
        prev = cur
    return out


def e_essf(d, n=15, poles=2):
    """Ehlers Super Smoother Filter (2/3 poles)."""
    c = d["close"]
    ny, ns = c.shape
    pi = 2 * np.arcsin(1.0)
    out = np.full_like(c, np.nan, dtype=float)
    if poles == 2:
        arg = np.sqrt(2.0) * pi / n
        a1 = np.exp(-arg)
        b1 = 2 * a1 * np.cos(arg)
        c2 = b1
        c3 = -(a1 ** 2)
        c1 = 1 - c2 - c3
        for t in range(ny):
            s1 = out[t - 1] if t >= 1 else np.zeros(ns)
            s2 = out[t - 2] if t >= 2 else np.zeros(ns)
            out[t] = c1 * c[t] + c2 * s1 + c3 * s2
    else:
        arg = pi / n
        a1 = np.exp(-arg)
        b1 = 2 * a1 * np.cos(1.738 * arg)
        cc1 = a1 ** 2
        coef2 = b1 + cc1
        coef3 = -(cc1 + b1 * cc1)
        coef4 = cc1 ** 2
        coef1 = 1 - coef2 - coef3 - coef4
        for t in range(ny):
            s1 = out[t - 1] if t >= 1 else np.zeros(ns)
            s2 = out[t - 2] if t >= 2 else np.zeros(ns)
            s3 = out[t - 3] if t >= 3 else np.zeros(ns)
            out[t] = coef1 * c[t] + coef2 * s1 + coef3 * s2 + coef4 * s3
    return out


_FIR_COEF = np.array([1.0, 3.5, 4.5, 3.0, 0.5, -0.5, -1.5])


def e_firf(d):
    """FIR filter: weighted mean of last 7 bars (pine nz 填充首行)."""
    c = d["close"]
    ny = c.shape[0]
    num = np.zeros_like(c, dtype=float)
    for k, co in enumerate(_FIR_COEF):
        xk = c if k == 0 else np.concatenate([np.repeat(c[:1], k, axis=0), c[: ny - k]], axis=0)
        num += co * xk
    return num / _FIR_COEF.sum()


def e_edcf(d, n=14):
    """Ehlers Distance Coefficient Filter (src=hl2): weighted by squared pairwise distance."""
    c = (d["high"] + d["low"]) / 2.0
    num = np.zeros_like(c, dtype=float)
    den = np.zeros_like(c, dtype=float)
    for cnt in range(n):
        a = ti._shift(c, cnt) if cnt > 0 else c          # src[count]
        dist = np.zeros_like(c, dtype=float)
        for lb in range(1, n):
            b = ti._shift(c, cnt + lb)                    # src[count+lookback]
            dist = dist + (a - b) ** 2
        num = num + dist * a
        den = den + dist
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(den) & (den != 0), num / den, np.nan)


# ── R17 batch E（oscillators 5 个）──────────────────────────────────────────
def e_gator(d, jaw=13, teeth=8, lips=5):
    """Gator Oscillator upper = |rma(hl2,jaw) - rma(hl2,teeth)|（去掉 pine offset 位移, 因果）."""
    hl2 = (d["high"] + d["low"]) / 2.0
    return np.abs(ti.rma(hl2, jaw) - ti.rma(hl2, teeth))


def e_rvi(d, sd_len=10, smooth=14):
    """Relative Volatility Index (refined): avg of rvi(high), rvi(low)."""
    def _rvi(src):
        sd = ti.stdev(src, sd_len)
        ch = ti.change(src)
        up = ti.ema(np.where(ch >= 0, sd, 0.0), smooth)
        dn = ti.ema(np.where(ch >= 0, 0.0, sd), smooth)
        return 100.0 * up / (up + dn)
    return (_rvi(d["high"]) + _rvi(d["low"])) / 2.0


def e_rsi_pc(d, n=14):
    """RSI (pinecoders 版, 标准 Wilder RSI)."""
    return ti.rsi(d["close"], n)


def e_stoch_connors_rsi(d, stoch_len=3, k=3, rsi_len=3, ud_len=2, roc_len=100):
    """Stochastic Connors RSI → smaK."""
    c = d["close"]
    ny, ns = c.shape
    ud = np.zeros((ny, ns))
    prev = np.zeros(ns)
    ch = ti.change(c)
    for t in range(ny):
        gt = ch[t] > 0
        lt = ch[t] < 0
        new = np.where(gt, np.where(prev >= 0, prev + 1, 1),
                       np.where(lt, np.where(prev <= 0, prev - 1, -1), 0))
        ud[t] = new
        prev = new
    udrsi = ti.rsi(ud, ud_len)
    r = ti.rsi(c, rsi_len)
    rk = ti.roc(c, 1)
    pr = ti.percentrank(rk, roc_len)
    crsi = (r + udrsi + pr) / 3.0
    hi = ti.highest(crsi, stoch_len)
    lo = ti.lowest(crsi, stoch_len)
    sc = 100.0 * (crsi - lo) / np.maximum(hi - lo, EPS)
    return ti.sma(sc, k)


def e_tlmo(d, ma_len=10, roc_len=5, smooth=5):
    """Tick Line Momentum Oscillator."""
    c = d["close"]
    m = ti.ema(c, ma_len)
    prev_m = np.r_[np.zeros((1, c.shape[1])), m[:-1]]
    expr = np.where(c > prev_m, 1.0, np.where(c < prev_m, -1.0, 0.0))
    cumx = np.nancumsum(expr, axis=0)
    return ti.ema(ti.roc(cumx, roc_len), smooth)


# ── R17 batch F（oscillators 6 个）──────────────────────────────────────────
def e_tcf(d, n=35):
    """Trend Continuation Factor (plusTCF)."""
    c = d["close"]
    ch = ti.change(c)
    pc = np.where(ch > 0, ch, 0.0)
    mc = np.where(ch > 0, 0.0, -ch)
    ny, ns = c.shape
    pcf = np.zeros((ny, ns))
    mcf = np.zeros((ny, ns))
    for t in range(ny):
        pcf[t] = np.where(pc[t] == 0, 0.0, pc[t] + (pcf[t - 1] if t else 0.0))
        mcf[t] = np.where(mc[t] == 0, 0.0, mc[t] + (mcf[t - 1] if t else 0.0))
    s = pd.DataFrame(pc - mcf).rolling(n, min_periods=n).sum().to_numpy()
    return s


def e_ttf(d, n=15):
    """Trend Trigger Factor: 200*(buyPower-sellPower)/(buyPower+sellPower)."""
    c = d["close"]
    hh = ti.highest(c, n)
    ll = ti.lowest(c, n)
    hh_l = np.nan_to_num(ti._shift(hh, n))
    ll_l = np.nan_to_num(ti._shift(ll, n))
    bp = hh - ll_l
    sp = hh_l - ll
    den = bp + sp
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(den) & (den != 0), 200.0 * (bp - sp) / den, np.nan)


def e_pci(d, n=35):
    """Phase Change Index."""
    c = d["close"]
    mom = c - ti._shift(c, n)
    src_len = np.nan_to_num(ti._shift(c, n))
    pos = np.zeros_like(c, dtype=float)
    neg = np.zeros_like(c, dtype=float)
    for i in range(n):
        gradient = src_len + mom * (n - i) / (n - 1)
        dev = (c if i == 0 else ti._shift(c, i)) - gradient
        pos = pos + np.where(dev > 0, dev, 0.0)
        neg = neg + np.where(dev > 0, 0.0, -dev)
    s = pos + neg
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(s) & (s != 0), 100.0 * pos / s, np.nan)


def e_ravi(d, fast=7, slow=65):
    """RAVI: |100*(sma_fast - sma_slow)/sma_slow|."""
    c = d["close"]
    f = ti.sma(c, fast)
    s = ti.sma(c, slow)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.abs(100.0 * (f - s) / s)


def e_swma4(x):
    """pine swma: (x + 2*x[1] + 2*x[2] + x[3]) / 6."""
    return (x + 2 * ti._shift(x, 1) + 2 * ti._shift(x, 2) + ti._shift(x, 3)) / 6.0


def e_nrvi(d, n=10):
    """Normalized Relative Vigor Index: 100*sum(swma(close-open))/sum(swma(high-low))."""
    num = e_swma4(d["close"] - d["open"])
    den = e_swma4(d["high"] - d["low"])
    sn = pd.DataFrame(num).rolling(n, min_periods=n).sum().to_numpy()
    sd = pd.DataFrame(den).rolling(n, min_periods=n).sum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(sd) & (sd != 0), 100.0 * sn / sd, np.nan)


def e_psk(d):
    """Pring Special K."""
    c = d["close"]
    terms = [(10, 10, 1), (10, 15, 2), (10, 20, 3), (15, 30, 4), (50, 40, 1),
             (65, 65, 2), (75, 75, 3), (100, 100, 4), (130, 195, 1), (130, 265, 2),
             (130, 390, 3), (195, 530, 4)]
    out = np.zeros_like(c, dtype=float)
    for roc_n, sma_n, w in terms:
        out = out + ti.sma(ti.roc(c, roc_n), sma_n) * w
    return out


# ── R17 batch G（volume / research / trailing 6 个）─────────────────────────
def e_pvol(d, n=21):
    """% Volume: 100*volume/sma(volume,n)."""
    v = d["volume"].astype(float)
    s = ti.sma(v, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(s) & (s > 0), 100.0 * v / s, np.nan)


def e_accdist(d):
    """Accumulation/Distribution Line (pine accdist): cumsum(((2c-h-l)/(h-l))*v)."""
    h = d["high"]
    lo = d["low"]
    c = d["close"]
    v = d["volume"].astype(float)
    rng = h - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        mf = np.where(rng > 0, ((2 * c - h - lo) / rng) * v, 0.0)
    return np.nancumsum(np.nan_to_num(mf), axis=0)


def e_mom_pc(d, n=7):
    """Momentum (research 脚本): close - close[n]."""
    return ti.mom(d["close"], n)


def e_roc_pc(d, n=7):
    """Rate of Change (research 脚本): 100*(close/close[n]-1)."""
    return ti.roc(d["close"], n)


def e_prank_shim(d, n=14):
    """Percentrank shim (research): 100*count(src >= src[i], i=1..n)/n, src=volume."""
    v = d["volume"].astype(float)
    cnt = np.zeros_like(v, dtype=float)
    for i in range(1, n + 1):
        prev = ti._shift(v, i)
        cnt = cnt + np.where(v >= np.nan_to_num(prev), 1.0, 0.0)
    return 100.0 * cnt / n


def e_nrtr(d, pct=2.0):
    """Nick Rypock Trailing Reverse: 状态机 trend/hp/lp → 返回 nrtr 止损线。"""
    c = d["close"]
    ny, ns = c.shape
    k = pct / 100.0
    trend = np.zeros(ns, dtype=int)
    hp = c[0].copy()
    lp = c[0].copy()
    out = np.full((ny, ns), np.nan)
    for t in range(ny):
        ct = c[t]
        nrtr = np.full(ns, np.nan)
        up = trend >= 0
        # trend>=0 branch
        hp = np.where(up & (ct > hp), ct, hp)
        nrtr = np.where(up, hp * (1 - k), nrtr)
        flip_dn = up & (ct <= nrtr)
        trend = np.where(flip_dn, -1, trend)
        lp = np.where(flip_dn, ct, lp)
        nrtr = np.where(flip_dn, lp * (1 + k), nrtr)
        # trend<0 branch
        dn = trend < 0
        lp = np.where(dn & (ct < lp), ct, lp)
        nrtr = np.where(dn, lp * (1 + k), nrtr)
        flip_up = dn & (ct > nrtr)
        trend = np.where(flip_up, 1, trend)
        hp = np.where(flip_up, ct, hp)
        nrtr = np.where(flip_up, hp * (1 - k), nrtr)
        out[t] = nrtr
    return out


# ── R17 batch H（Ehlers 家族 5 个）──────────────────────────────────────────
def _hp_arg(period, mult=1.0):
    pi = 2 * np.arcsin(1.0)
    arg = 2 * pi / (mult * period * np.sqrt(2))
    cosv = np.cos(arg)
    if cosv == 0:
        return 0.0
    return (cosv + np.sin(arg) - 1) / cosv


def _hp_filter(src, alpha):
    ny, ns = src.shape
    out = np.zeros((ny, ns), dtype=float)
    for t in range(ny):
        s1 = src[t - 1] if t >= 1 else np.zeros(ns)
        s2 = src[t - 2] if t >= 2 else np.zeros(ns)
        h1 = out[t - 1] if t >= 1 else np.zeros(ns)
        h2 = out[t - 2] if t >= 2 else np.zeros(ns)
        out[t] = ((1 - alpha / 2) ** 2 * (src[t] - 2 * s1 + s2)
                  + 2 * (1 - alpha) * h1 - (1 - alpha) ** 2 * h2)
    return out


def _ssf_apply(x, n, poles=2):
    ny, ns = x.shape
    out = np.zeros((ny, ns), dtype=float)
    pi = 2 * np.arcsin(1.0)
    if poles == 2:
        arg = np.sqrt(2.0) * pi / n
        a1 = np.exp(-arg)
        b1 = 2 * a1 * np.cos(arg)
        c2 = b1
        c3 = -(a1 ** 2)
        c1 = 1 - c2 - c3
        for t in range(ny):
            s1 = out[t - 1] if t >= 1 else np.zeros(ns)
            s2 = out[t - 2] if t >= 2 else np.zeros(ns)
            out[t] = c1 * x[t] + c2 * s1 + c3 * s2
    else:
        arg = pi / n
        a1 = np.exp(-arg)
        b1 = 2 * a1 * np.cos(1.738 * arg)
        cc1 = a1 ** 2
        coef2 = b1 + cc1
        coef3 = -(cc1 + b1 * cc1)
        coef4 = cc1 ** 2
        coef1 = 1 - coef2 - coef3 - coef4
        for t in range(ny):
            s1 = out[t - 1] if t >= 1 else np.zeros(ns)
            s2 = out[t - 2] if t >= 2 else np.zeros(ns)
            s3 = out[t - 3] if t >= 3 else np.zeros(ns)
            out[t] = coef1 * x[t] + coef2 * s1 + coef3 * s2 + coef4 * s3
    return out


def e_decycler(d, hp_period=125, k=1.0):
    """Ehlers Decycler Oscillator: 100*k*hp(decycler, hpPeriod, 0.5)/src."""
    c = d["close"]
    hp = _hp_filter(c, _hp_arg(hp_period, 1.0))
    decycler = c - hp
    hp2 = _hp_filter(decycler, _hp_arg(hp_period, 0.5))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(c) & (c != 0), 100.0 * k * hp2 / c, np.nan)


def e_roofing(d, hp_len=48, ssf_len=10, poles=2):
    """Ehlers Roofing Filter."""
    c = d["close"]
    hp = _hp_filter(c, _hp_arg(hp_len, 1.0))
    hp1 = np.r_[np.zeros((1, c.shape[1])), hp[:-1]]
    return _ssf_apply((hp + hp1) / 2.0, ssf_len, poles)


def e_cyber(d, n=14, alpha=0.7):
    """Ehlers Cyber Cycle."""
    c = d["close"]
    s1 = np.r_[np.zeros((1, c.shape[1])), c[:-1]]
    s2 = np.r_[np.zeros((2, c.shape[1])), c[:-2]]
    s3 = np.r_[np.zeros((3, c.shape[1])), c[:-3]]
    smooth = (c + 2 * s1 + 2 * s2 + s3) / 6.0
    return _hp_filter(smooth, alpha)


def e_eli(d, a1=0.25, a2=0.33):
    """Ehlers Leading Indicator (src=hl2)."""
    src = (d["high"] + d["low"]) / 2.0
    ny, ns = src.shape
    lead = np.zeros((ny, ns))
    for t in range(ny):
        p = src[t - 1] if t >= 1 else np.zeros(ns)
        l1 = lead[t - 1] if t >= 1 else np.zeros(ns)
        lead[t] = 2 * src[t] + (a1 - 2) * p + (1 - a1) * l1
    out = np.zeros((ny, ns))
    for t in range(ny):
        o1 = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = a2 * lead[t] + (1 - a2) * o1
    return out


def e_edsma(d, n=40, ssf_len=20):
    """Ehlers Deviation-Scaled MA."""
    c = d["close"]
    zeros = c - ti._shift(c, 2)
    zeros = np.nan_to_num(zeros)
    z1 = np.r_[np.zeros((1, zeros.shape[1])), zeros[:-1]]
    ssf = _ssf_apply((zeros + z1) / 2.0, ssf_len, 2)
    sd = ti.stdev(ssf, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        scaled = np.where(np.isfinite(sd) & (sd != 0), ssf / sd, 0.0)
    alpha = np.abs(scaled) * 5.0 / n
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = alpha[t] * c[t] + (1 - alpha[t]) * prev
    return out


# ── R17 batch I（Ehlers 4 个）───────────────────────────────────────────────
def e_estoch(d, hp_len=48, ssf_len=10, stoch_len=20, poles=2):
    """Ehlers Stochastic: stoch of roofing filter."""
    rf = e_roofing(d, hp_len=hp_len, ssf_len=ssf_len, poles=poles)
    hi = ti.highest(rf, stoch_len)
    lo = ti.lowest(rf, stoch_len)
    den = hi - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(den) & (den != 0), (rf - lo) / den, 0.0)


def e_escc(d, n=14, alpha=0.7):
    """Ehlers Stochastic Cyber Cycle."""
    c = d["close"]
    cyc = e_cyber(d, n=n, alpha=alpha)
    hi = ti.highest(cyc, n)
    lo = ti.lowest(cyc, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        st = np.where(hi - lo != 0, (cyc - lo) / (hi - lo), 0.0)
    s1 = np.r_[np.zeros((1, c.shape[1])), st[:-1]]
    s2 = np.r_[np.zeros((2, c.shape[1])), st[:-2]]
    s3 = np.r_[np.zeros((3, c.shape[1])), st[:-3]]
    return 2 * ((4 * st + 3 * s1 + 2 * s2 + s3) / 10 - 0.5)


def e_espf(d, fast=40, slow=60):
    """Ehlers Super Passband Filter."""
    c = d["close"]
    ny, ns = c.shape
    a1 = 5.0 / fast
    a2 = 5.0 / slow
    out = np.zeros((ny, ns))
    c1 = np.zeros((1, ns))
    for t in range(ny):
        s1 = c[t - 1] if t >= 1 else c1[0]
        e1 = out[t - 1] if t >= 1 else c1[0]
        e2 = out[t - 2] if t >= 2 else c1[0]
        out[t] = ((a1 - a2) * c[t] + (a2 * (1 - a1) - a1 * (1 - a2)) * s1
                  + ((1 - a1) + (1 - a2)) * e1 - (1 - a1) * (1 - a2) * e2)
    return out


def e_tdld(d):
    """Ehlers Triple Delay-Line Detrender (返回 tdld 主值)."""
    src = (d["high"] + d["low"]) / 2.0
    ny, ns = src.shape
    tmp1 = np.zeros((ny, ns))
    tmp2 = np.zeros((ny, ns))
    for t in range(ny):
        t16 = tmp1[t - 6] if t >= 6 else np.zeros(ns)
        tmp1[t] = src[t] + 0.088 * t16
        t16 = tmp1[t - 6] if t >= 6 else np.zeros(ns)
        tt = tmp2[t - 6] if t >= 6 else np.zeros(ns)
        tt12 = tmp2[t - 12] if t >= 12 else np.zeros(ns)
        tmp2[t] = tmp1[t] - t16 + 1.2 * tt - 0.7 * tt12
    tt12 = np.r_[np.zeros((12, ns)), tmp2[:-12]]
    tt6 = np.r_[np.zeros((6, ns)), tmp2[:-6]]
    detrender = tt12 - 2 * tt6 + tmp2

    def _moef(x):
        out = np.zeros((ny, ns))
        for t in range(ny):
            x1 = x[t - 1] if t >= 1 else x[t]
            x2 = x[t - 2] if t >= 2 else x1
            x3 = x[t - 3] if t >= 3 else x2
            m1 = out[t - 1] if t >= 1 else None
            m2 = out[t - 2] if t >= 2 else m1
            base = (0.13785 * (2 * x[t] - x1) + 0.0007 * (2 * x1 - x2)
                    + 0.13785 * (2 * x2 - x3))
            if m1 is None:
                out[t] = base
            else:
                out[t] = base + 1.2103 * m1 - 0.4867 * m2
        return out

    return _moef(detrender)


# ── R17 batch J（movings 3 个）──────────────────────────────────────────────
def e_bf(d, n=14, poles=2):
    """Butterworth Filter (2-pole 默认)."""
    src = d["close"]
    ny, ns = src.shape
    pi = 2 * np.arcsin(1.0)
    out = np.zeros((ny, ns))
    if poles == 2:
        a = np.exp(-np.sqrt(2) * pi / n)
        b = 2 * a * np.cos(np.sqrt(2) * pi / n)
        for t in range(ny):
            s1 = src[t - 1] if t >= 1 else src[t]
            s2 = src[t - 2] if t >= 2 else s1
            f1 = out[t - 1] if t >= 1 else src[t]
            f2 = out[t - 2] if t >= 2 else f1
            out[t] = (b * f1 - a ** 2 * f2 + (1 - b + a ** 2) / 4 * (src[t] + 2 * s1 + s2))
    else:
        a = np.exp(-pi / n)
        b = 2 * a * np.cos(1.738 * pi / n)
        c = a ** 2
        for t in range(ny):
            s1 = src[t - 1] if t >= 1 else src[t]
            s2 = src[t - 2] if t >= 2 else s1
            s3 = src[t - 3] if t >= 3 else s2
            f1 = out[t - 1] if t >= 1 else src[t]
            f2 = out[t - 2] if t >= 2 else f1
            f3 = out[t - 3] if t >= 3 else f2
            out[t] = ((b + c) * f1 - (c + b * c) * f2 + c ** 2 * f3
                      + (1 - b + c) * (1 - c) / 8 * (src[t] + 3 * s1 + 3 * s2 + s3))
    return out


def e_hampel(d, n=14, scale=3.0):
    """Hampel Filter: 中位数 + MAD 截尾."""
    c = d["close"]
    med = pd.DataFrame(c).rolling(n, min_periods=n).median().to_numpy()
    mad = pd.DataFrame(np.abs(c - med)).rolling(n, min_periods=n).median().to_numpy()
    hf = np.where(np.abs(c - med) <= scale * mad, c, med)
    return ti.ema(hf, n)


_FAREY5 = np.array([1.0, 0.8, 0.75, 0.667, 0.6, 0.5, 0.4, 0.333, 0.25, 0.2])


def e_fswma(d):
    """Farey Sequence WMA (order=5)."""
    from numpy.lib.stride_tricks import sliding_window_view
    c = d["close"]
    w = _FAREY5[::-1]
    v = sliding_window_view(c, len(_FAREY5), axis=0)
    out = np.full_like(c, np.nan, dtype=float)
    out[len(_FAREY5) - 1:] = (v * w).sum(axis=-1) / 5.5
    return out


# ── R17 batch K（adaptive movings 4 个）──────────────────────────────────────
def e_arsima(d, n=14):
    """Adaptive RSI Moving Average: alpha=2*|rsi/100-0.5|."""
    c = d["close"]
    al = 2.0 * np.abs(ti.rsi(c, n) / 100.0 - 0.5)
    al = np.nan_to_num(al)
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = al[t] * c[t] + (1 - al[t]) * prev
    return out


def e_bryant(d, n=14, trend=-1.0, max_len=100):
    """Bryant Adaptive MA."""
    c = d["close"]
    mom = np.abs(ti.change(c, n))
    vol = pd.DataFrame(np.abs(ti.change(c))).rolling(n, min_periods=n).sum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        er = np.where(np.isfinite(vol) & (vol != 0), mom / vol, 0.0)
    ver = (er - (2 * er - 1) / 2 * (1 - trend) + 0.5) ** 2
    with np.errstate(invalid="ignore", divide="ignore"):
        vl = np.where(ver > 0, (n - ver + 1) / ver, max_len)
    vl = np.minimum(vl, max_len)
    valpha = 2.0 / (vl + 1)
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else c[t]
        out[t] = valpha[t] * c[t] + (1 - valpha[t]) * prev
    return out


def e_frama(d, n=14):
    """Fractal Adaptive MA."""
    c = d["close"]
    n2 = n // 2
    hh2 = ti.highest(c, n2)
    ll2 = ti.lowest(c, n2)
    hh2_l = np.r_[np.full((n2, c.shape[1]), np.nan), hh2[:-n2]]
    ll2_l = np.r_[np.full((n2, c.shape[1]), np.nan), ll2[:-n2]]
    n1 = (hh2 - ll2) / n2
    nn2 = (hh2_l - ll2_l) / n2
    n3 = (ti.highest(c, n) - ti.lowest(c, n)) / n
    with np.errstate(invalid="ignore", divide="ignore"):
        dd = (np.log(n1 + nn2) - np.log(n3)) / np.log(2.0)
    factor = np.exp(-4.6 * (dd - 1))
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        f = factor[t]
        f = np.where(np.isfinite(f), f, 0.0)
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = f * c[t] + (1 - f) * prev
    return out


def e_apirine(d, n=14, fast=2, slow=30):
    """Apirine Adaptive MA."""
    c = d["close"]
    fa = 2.0 / (fast + 1)
    sa = 2.0 / (slow + 1)
    hh = ti.highest(c, n + 1)
    ll = ti.lowest(c, n + 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mltp = np.where(hh - ll != 0, np.abs(2 * c - ll - hh) / (hh - ll), 0.0)
    ssc = mltp * (fa - sa) + sa
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else c[t]
        out[t] = prev + ssc[t] ** 2 * (c[t] - prev)
    return out


# ── R17 batch L（5 个）──────────────────────────────────────────────────────
def e_aema(d, n=10, hl=10):
    """Apirine Adaptive EMA."""
    c = d["close"]
    hh = ti.highest(c, hl)
    ll = ti.lowest(c, hl)
    mltp1 = 2.0 / (n + 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mltp2 = np.where(hh - ll != 0, np.abs(2 * c - ll - hh) / (hh - ll), 0.0)
    rate = mltp1 * (1 + mltp2)
    sm = ti.sma(c, n)
    ny = c.shape[0]
    out = sm.copy()
    for tt in range(ny):
        prev = out[tt - 1] if tt >= 1 else c[tt]
        out[tt] = np.where(tt <= n, sm[tt], prev + rate[tt] * (c[tt] - prev))
    return out


def e_laguerre(d, alpha=0.7):
    """Laguerre Filter."""
    c = d["close"]
    ny, ns = c.shape
    L0 = np.zeros((ny, ns))
    L1 = np.zeros((ny, ns))
    L2 = np.zeros((ny, ns))
    L3 = np.zeros((ny, ns))
    for t in range(ny):
        p0 = L0[t - 1] if t >= 1 else np.zeros(ns)
        p1 = L1[t - 1] if t >= 1 else np.zeros(ns)
        p2 = L2[t - 1] if t >= 1 else np.zeros(ns)
        p3 = L3[t - 1] if t >= 1 else np.zeros(ns)
        L0[t] = alpha * c[t] + (1 - alpha) * p0
        L1[t] = -(1 - alpha) * L0[t] + p0 + (1 - alpha) * p1
        L2[t] = -(1 - alpha) * L1[t] + p1 + (1 - alpha) * p2
        L3[t] = -(1 - alpha) * L2[t] + p2 + (1 - alpha) * p3
    return (L0 + 2 * L1 + 2 * L2 + L3) / 6.0


def e_iirf(d, n=14):
    """IIR Filter: iirf=a*(src+change(src,lag))+(1-a)*iirf[1]."""
    c = d["close"]
    a = 2.0 / (n + 1)
    lag = int(np.floor(1.0 / a - 1 + 0.5))
    ch = c - ti._shift(c, lag)
    ny, ns = c.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = a * (c[t] + ch[t]) + (1 - a) * prev
    out = np.where(np.isfinite(out), out, np.nan)
    return out


def e_fosc(d, n=14):
    """Forecast Oscillator: 100*(src - linreg_value)/src = 100*resid/src."""
    c = d["close"]
    resid = ti.linreg(c, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(resid) & (c != 0), 100.0 * resid / c, np.nan)


# ── R17 batch M（4 个）──────────────────────────────────────────────────────
def e_lrsi(d, alpha=0.7):
    """Laguerre RSI."""
    c = d["close"]
    lf = e_laguerre(d, alpha=alpha)
    # 需要 L0..L3 单独使用 → 重算
    ny, ns = c.shape
    L0 = np.zeros((ny, ns))
    L1 = np.zeros((ny, ns))
    L2 = np.zeros((ny, ns))
    L3 = np.zeros((ny, ns))
    for t in range(ny):
        p0 = L0[t - 1] if t >= 1 else np.zeros(ns)
        p1 = L1[t - 1] if t >= 1 else np.zeros(ns)
        p2 = L2[t - 1] if t >= 1 else np.zeros(ns)
        p3 = L3[t - 1] if t >= 1 else np.zeros(ns)
        L0[t] = alpha * c[t] + (1 - alpha) * p0
        L1[t] = -(1 - alpha) * L0[t] + p0 + (1 - alpha) * p1
        L2[t] = -(1 - alpha) * L1[t] + p1 + (1 - alpha) * p2
        L3[t] = -(1 - alpha) * L2[t] + p2 + (1 - alpha) * p3
    cu = (np.where(L0 >= L1, L0 - L1, 0) + np.where(L1 >= L2, L1 - L2, 0)
          + np.where(L2 >= L3, L2 - L3, 0))
    cd = (np.where(L0 >= L1, 0, L1 - L0) + np.where(L1 >= L2, 0, L2 - L1)
          + np.where(L2 >= L3, 0, L3 - L2))
    den = cu + cd
    out = np.where(den != 0, cu / np.maximum(den, EPS), 0.0)
    del lf
    return out


def e_sarsi(d, n=14, smooth=21):
    """Self-Adjusting RSI (返回平滑后的 RSI: SMA 21)."""
    r = ti.rsi(d["close"], n)
    return ti.sma(r, smooth)


def e_rainbow(d, n=2, hi=10, lo=10):
    """Rainbow Oscillator (ROSC): 100*(close - avg(10 层 ma))/hlDiff."""
    c = d["close"]
    mas = []
    x = c
    for _ in range(10):
        x = ti.sma(x, n)
        mas.append(x)
    avg = sum(mas) / 10.0
    hld = ti.highest(c, hi) - ti.lowest(c, lo)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(hld != 0, 100.0 * (c - avg) / hld, 0.0)


def e_efdso(d, n=40, ssf_len=20, poles=2):
    """Ehlers Fisherized Deviation-Scaled Oscillator."""
    c = d["close"]
    zeros = c - ti._shift(c, 2)
    zeros = np.nan_to_num(zeros)
    z1 = np.r_[np.zeros((1, c.shape[1])), zeros[:-1]]
    arg = (zeros + z1) / 2.0
    essf = _ssf_apply(arg, ssf_len, poles)
    sd = ti.stdev(essf, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        scaled = np.where(np.isfinite(sd) & (sd != 0), essf / sd, np.nan)
    # 递归补齐: stdev==0 时沿用上一值
    ny, ns = c.shape
    sf = np.zeros((ny, ns))
    for t in range(ny):
        prev = sf[t - 1] if t >= 1 else np.zeros(ns)
        sf[t] = np.where(np.isfinite(scaled[t]), scaled[t], prev)
    out = np.zeros((ny, ns))
    for t in range(ny):
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        ok = np.abs(sf[t]) < 2
        val = 0.5 * np.log(np.maximum((1 + sf[t] / 2) / np.maximum(1 - sf[t] / 2, EPS), EPS))
        out[t] = np.where(ok, val, prev)
    return out


# ── R17 batch N（7 个）──────────────────────────────────────────────────────
def _moef_arr(x):
    ny, ns = x.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        x1 = x[t - 1] if t >= 1 else x[t]
        x2 = x[t - 2] if t >= 2 else x1
        x3 = x[t - 3] if t >= 3 else x2
        base = (0.13785 * (2 * x[t] - x1) + 0.0007 * (2 * x1 - x2)
                + 0.13785 * (2 * x2 - x3))
        if t == 0:
            out[t] = base
        else:
            m2 = out[t - 2] if t >= 2 else out[t - 1]
            out[t] = base + 1.2103 * out[t - 1] - 0.4867 * m2
    return out


def e_oef(d):
    """Ehlers Optimum Elliptic Filter (src=hl2)."""
    src = (d["high"] + d["low"]) / 2.0
    ny, ns = src.shape
    out = np.zeros((ny, ns))
    for t in range(ny):
        s1 = src[t - 1] if t >= 1 else np.zeros(ns)
        s2 = src[t - 2] if t >= 2 else np.zeros(ns)
        o1 = out[t - 1] if t >= 1 else np.zeros(ns)
        o2 = out[t - 2] if t >= 2 else np.zeros(ns)
        out[t] = 0.13785 * src[t] + 0.0007 * s1 + 0.13785 * s2 + 1.2103 * o1 - 0.4867 * o2
    return out


def e_moef(d):
    """Ehlers Modified Optimum Elliptic Filter (src=hl2)."""
    src = (d["high"] + d["low"]) / 2.0
    return _moef_arr(src)


def e_jma(d, n=7, phase=50, power=2):
    """Jurik Moving Average."""
    c = d["close"]
    phase_ratio = 0.5 if phase < -100 else (2.5 if phase > 100 else phase / 100 + 1.5)
    beta = 0.45 * (n - 1) / (0.45 * (n - 1) + 2)
    alpha = beta ** power
    ny, ns = c.shape
    e0 = np.zeros((ny, ns))
    e1 = np.zeros((ny, ns))
    e2 = np.zeros((ny, ns))
    jma = np.zeros((ny, ns))
    for t in range(ny):
        p0 = e0[t - 1] if t >= 1 else np.zeros(ns)
        p1 = e1[t - 1] if t >= 1 else np.zeros(ns)
        p2 = e2[t - 1] if t >= 1 else np.zeros(ns)
        pj = jma[t - 1] if t >= 1 else np.zeros(ns)
        e0[t] = (1 - alpha) * c[t] + alpha * p0
        e1[t] = (c[t] - e0[t]) * (1 - beta) + beta * p1
        e2[t] = (e0[t] + phase_ratio * e1[t] - pj) * (1 - alpha) ** 2 + alpha ** 2 * p2
        jma[t] = e2[t] + pj
    return jma


def e_rmo(d, med_n=5, lowpass=12, highpass=30):
    """Recursive Median Oscillator."""
    c = d["close"]
    med = pd.DataFrame(c).rolling(med_n, min_periods=med_n).median().to_numpy()
    pi = 2 * np.arcsin(1.0)
    a1arg = 2 * pi / lowpass
    a1 = (np.cos(a1arg) + np.sin(a1arg) - 1) / np.cos(a1arg)
    ny, ns = c.shape
    rm = np.zeros((ny, ns))
    for t in range(ny):
        prev = rm[t - 1] if t >= 1 else np.zeros(ns)
        m = med[t]
        rm[t] = np.where(np.isfinite(m), a1 * m + (1 - a1) * prev, prev)
    a2arg = 2 * pi / highpass / np.sqrt(2)
    a2 = (np.cos(a2arg) + np.sin(a2arg) - 1) / np.cos(a2arg)
    rmo = np.zeros((ny, ns))
    for t in range(ny):
        r1 = rm[t - 1] if t >= 1 else np.zeros(ns)
        r2 = rm[t - 2] if t >= 2 else np.zeros(ns)
        o1 = rmo[t - 1] if t >= 1 else np.zeros(ns)
        o2 = rmo[t - 2] if t >= 2 else np.zeros(ns)
        rmo[t] = ((1 - a2 / 2) ** 2 * (rm[t] - 2 * r1 + r2)
                  + 2 * (1 - a2) * o1 - (1 - a2) ** 2 * o2)
    return rmo


def e_ath_drop(d):
    """All-Time High % Drop: 100*(close - cummax(high))/cummax(high)."""
    h = d["high"]
    c = d["close"]
    ath = np.maximum.accumulate(np.where(np.isfinite(h), h, -np.inf), axis=0)
    ath = np.where(np.isfinite(ath), ath, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(ath) & (ath != 0), 100.0 * (c - ath) / ath, np.nan)


def e_ath_days(d):
    """All-Time High Days: barssince(high == cummax(high))."""
    h = d["high"]
    ny, ns = h.shape
    ath = np.maximum.accumulate(np.where(np.isfinite(h), h, -np.inf), axis=0)
    out = np.zeros((ny, ns))
    for t in range(ny):
        cond = np.isfinite(h[t]) & (h[t] >= ath[t])
        prev = out[t - 1] if t >= 1 else np.zeros(ns)
        out[t] = np.where(cond, 0.0, prev + 1.0)
    return out


def e_ytd(d):
    """Year-to-Date % Return（需要 _cache_dates.npy 与 panel 轴一致, 否则全 NaN）."""
    c = d["close"]
    o = d["open"]
    ny, ns = c.shape
    out = np.full((ny, ns), np.nan)
    dp = Path(__file__).resolve().parents[1] / "out" / "_cache_dates.npy"
    if not dp.exists():
        return out
    dates = np.load(dp).astype(str)
    if len(dates) != ny:
        return out
    yr = np.array([x[:4] for x in dates])
    starts = np.flatnonzero(np.r_[True, yr[1:] != yr[:-1]])
    for s in starts:
        e = s + 1
        while e < ny and yr[e] == yr[s]:
            e += 1
        first_open = o[s]
        with np.errstate(invalid="ignore", divide="ignore"):
            out[s:e] = 100.0 * (c[s:e] - first_open) / np.where(first_open != 0, first_open, np.nan)
    return out


# ── R17 batch O（RSX + Laguerre self-adjusting 2 个 id）─────────────────────
def e_rsx(d, n=14):
    """Jurik RSX (oscillators/rsx.pine 与 jurik_rsx.pine 内容相同)."""
    src = (d["high"] + d["low"] + d["close"]) / 3.0
    ny, ns = src.shape
    f18 = 3.0 / (n + 2)
    f20 = 1 - f18
    arrs = {k: np.zeros((ny, ns)) for k in ("f28", "f30", "f38", "f40", "f48", "f50",
                                             "f58", "f60", "f68", "f70", "f78", "f80")}
    prev90 = np.zeros(ns)
    prev88 = np.zeros(ns)
    out = np.full((ny, ns), np.nan)
    f8 = 100.0 * src
    for t in range(ny):
        f10 = f8[t - 1] if t >= 1 else np.zeros(ns)
        v8 = f8[t] - f10
        a = arrs
        a["f28"][t] = f20 * (a["f28"][t - 1] if t >= 1 else 0) + f18 * v8
        a["f30"][t] = f18 * a["f28"][t] + f20 * (a["f30"][t - 1] if t >= 1 else 0)
        vc = a["f28"][t] * 1.5 - a["f30"][t] * 0.5
        a["f38"][t] = f20 * (a["f38"][t - 1] if t >= 1 else 0) + f18 * vc
        a["f40"][t] = f18 * a["f38"][t] + f20 * (a["f40"][t - 1] if t >= 1 else 0)
        v10 = a["f38"][t] * 1.5 - a["f40"][t] * 0.5
        a["f48"][t] = f20 * (a["f48"][t - 1] if t >= 1 else 0) + f18 * v10
        a["f50"][t] = f18 * a["f48"][t] + f20 * (a["f50"][t - 1] if t >= 1 else 0)
        v14 = a["f48"][t] * 1.5 - a["f50"][t] * 0.5
        a["f58"][t] = f20 * (a["f58"][t - 1] if t >= 1 else 0) + f18 * np.abs(v8)
        a["f60"][t] = f18 * a["f58"][t] + f20 * (a["f60"][t - 1] if t >= 1 else 0)
        v18 = a["f58"][t] * 1.5 - a["f60"][t] * 0.5
        a["f68"][t] = f20 * (a["f68"][t - 1] if t >= 1 else 0) + f18 * v18
        a["f70"][t] = f18 * a["f68"][t] + f20 * (a["f70"][t - 1] if t >= 1 else 0)
        v1c = a["f68"][t] * 1.5 - a["f70"][t] * 0.5
        a["f78"][t] = f20 * (a["f78"][t - 1] if t >= 1 else 0) + f18 * v1c
        a["f80"][t] = f18 * a["f78"][t] + f20 * (a["f80"][t - 1] if t >= 1 else 0)
        v20 = a["f78"][t] * 1.5 - a["f80"][t] * 0.5
        f90_ = np.where(prev90 == 0, 1.0, np.where(prev88 <= prev90, prev88 + 1, prev90 + 1))
        f88 = np.where((prev90 == 0) & (n - 1 >= 5), n - 1, 5.0)
        f0 = ((f88 >= f90_) & (f8[t] != f10)).astype(float)
        f90 = np.where((f88 == f90_) & (f0 == 0), 0.0, f90_)
        v4 = np.where((f88 < f90) & (v20 > 0), (v14 / np.maximum(v20, EPS) + 1) * 50, 50.0)
        out[t] = np.clip(v4, 0, 100)
        prev90 = f90
        prev88 = f88
    return out


def e_lrsi_fe(d, fe_len=13):
    """Laguerre RSI (Self-Adjusting Alpha with Fractals Energy)."""
    o = d["open"]
    h = d["high"]
    lo = d["low"]
    c = d["close"]
    ny, ns = c.shape
    c1 = np.r_[np.zeros((1, ns)), c[:-1]]
    oc = (o + c1) / 2.0
    hc = np.maximum(h, c1)
    lc = np.minimum(lo, c1)
    fesrc = (oc + hc + lc + c) / 4.0
    rng = (hc - lc) / np.maximum(ti.highest(h, fe_len) - ti.lowest(lo, fe_len), EPS)
    s = pd.DataFrame(rng).rolling(fe_len, min_periods=fe_len).sum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        fa = np.log(np.maximum(s, EPS)) / np.log(fe_len)
    fa = np.where(np.isfinite(fa), np.clip(fa, 0.0, 1.0), 0.0)
    L0 = np.zeros((ny, ns))
    L1 = np.zeros((ny, ns))
    L2 = np.zeros((ny, ns))
    L3 = np.zeros((ny, ns))
    for t in range(ny):
        al = fa[t]
        p0 = L0[t - 1] if t >= 1 else np.zeros(ns)
        p1 = L1[t - 1] if t >= 1 else np.zeros(ns)
        p2 = L2[t - 1] if t >= 1 else np.zeros(ns)
        p3 = L3[t - 1] if t >= 1 else np.zeros(ns)
        L0[t] = al * fesrc[t] + (1 - al) * p0
        L1[t] = -(1 - al) * L0[t] + p0 + (1 - al) * p1
        L2[t] = -(1 - al) * L1[t] + p1 + (1 - al) * p2
        L3[t] = -(1 - al) * L2[t] + p2 + (1 - al) * p3
    cu = (np.where(L0 >= L1, L0 - L1, 0) + np.where(L1 >= L2, L1 - L2, 0)
          + np.where(L2 >= L3, L2 - L3, 0))
    cd = (np.where(L0 >= L1, 0, L1 - L0) + np.where(L1 >= L2, 0, L2 - L1)
          + np.where(L2 >= L3, 0, L3 - L2))
    den = cu + cd
    return np.where(den != 0, cu / np.maximum(den, EPS), 0.0)


# ── R17 batch P（MESA 1 个；pine 状态机, nz→0 初始化）───────────────────────
def e_mesa(d, fast=0.5, slow=0.05):
    """Ehlers MESA Adaptive MA (MAMA)."""
    src = (d["high"] + d["low"]) / 2.0
    ny, ns = src.shape
    Z = lambda: np.zeros((ny, ns))  # noqa: E731
    sm = Z()
    det = Z()
    I1s = Z()
    Q1s = Z()
    I2s = Z()
    Q2s = Z()
    Res = Z()
    Ims = Z()
    phs = Z()
    mps = Z()
    sps = Z()
    out = Z()

    def comp(arr, tt, mult):
        a = arr[tt]
        a2 = arr[tt - 2] if tt >= 2 else 0.0
        a4 = arr[tt - 4] if tt >= 4 else 0.0
        a6 = arr[tt - 6] if tt >= 6 else 0.0
        return (0.962 * a + 0.5769 * a2 - 0.5769 * a4 - 0.0962 * a6) * mult

    for tt in range(ny):
        mp_prev = mps[tt - 1] if tt >= 1 else np.zeros(ns)
        mpm = 0.075 * mp_prev + 0.54
        s1 = sm[tt - 1] if tt >= 1 else 0.0
        s2 = sm[tt - 2] if tt >= 2 else 0.0
        s3 = sm[tt - 3] if tt >= 3 else 0.0
        sm[tt] = (4 * src[tt] + 3 * s1 + 2 * s2 + s3) / 10.0
        det[tt] = comp(sm, tt, mpm)
        I1 = det[tt - 3] if tt >= 3 else np.zeros(ns)
        I1s[tt] = I1
        Q1 = comp(det, tt, mpm)
        Q1s[tt] = Q1
        jI = comp(I1s, tt, mpm)
        jQ = comp(Q1s, tt, mpm)
        i2 = I1 - jQ
        q2 = Q1 + jI
        i2p = I2s[tt - 1] if tt >= 1 else np.zeros(ns)
        q2p = Q2s[tt - 1] if tt >= 1 else np.zeros(ns)
        I2s[tt] = 0.2 * i2 + 0.8 * i2p
        Q2s[tt] = 0.2 * q2 + 0.8 * q2p
        re = I2s[tt] * i2p + Q2s[tt] * q2p
        im = I2s[tt] * q2p - Q2s[tt] * i2p
        rep = Res[tt - 1] if tt >= 1 else np.zeros(ns)
        imp = Ims[tt - 1] if tt >= 1 else np.zeros(ns)
        Res[tt] = 0.2 * re + 0.8 * rep
        Ims[tt] = 0.2 * im + 0.8 * imp
        with np.errstate(invalid="ignore", divide="ignore"):
            mp = np.where((Res[tt] != 0) & (Ims[tt] != 0),
                          360.0 / np.arctan(Ims[tt] / np.where(Res[tt] != 0, Res[tt], 1.0)),
                          mp_prev)
        mp = np.where(mp > 1.5 * mp_prev, 1.5 * mp_prev, mp)
        mp = np.where(mp < 0.67 * mp_prev, 0.67 * mp_prev, mp)
        mp = np.clip(mp, 6.0, 50.0)
        mps[tt] = 0.2 * mp + 0.8 * mp_prev
        spp = sps[tt - 1] if tt >= 1 else np.zeros(ns)
        sps[tt] = 0.33 * mps[tt] + 0.67 * spp
        with np.errstate(invalid="ignore", divide="ignore"):
            ph = np.where(I1 != 0, np.arctan(Q1 / np.where(I1 != 0, I1, 1.0)), 0.0)
        phs[tt] = ph
        ph_prev = phs[tt - 1] if tt >= 1 else np.zeros(ns)
        dp = ph_prev - ph
        dp = np.where(dp < 1, 1.0, dp)
        al = fast / dp
        al = np.where(al < slow, slow, al)
        mama_prev = out[tt - 1] if tt >= 1 else np.zeros(ns)
        out[tt] = al * src[tt] + (1 - al) * mama_prev
    return out


# ── R17 batch Q（Ehlers Smoothed Adaptive Momentum 1 个）────────────────────
def e_esam(d, n=8, alpha=0.7, poles=3):
    """Ehlers Smoothed Adaptive Momentum."""
    src = d["close"]
    ny, ns = src.shape
    s1 = np.r_[np.zeros((1, ns)), src[:-1]]
    s2 = np.r_[np.zeros((2, ns)), src[:-2]]
    s3 = np.r_[np.zeros((3, ns)), src[:-3]]
    smooth = (src + 2 * s1 + 2 * s2 + s3) / 6.0
    cycle = np.zeros((ny, ns))
    for t in range(ny):
        c1 = cycle[t - 1] if t >= 1 else np.zeros(ns)
        c2 = cycle[t - 2] if t >= 2 else np.zeros(ns)
        sm1 = smooth[t - 1] if t >= 1 else np.zeros(ns)
        sm2 = smooth[t - 2] if t >= 2 else np.zeros(ns)
        cyc = ((1 - alpha / 2) ** 2 * (smooth[t] - 2 * sm1 + sm2)
               + 2 * (1 - alpha) * c1 - (1 - alpha) ** 2 * c2)
        if t < 7:
            cyc = (src[t] - 2 * s1[t] + s2[t]) / 4.0
        cycle[t] = cyc
    # hilbert transform h(x) = 0.0962 x + 0.5769 x[2] - 0.5769 x[4] - 0.0962 x[6]
    def hil(x):
        o = np.zeros_like(x)
        for t in range(ny):
            a = 0.0962 * x[t]
            if t >= 2:
                a = a + 0.5769 * x[t - 2]
            if t >= 4:
                a = a - 0.5769 * x[t - 4]
            if t >= 6:
                a = a - 0.0962 * x[t - 6]
            o[t] = a
        return o
    hs = hil(src)
    inst = np.zeros((ny, ns))
    lkb = np.zeros((ny, ns))
    dp_hist = np.full((5, ns), np.nan)
    for t in range(ny):
        ip_prev = inst[t - 1] if t >= 1 else np.zeros(ns)
        ipm = 0.8 * ip_prev + 0.5
        I1 = cycle[t - 3] if t >= 3 else np.zeros(ns)
        Q1 = hs[t] * ipm
        I1p = cycle[t - 4] if t >= 4 else np.zeros(ns)
        Q1p = hs[t - 1] * (0.8 * (inst[t - 2] if t >= 2 else np.zeros(ns)) + 0.5) if t >= 1 else np.zeros(ns)
        with np.errstate(invalid="ignore", divide="ignore"):
            dp = np.where((Q1 != 0) & (Q1p != 0),
                          (I1 / np.where(Q1 != 0, Q1, 1.0) - I1p / np.where(Q1p != 0, Q1p, 1.0))
                          / (1 + I1 * I1p / np.where((Q1 != 0) & (Q1p != 0), Q1 * Q1p, 1.0)),
                          0.0)
        dp = np.clip(dp, 0.1, 1.1)
        dp_hist[t % 5] = dp
        mdd = np.nanmedian(dp_hist, axis=0)
        dc = np.where(mdd == 0, 15.0, 2 * np.arcsin(1.0) / np.where(mdd != 0, mdd, 1.0) + 0.5)
        inst[t] = 0.33 * dc + 0.67 * ip_prev
        lb_prev = lkb[t - 1] if t >= 1 else np.zeros(ns)
        lkb[t] = 0.15 * inst[t] + 0.85 * lb_prev
        lb = np.floor(lkb[t] - 1).astype(int)
        lb = np.maximum(lb, 0)
        idx = np.arange(ns)
        mom = src[t] - src[np.maximum(t - lb, 0), idx]
        if t == 0:
            mom = src[0] - src[0]
        # 写入临时矩阵, 最后统一 SSF
        if t == 0:
            momm = np.full((ny, ns), np.nan)
        momm[t] = mom
    return _ssf_apply(np.nan_to_num(momm), n, poles)


# ── R17 batch R（HalfTrend 1 个）────────────────────────────────────────────
def e_halftrend(d, amplitude=2, dev_mult=2.0):
    """HalfTrend (返回 ht = trend==0 ? up : down)."""
    h = d["high"]
    lo = d["low"]
    c = d["close"]
    ny, ns = c.shape
    atr2 = ti.atr(h, lo, c, 100) / 2.0
    _dev = dev_mult * atr2  # (保留占位: dev 仅用于 atrHigh/atrLow 未输出)
    highma = ti.sma(h, amplitude)
    lowma = ti.sma(lo, amplitude)
    from numpy.lib.stride_tricks import sliding_window_view
    vh = sliding_window_view(h, amplitude, axis=0)
    vl = sliding_window_view(lo, amplitude, axis=0)
    oh = np.argmax(vh, axis=-1)
    ol = np.argmin(vl, axis=-1)
    col = np.arange(ns)
    trend = np.zeros(ns)
    next_trend = np.zeros(ns)
    max_low = lo[0].copy()
    min_high = h[0].copy()
    up = np.full(ns, np.nan)
    down = np.full(ns, np.nan)
    prev_trend = np.full(ns, np.nan)
    prev_up = np.full(ns, np.nan)
    prev_down = np.full(ns, np.nan)
    out = np.full((ny, ns), np.nan)
    for tt in range(ny):
        ct = c[tt]
        if tt >= amplitude - 1:
            kh = amplitude - 1 - oh[tt - amplitude + 1]
            kl = amplitude - 1 - ol[tt - amplitude + 1]
            hprice = h[tt - kh, col]
            lprice = lo[tt - kl, col]
        else:
            hprice = h[tt]
            lprice = lo[tt]
        low1 = lo[tt - 1] if tt >= 1 else lo[tt]
        high1 = h[tt - 1] if tt >= 1 else h[tt]
        m1 = next_trend == 1
        max_low = np.where(m1, np.maximum(lprice, max_low), max_low)
        cond = m1 & (highma[tt] < max_low) & (ct < low1)
        trend = np.where(cond, 1.0, trend)
        next_trend = np.where(cond, 0.0, next_trend)
        min_high = np.where(cond, hprice, min_high)
        e1 = ~m1
        min_high = np.where(e1, np.minimum(hprice, min_high), min_high)
        cond2 = e1 & (lowma[tt] > min_high) & (ct > high1)
        trend = np.where(cond2, 0.0, trend)
        next_trend = np.where(cond2, 1.0, next_trend)
        max_low = np.where(cond2, lprice, max_low)
        # trend==0 branch
        tr0 = trend == 0
        flip_down = tr0 & ~np.isnan(prev_trend) & (prev_trend != 0)
        up_new = np.where(flip_down,
                          np.where(np.isnan(prev_down), down, prev_down),
                          np.where(np.isnan(prev_up), max_low, np.maximum(max_low, prev_up)))
        up = np.where(tr0, up_new, up)
        # trend==1 branch
        tr1 = trend == 1
        flip_up = tr1 & ~np.isnan(prev_trend) & (prev_trend != 1)
        down_new = np.where(flip_up,
                            np.where(np.isnan(prev_up), up, prev_up),
                            np.where(np.isnan(prev_down), min_high, np.minimum(min_high, prev_down)))
        down = np.where(tr1, down_new, down)
        out[tt] = np.where(tr0, up, down)
        prev_trend = trend.copy()
        prev_up = up.copy()
        prev_down = down.copy()
    return out


EXPANDED = {
    "exp_adema": (e_adema, "Alpha-Decreasing EMA", {}),
    "exp_lsma": (e_lsma, "Least Squares MA", {"n": 14}),
    "exp_vhf": (e_vhf, "Vertical Horizontal Filter", {"n": 28}),
    "exp_gapo": (e_gapo, "Gopalakrishnan Range Index", {"n": 5}),
    "exp_mgm": (e_mgm, "Moving Geometric Mean", {"n": 14}),
    "exp_rms": (e_rms, "Moving Quadratic Mean (RMS)", {"n": 14}),
    "exp_rwi": (e_rwi, "Random Walk Index (hi-lo)", {"n": 14}),
    "exp_dwma": (e_dwma, "Double Weighted MA", {"n": 10}),
    "exp_lma": (e_lma, "Leo Moving Average", {"n": 14}),
    "exp_median": (e_median, "Moving Median", {"n": 14}),
    "exp_tma": (e_tma, "Triangular MA", {"n": 20}),
    "exp_disparity": (e_disparity, "Disparity Index", {"n": 14}),
    "exp_ac": (e_ac, "Accelerator Oscillator", {"fast": 5, "slow": 34, "smooth": 5}),
    "exp_trd": (e_trd, "True Range Double", {}),
    "exp_ahma": (e_ahma, "Ahrens Moving Average", {"n": 9}),
    "exp_madb": (e_madb, "Mean Absolute Deviation Bands", {"n": 20, "mult": 2.0}),
    "exp_distwma": (e_distwma, "Distance Weighted MA", {"n": 14}),
    "exp_cma": (e_cma, "Corrected MA", {"n": 35}),
    "exp_fwma": (e_fwma, "Fibonacci Weighted MA", {"n": 14}),
    "exp_swma_s": (e_swma_s, "Sine Weighted MA", {"n": 14}),
    "exp_sewma": (e_sewma, "Self Weighted MA", {"n": 14}),
    "exp_mhlma": (e_mhlma, "Middle High Low MA", {"n": 14, "rng": 10}),
    "exp_hema": (e_hema, "Holt EMA", {"n": 20}),
    "exp_mhm": (e_mhm, "Moving Harmonic Mean", {"n": 14}),
    "exp_trimean": (e_trimean, "Trimean", {"n": 14}),
    "exp_pema": (e_pema, "Pentuple EMA", {"n": 20}),
    "exp_qma": (e_qma, "Quick MA", {"n": 14}),
    "exp_zlema": (e_zlema, "Zero Lag EMA", {"n": 14}),
    "exp_spma15": (e_spma15, "Spencer 15-Point MA", {"n": 15}),
    "exp_dosc": (e_dosc, "Derivative Oscillator", {"n": 14}),
    "exp_didi": (e_didi, "Didi Index", {}),
    "exp_inertia": (e_inertia, "Dorsey Inertia", {}),
    "exp_tii": (e_tii, "Trend Intensity Index", {}),
    "exp_tdi": (e_tdi, "Trend Detection Index", {"n": 20}),
    "exp_tpi": (e_tpi, "Total Power Indicator", {}),
    "exp_rrsi": (e_rrsi, "Rapid RSI", {"n": 14}),
    "exp_rmi": (e_rmi, "Relative Momentum Index", {"n": 14}),
    "exp_sroc": (e_sroc, "Smoothed Rate of Change", {}),
    "exp_rosc": (e_rosc, "Regression Oscillator", {"n": 63}),
    "exp_repulse": (e_repulse, "Repulse", {}),
    "exp_stiff": (e_stiffness, "Stiffness Indicator", {}),
    "exp_tscore": (e_trendscore, "Trendscore", {}),
    "exp_rocket": (e_rocket_rsi, "Rocket RSI", {"n": 10, "smooth": 8}),
    "exp_pwma": (e_pwma, "Parabolic WMA", {"n": 14, "power": 2}),
    "exp_idwma": (e_idwma, "Inverse Distance WMA", {"n": 14}),
    "exp_wmma": (e_wmma, "Wilder Modified MA", {"n": 14}),
    "exp_shmma": (e_shmma, "Sharp Modified MA", {"n": 14}),
    "exp_hwma": (e_hwma, "Henderson WMA", {"n": 7}),
    "exp_mcginley": (e_mcginley, "McGinley Dynamic", {"n": 14}),
    "exp_regema": (e_regema, "Regularized EMA", {"n": 14}),
    "exp_pvo": (e_pvo, "Percentage Volume Oscillator", {}),
    "exp_cog": (e_cog, "Center of Gravity Oscillator", {"n": 10}),
    "exp_rmta": (e_rmta, "Recursive Moving Trend Average", {"n": 14}),
    "exp_asi": (e_asi, "Accumulative Swing Index", {}),
    "exp_arsi": (e_arsi, "Asymmetrical RSI", {"n": 14}),
    "exp_dmidyn": (e_dmi_dyn, "Dynamic Momentum Index", {}),
    "exp_ergodic": (e_ergodic, "Ergodic Oscillator", {}),
    "exp_imi": (e_imi, "Intraday Momentum Index", {"n": 14}),
    "exp_pmo": (e_pmo, "Price Momentum Oscillator", {}),
    "exp_smi": (e_smi, "Stochastic Momentum Index", {}),
    "exp_vmacd": (e_vmacd, "V-MACD", {}),
    "exp_vwmacd": (e_vwmacd, "VW-MACD", {}),
    "exp_rss": (e_rss, "Relative Spread Strength", {}),
    "exp_kband": (e_kband, "Kirshenbaum Bands (band position)", {"n": 30, "reg": 20, "mult": 1.75}),
    "exp_machan": (e_machan, "Moving Average Channel (position)", {"n": 20}),
    "exp_starc": (e_starc, "STARC Bands (band position)", {"n": 6, "mult": 1.33}),
    "exp_ao": (e_ao, "Awesome Oscillator", {"fast": 5, "slow": 34}),
    "exp_cmo": (e_cmo, "Chande Momentum Oscillator", {"n": 9}),
    "exp_coppock": (e_coppock, "Coppock Curve", {"n": 10, "long": 14, "short": 11}),
    "exp_demarker": (e_demarker, "DeMarker", {"n": 14}),
    "exp_kri": (e_kri, "Kairi Relative Index", {"n": 14}),
    "exp_dema": (e_dema, "Double EMA", {"n": 14}),
    "exp_lwma": (e_lwma, "Linear Weighted MA", {"n": 14}),
    "exp_qema": (e_qema, "Quadruple EMA", {"n": 20}),
    "exp_spma21": (e_spma21, "Spencer 21-Point MA", {}),
    "exp_t3": (e_t3, "T3 Moving Average", {"n": 5, "factor": 0.7}),
    "exp_mnma": (e_mnma, "McNicholl Moving Average", {"n": 20}),
    "exp_mhma": (e_mhma, "Multiple Hull MA (1st)", {"n": 20}),
    "exp_rmf": (e_rmf, "Recursive Median Filter", {"median_n": 5, "lowpass": 12}),
    "exp_gf": (e_gf, "Gaussian Filter", {"n": 14, "poles": 4}),
    "exp_evwma": (e_evwma, "Elastic Volume Weighted MA", {"n": 14}),
    "exp_vidya": (e_vidya, "VIDYA", {"n": 14}),
    "exp_essf": (e_essf, "Ehlers Super Smoother Filter", {"n": 15, "poles": 2}),
    "exp_firf": (e_firf, "FIR Filter", {}),
    "exp_edcf": (e_edcf, "Ehlers Distance Coefficient Filter", {"n": 14}),
    "exp_gator": (e_gator, "Gator Oscillator (upper)", {}),
    "exp_rvi": (e_rvi, "Relative Volatility Index", {}),
    "exp_rsi_pc": (e_rsi_pc, "RSI (pinecoders)", {"n": 14}),
    "exp_scrsi": (e_stoch_connors_rsi, "Stochastic Connors RSI (K)", {}),
    "exp_tlmo": (e_tlmo, "Tick Line Momentum Oscillator", {}),
    "exp_tcf": (e_tcf, "Trend Continuation Factor (+TCF)", {"n": 35}),
    "exp_ttf": (e_ttf, "Trend Trigger Factor", {"n": 15}),
    "exp_pci": (e_pci, "Phase Change Index", {"n": 35}),
    "exp_ravi": (e_ravi, "RAVI", {"fast": 7, "slow": 65}),
    "exp_nrvi": (e_nrvi, "Normalized Relative Vigor Index", {"n": 10}),
    "exp_psk": (e_psk, "Pring Special K", {}),
    "exp_pvol": (e_pvol, "% Volume", {"n": 21}),
    "exp_accdist": (e_accdist, "Accumulation/Distribution Line", {}),
    "exp_mom_pc": (e_mom_pc, "Momentum (research)", {"n": 7}),
    "exp_roc_pc": (e_roc_pc, "Rate of Change (research)", {"n": 7}),
    "exp_prank_shim": (e_prank_shim, "Percentrank shim (research)", {"n": 14}),
    "exp_nrtr": (e_nrtr, "Nick Rypock Trailing Reverse", {"pct": 2.0}),
    "exp_decycler": (e_decycler, "Ehlers Decycler Oscillator", {"hp_period": 125, "k": 1.0}),
    "exp_roofing": (e_roofing, "Ehlers Roofing Filter", {"hp_len": 48, "ssf_len": 10, "poles": 2}),
    "exp_cyber": (e_cyber, "Ehlers Cyber Cycle", {"n": 14, "alpha": 0.7}),
    "exp_eli": (e_eli, "Ehlers Leading Indicator", {"a1": 0.25, "a2": 0.33}),
    "exp_edsma": (e_edsma, "Ehlers Deviation-Scaled MA", {"n": 40, "ssf_len": 20}),
    "exp_estoch": (e_estoch, "Ehlers Stochastic", {}),
    "exp_escc": (e_escc, "Ehlers Stochastic Cyber Cycle", {}),
    "exp_espf": (e_espf, "Ehlers Super Passband Filter", {"fast": 40, "slow": 60}),
    "exp_tdld": (e_tdld, "Ehlers Triple Delay-Line Detrender", {}),
    "exp_bf": (e_bf, "Butterworth Filter", {"n": 14, "poles": 2}),
    "exp_hampel": (e_hampel, "Hampel Filter", {"n": 14, "scale": 3.0}),
    "exp_fswma": (e_fswma, "Farey Sequence WMA (order5)", {}),
    "exp_arsima": (e_arsima, "Adaptive RSI MA", {"n": 14}),
    "exp_bama": (e_bryant, "Bryant Adaptive MA", {"n": 14}),
    "exp_frama": (e_frama, "Fractal Adaptive MA", {"n": 14}),
    "exp_aama": (e_apirine, "Apirine Adaptive MA", {"n": 14}),
    "exp_aema": (e_aema, "Apirine Adaptive EMA", {"n": 10, "hl": 10}),
    "exp_laguerre": (e_laguerre, "Laguerre Filter", {"alpha": 0.7}),
    "exp_iirf": (e_iirf, "IIR Filter", {"n": 14}),
    "exp_rmf_osc": (e_rmf, "Recursive Median Filter (movings 版)", {}),
    "exp_fosc": (e_fosc, "Forecast Oscillator", {"n": 14}),
    "exp_dcf2": (e_edcf, "Distance Coefficient Filter (movings 版)", {"n": 14}),
    "exp_lrsi": (e_lrsi, "Laguerre RSI", {"alpha": 0.7}),
    "exp_sarsi": (e_sarsi, "Self-Adjusting RSI (SMA 平滑)", {"n": 14, "smooth": 21}),
    "exp_rainbow": (e_rainbow, "Rainbow Oscillator", {"n": 2, "hi": 10, "lo": 10}),
    "exp_efdso": (e_efdso, "Ehlers Fisherized Deviation-Scaled Oscillator", {}),
    "exp_oef": (e_oef, "Ehlers Optimum Elliptic Filter", {}),
    "exp_moef": (e_moef, "Ehlers Modified Optimum Elliptic Filter", {}),
    "exp_jma": (e_jma, "Jurik Moving Average", {"n": 7, "phase": 50, "power": 2}),
    "exp_rmo": (e_rmo, "Recursive Median Oscillator", {}),
    "exp_ath_drop": (e_ath_drop, "All-Time High % Drop", {}),
    "exp_ath_days": (e_ath_days, "All-Time High Days", {}),
    "exp_ytd": (e_ytd, "YTD % Return", {}),
    "exp_rsx": (e_rsx, "Jurik RSX", {"n": 14}),
    "exp_jurik_rsx": (e_rsx, "Jurik RSX (jurik_rsx.pine, 与 rsx 同内容)", {"n": 14}),
    "exp_lrsi_fe": (e_lrsi_fe, "Laguerre RSI (self-adjusting alpha, fractals energy)", {}),
    "exp_mesa": (e_mesa, "Ehlers MESA Adaptive MA (MAMA)", {"fast": 0.5, "slow": 0.05}),
    "exp_esam": (e_esam, "Ehlers Smoothed Adaptive Momentum", {"n": 8, "alpha": 0.7, "poles": 3}),
    "exp_halftrend": (e_halftrend, "HalfTrend (ht)", {"amplitude": 2, "dev_mult": 2.0}),
}

def run(fn, d, params):
    if params:
        return fn(d, **params)
    return fn(d)
