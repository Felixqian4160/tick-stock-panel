#!/usr/bin/env python3
"""R15：TradingView 指标（ta.* / 经典）→ numpy 向量化实现。

统一契约（防重绘 / 除零 / A股）：
  - 输入输出均为 (ny, ns) float64：axis=0 = 时间（升序），NaN = 缺失（na）。
  - 所有 rolling 用 min_periods=n（前 n-1 行为 NaN，暖机期不编信号）。
  - 任何「上一个交易日收盘才可得」的量（信号派生）不得含当日未来信息：
    约定指标值在 t 日收盘算出 → 由调用方用于 t+1（= 强制 shift(1)）。
  - 除零保护：所有分母 np.maximum(denom, 1e-8)。
  - A股适配（在 tv_strategies / 评估层落实）：涨跌停日不可开仓（|ret|>=9.5%），
    停牌（NaN）不交易、收益 0；T+1（买入当日不可卖）。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as swv

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"
EPS = 1e-8


# ══════════════════ 数据载入 ══════════════════

def load_ohlcv() -> dict[str, np.ndarray]:
    """从 TSP factor_values（只读）加载 OHLCV → (ny, ns) 数组（带 npz 缓存）。"""
    cache = OUT / "_tv_ohlcv.npz"
    if cache.exists():
        z = np.load(cache)
        return {k: z[k] for k in z.files}

    import polars as pl
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    ny, ns = dates.size, len(syms)
    d64 = np.array([np.datetime64(str(d)) for d in dates])
    su = np.sort(np.array(syms)).astype("<U9")
    spos = np.argsort(np.array(syms))
    cols = ["open", "high", "low", "close", "volume", "amount"]
    arrs = {c: np.full((ny, ns), np.nan) for c in cols}
    for y in range(2019, 2027):
        p = HERE.parent / "data" / "factor_values" / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", *cols])
        d_ = df["date"].to_numpy().astype("datetime64[D]")
        s_ = df["symbol"].to_numpy().astype("<U9")
        ii = np.clip(np.searchsorted(d64, d_), 0, d64.size - 1)
        jj = np.clip(np.searchsorted(su, s_), 0, su.size - 1)
        ok0 = (d64[ii] == d_) & (su[jj] == s_)
        for c in cols:
            v = df[c].to_numpy().astype(float)
            ok = ok0 & np.isfinite(v)
            arrs[c][ii[ok], spos[jj[ok]]] = v[ok]
    np.savez_compressed(cache, **arrs)
    return arrs


# ══════════════════ 基础算子 ══════════════════

def _f(x):
    return pd.DataFrame(x)


def sma(x, n=20):
    return _f(x).rolling(n, min_periods=n).mean().to_numpy()


def ema(x, n=20):
    return _f(x).ewm(span=n, adjust=False).mean().to_numpy()


def rma(x, n=14):  # Wilder's smoothing = ewm(alpha=1/n)
    return _f(x).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()


def wma(x, n=20):
    w = np.arange(1, n + 1, dtype=float)
    w /= w.sum()
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    v = swv(x, n, axis=0)
    out[n - 1:] = np.nansum(v * w, axis=-1)
    return out


def stdev(x, n=20):
    return _f(x).rolling(n, min_periods=n).std(ddof=1).to_numpy()


def variance(x, n=20):
    return _f(x).rolling(n, min_periods=n).var(ddof=1).to_numpy()


def highest(x, n=20):
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    out[n - 1:] = np.nanmax(swv(x, n, axis=0), axis=-1)
    return out


def lowest(x, n=20):
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    out[n - 1:] = np.nanmin(swv(x, n, axis=0), axis=-1)
    return out


def _shift(x, n=1):
    out = np.full_like(x, np.nan, dtype=float)
    if n < x.shape[0]:
        out[n:] = x[:-n]
    return out


def change(x, n=1):
    return x - _shift(x, n)


def mom(x, n=10):
    return x - _shift(x, n)


def roc(x, n=9):
    return 100.0 * (x / np.maximum(np.abs(_shift(x, n)), EPS) - 1.0)


def crossover(a, b):
    """ta.crossover：a 上穿 b（用前一根的差）→ bool 矩阵。"""
    pa, pb = _shift(a), _shift(b)
    return (a > b) & (pa <= pb)


def crossunder(a, b):
    pa, pb = _shift(a), _shift(b)
    return (a < b) & (pa >= pb)


def vwma(x, vol, n=20):
    num = _f(x * vol).rolling(n, min_periods=n).sum().to_numpy()
    den = _f(vol).rolling(n, min_periods=n).sum().to_numpy()
    return num / np.maximum(den, EPS)


def cum(x):
    return np.nancumsum(np.where(np.isnan(x), 0.0, x), axis=0)


# ══════════════════ 具体指标 ══════════════════

def tr(high, low, close):
    pc = _shift(close)
    return np.maximum(high - low, np.maximum(np.abs(high - pc), np.abs(low - pc)))


def atr(high, low, close, n=14):
    return rma(tr(high, low, close), n)


def rsi(close, n=14):
    d = change(close, 1)
    up = np.where(d > 0, d, 0.0)
    dn = np.where(d < 0, -d, 0.0)
    rs = rma(up, n) / np.maximum(rma(dn, n), EPS)
    return 100.0 - 100.0 / (1.0 + rs)


def macd(close, fast=12, slow=26, sig=9):
    line = ema(close, fast) - ema(close, slow)
    signal = ema(line, sig)
    return line, signal, line - signal


def bb(close, n=20, mult=2.0):
    mid = sma(close, n)
    sd = stdev(close, n)
    return mid + mult * sd, mid, mid - mult * sd


def bbw(close, n=20, mult=2.0):
    up, mid, lo = bb(close, n, mult)
    return (up - lo) / np.maximum(np.abs(mid), EPS)


def dmi(high, low, close, di_len=14, adx_len=14):
    up = change(high, 1)
    dn = -change(low, 1)
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr_ = rma(tr(high, low, close), di_len)
    pdi = 100.0 * rma(pdm, di_len) / np.maximum(tr_, EPS)
    ndi = 100.0 * rma(ndm, di_len) / np.maximum(tr_, EPS)
    dx = 100.0 * np.abs(pdi - ndi) / np.maximum(pdi + ndi, EPS)
    return pdi, ndi, rma(dx, adx_len)


def stoch(high, low, close, k=14, d=3):
    ll = lowest(low, k)
    hh = highest(high, k)
    kk = 100.0 * (close - ll) / np.maximum(hh - ll, EPS)
    return kk, sma(kk, d)


def cci(high, low, close, n=20):
    tp = (high + low + close) / 3.0
    ma = sma(tp, n)
    dv = dev(tp, n)
    return (tp - ma) / np.maximum(0.015 * dv, EPS)


def obv(close, volume):
    d = np.sign(change(close, 1))
    d = np.where(np.isnan(d), 0.0, d)
    v = np.where(np.isnan(volume), 0.0, volume)
    return np.cumsum(d * v, axis=0)


def mfi(high, low, close, volume, n=14):
    tp = (high + low + close) / 3.0
    mf = tp * np.where(np.isnan(volume), 0.0, volume)
    d = change(tp, 1)
    pos = np.where(d > 0, mf, 0.0)
    neg = np.where(d < 0, mf, 0.0)
    ps = _f(pos).rolling(n, min_periods=n).sum().to_numpy()
    ns_ = _f(neg).rolling(n, min_periods=n).sum().to_numpy()
    mr = ps / np.maximum(ns_, EPS)
    return 100.0 - 100.0 / (1.0 + mr)


def wpr(high, low, close, n=14):
    hh = highest(high, n)
    ll = lowest(low, n)
    return -100.0 * (hh - close) / np.maximum(hh - ll, EPS)


def cmo(close, n=14):
    d = change(close, 1)
    su = _f(np.where(d > 0, d, 0.0)).rolling(n, min_periods=n).sum().to_numpy()
    sd = _f(np.where(d < 0, -d, 0.0)).rolling(n, min_periods=n).sum().to_numpy()
    return 100.0 * (su - sd) / np.maximum(su + sd, EPS)


def tsi(close, long=25, short=13):
    d = change(close, 1)
    num = ema(ema(d, long), short)
    den = ema(ema(np.abs(d), long), short)
    return 100.0 * num / np.maximum(den, EPS)


def cog(x, n=10):
    """Center of Gravity：加权质心（反转用）。"""
    w = np.arange(1, n + 1, dtype=float)[::-1]  # noqa: F841
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    v = swv(x, n, axis=0)
    ss = np.nansum(v * np.arange(1, n + 1), axis=-1)
    out[n - 1:] = -ss / np.maximum(np.nansum(v, axis=-1), EPS)
    return out


def dev(x, n=20):
    """ta.dev：平均绝对偏差。"""
    ma = sma(x, n)
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    v = swv(x, n, axis=0)
    out[n - 1:] = np.nanmean(np.abs(v - ma[n - 1:, :, None]), axis=-1)
    return out


def linreg(x, n=14):
    """滚动线性回归的残差（price - linreg）。"""
    t = np.arange(n, dtype=float)
    t = t - t.mean()
    denom = (t * t).sum()
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    v = swv(x, n, axis=0)
    slope = np.nansum(v * t, axis=-1) / max(denom, EPS)
    intercept = v.mean(axis=-1) - slope * t.mean()
    end_x = t[-1]
    out[n - 1:] = v[:, :, -1] - (intercept + slope * end_x)
    return out


def correlation(a, b, n=20):
    return _f(a).rolling(n, min_periods=n).corr(_f(b)).to_numpy()


def percentrank(x, n=100):
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    v = swv(x, n, axis=0)
    cur = x[n - 1:]
    out[n - 1:] = (v <= cur[:, :, None]).mean(axis=-1) * 100.0
    return out


# ── 需要状态机的指标（顺序循环，但向量化于 ns）──

def sar(high, low, step=0.02, max_step=0.2):
    ny, ns = high.shape
    out = np.full((ny, ns), np.nan)
    up = np.ones(ns, dtype=bool)
    af = np.full(ns, step)
    ep = np.where(np.isfinite(high[0]), high[0], np.nan)
    cur = np.where(np.isfinite(low[0]), low[0], np.nan)
    out[0] = cur
    for t in range(1, ny):
        h, l = high[t], low[t]  # noqa: E741
        cand = cur + af * (ep - cur)
        # uptrend 时 SAR 不得高于前两日 low；downtrend 不得低于前两日 high
        prev_lo = np.fmin(low[t - 1], low[t - 2] if t >= 2 else low[t - 1])
        prev_hi = np.fmax(high[t - 1], high[t - 2] if t >= 2 else high[t - 1])
        cand = np.where(up, np.minimum(cand, prev_lo), np.maximum(cand, prev_hi))
        flip = np.where(up, l < cand, h > cand)
        up = np.where(flip, ~up, up)
        cur = np.where(flip, ep, cand)
        ep = np.where(flip, np.where(up, h, l),
                      np.where(up, np.fmax(ep, h), np.fmin(ep, l)))
        af = np.where(flip, step, np.minimum(af + step, max_step))
        out[t] = cur
    return out


def supertrend(high, low, close, factor=3.0, period=10):
    hl2 = (high + low) / 2.0
    a = atr(high, low, close, period)
    ub = hl2 + factor * a
    lb = hl2 - factor * a
    ny, ns = high.shape
    st = np.full((ny, ns), np.nan)
    direction = np.full((ny, ns), np.nan)
    fub = np.full(ns, np.nan)
    flb = np.full(ns, np.nan)
    dr = np.ones(ns)
    for t in range(ny):
        if t == 0:
            fub = np.where(np.isfinite(ub[0]), ub[0], np.inf)
            flb = np.where(np.isfinite(lb[0]), lb[0], -np.inf)
            st[0] = np.nan
            direction[0] = np.nan
            continue
        prev_fub, prev_flb = fub.copy(), flb.copy()
        fub = np.where(np.isfinite(prev_fub) & np.isfinite(ub[t]),
                       np.where((ub[t] < prev_fub) | (close[t - 1] > prev_fub), ub[t], prev_fub),
                       ub[t])
        flb = np.where(np.isfinite(prev_flb) & np.isfinite(lb[t]),
                       np.where((lb[t] > prev_flb) | (close[t - 1] < prev_flb), lb[t], prev_flb),
                       lb[t])
        # TV 官方方向规则：dir==1 时 close<flb 翻空；dir==-1 时 close>fub 翻多
        d = np.where(dr == 1, np.where(close[t] < flb, -1.0, 1.0),
                     np.where(close[t] > fub, 1.0, -1.0))
        d = np.where(np.isfinite(ub[t]), d, dr)
        dr = d
        st[t] = np.where(dr > 0, flb, fub)
        direction[t] = dr
    return st, direction


def kama(close, er_len=10, fast=2, slow=30):
    ny, ns = close.shape
    out = np.full((ny, ns), np.nan)
    ch = np.abs(change(close, 1))
    vol_ = _f(ch).rolling(er_len, min_periods=er_len).sum().to_numpy()
    chg = np.abs(close - _shift(close, er_len))
    er = chg / np.maximum(vol_, EPS)
    sc = (er * (2.0 / (fast + 1.0) - 2.0 / (slow + 1.0)) + 2.0 / (slow + 1.0)) ** 2
    for t in range(1, ny):
        prev = out[t - 1] if t > 1 else np.full(ns, np.nan)
        cur = np.where(np.isfinite(prev), prev + sc[t] * (close[t] - prev), close[t])
        out[t] = np.where(np.isfinite(sc[t]) & np.isfinite(close[t]), cur, np.nan)
    return out


def alma(x, n=9, offset=0.85, sigma=6.0):
    m = offset * (n - 1)
    s = n / sigma
    w = np.exp(-((np.arange(n) - m) ** 2) / (2 * s * s))
    w /= w.sum()
    out = np.full_like(x, np.nan, dtype=float)
    if x.shape[0] < n:
        return out
    out[n - 1:] = swv(x, n, axis=0) @ w
    return out


def trix(close, n=15):
    e3 = ema(ema(ema(close, n), n), n)
    return 100.0 * change(np.log(np.maximum(e3, EPS)), 1)


def pmo(close, len1=35, len2=20, sig=10):
    roc1 = change(close, 1) / np.maximum(_shift(close, 1), EPS) * 100.0
    p = ema(ema(roc1, len1), len2) * 10.0
    return p, ema(p, sig)


def smi(high, low, close, n=14, ema_n=6, ema2_n=6):
    hh = highest(high, n)
    ll = lowest(low, n)
    mid = (hh + ll) / 2.0
    rng = (hh - ll) / 2.0
    raw = 200.0 * (close - mid) / np.maximum(rng, EPS)
    s = ema(ema(raw, ema_n), ema2_n)
    return s, ema(s, 5)


def ulcer(close, n=14):
    r = 100.0 * (close / np.maximum(highest(close, n), EPS) - 1.0)
    return np.sqrt(_f(r ** 2).rolling(n, min_periods=n).mean().to_numpy())


def vwap(high, low, close, volume, n=20):
    tp = (high + low + close) / 3.0
    v = np.where(np.isnan(volume), 0.0, volume)
    num = _f(tp * v).rolling(n, min_periods=n).sum().to_numpy()
    den = _f(v).rolling(n, min_periods=n).sum().to_numpy()
    return num / np.maximum(den, EPS)


def nvi(close, volume):
    d = change(close, 1)
    v = np.where(np.isnan(volume), 0.0, volume)
    ratio = (d / np.maximum(np.abs(_shift(close, 1)), EPS))
    step = np.where(v < _shift(v, 1), 1.0 + ratio, 1.0)
    step = np.where(np.isfinite(step), step, 1.0)
    return np.cumprod(step, axis=0)


def pvi(close, volume):
    d = change(close, 1)
    v = np.where(np.isnan(volume), 0.0, volume)
    ratio = (d / np.maximum(np.abs(_shift(close, 1)), EPS))
    step = np.where(v > _shift(v, 1), 1.0 + ratio, 1.0)
    step = np.where(np.isfinite(step), step, 1.0)
    return np.cumprod(step, axis=0)


def aroon(high, low, n=14):
    """Aroon up/down（0-100）。"""
    ny, ns = high.shape
    up = np.full((ny, ns), np.nan)
    dn = np.full((ny, ns), np.nan)
    if ny < n:
        return up, dn
    vh = swv(high, n + 1, axis=0)
    vl = swv(low, n + 1, axis=0)
    # 最近一次最高/最低距今多少根（0=今天）
    ih = np.argmax(vh[:, :, ::-1], axis=-1)
    il = np.argmin(vl[:, :, ::-1], axis=-1)
    up[n:] = 100.0 * (n - ih) / n
    dn[n:] = 100.0 * (n - il) / n
    return up, dn


def kc(high, low, close, n=20, mult=2.0):
    mid = ema(close, n)
    a = atr(high, low, close, n)
    return mid + mult * a, mid, mid - mult * a


def donchian(high, low, n=20):
    return highest(high, n), lowest(low, n)


def dpo(close, n=20):
    return close - sma(close, n)  # 省略 n/2 位移（近似；见 AUDIT_R15）


# ══════════════════ R15-100：补齐的 15 个核心 ta.* 指标 ══════════════════

def hma(x, n=16):
    """Hull MA: wma(2*wma(x,n/2) - wma(x,n), sqrt(n))."""
    half = max(int(n) // 2, 1)
    sn = max(int(np.sqrt(n)), 1)
    return wma(2.0 * wma(x, half) - wma(x, n), sn)


def ao(high, low, fast=5, slow=34):
    """Awesome Oscillator."""
    hl2 = (high + low) / 2.0
    return sma(hl2, fast) - sma(hl2, slow)


def efi(close, volume, n=13):
    """Elder Force Index: ema(change(close)*volume)."""
    return ema(change(close, 1) * np.where(np.isnan(volume), 0.0, volume), n)


def eom(high, low, volume, n=14):
    """Ease of Movement: sma(dist * (high-low) / volume)."""
    mid = (high + low) / 2.0
    dist = mid - _shift(mid, 1)
    raw = dist * (high - low) / np.maximum(volume, EPS)
    return sma(raw, n)


def fisher(high, low, close, n=10):
    """Fisher Transform（Ehlers）：滚动极值归一 → 对数变换平滑。"""
    hl = highest(high, n)
    ll = lowest(low, n)
    x = 2.0 * ((close - ll) / np.maximum(hl - ll, EPS) - 0.5)
    x = np.clip(x, -0.999, 0.999)
    ny, ns = close.shape
    val = np.zeros(ns)
    out = np.full((ny, ns), np.nan)
    for t in range(ny):
        xt = np.where(np.isfinite(x[t]), x[t], 0.0)
        val = 0.33 * np.clip(val, -0.999, 0.999) + 0.67 * xt
        val = np.clip(val, -0.999, 0.999)
        out[t] = 0.5 * np.log((1.0 + val) / np.maximum(1.0 - val, EPS)) + 0.5 * out[t - 1] if t else \
            0.5 * np.log((1.0 + val) / np.maximum(1.0 - val, EPS))
    return out


def kst(close, r1=10, r2=15, r3=20, r4=30, n1=10, n2=10, n3=10, n4=15):
    """Know Sure Thing."""
    return (sma(roc(close, r1), n1) * 1.0 + sma(roc(close, r2), n2) * 2.0
            + sma(roc(close, r3), n3) * 3.0 + sma(roc(close, r4), n4) * 4.0)


def mass(high, low, n=25, n2=9):
    """Mass Index: sum(range,n)/sum(range,n2)."""
    rng = high - low
    a = _f(rng).rolling(n, min_periods=n).sum().to_numpy()
    b = _f(rng).rolling(n2, min_periods=n2).sum().to_numpy()
    return a / np.maximum(b, EPS)


def pgo(close, high, low, n=14):
    """Pretty Good Oscillator: (close - sma(close,n)) / atr(n)."""
    return (close - sma(close, n)) / np.maximum(atr(high, low, close, n), EPS)


def ppo(close, fast=12, slow=26, sig=9):
    """Percentage Price Oscillator."""
    line = 100.0 * (ema(close, fast) - ema(close, slow)) / np.maximum(ema(close, slow), EPS)
    return line, ema(line, sig)


def qstick(open_, close, n=10):
    """Qstick: sma(close - open, n)."""
    return sma(close - open_, n)


def rvi(open_, close, high, low, n=10):
    """Relative Vigor Index (未做三角加权，等权 SMA 近似)。"""
    num = sma(close - open_, n)
    den = sma(high - low, n)
    return num / np.maximum(den, EPS)


def stc(close, fast=23, slow=50, cycle=10, d1=3, d2=3):
    """Schaff Trend Cycle（文档公式近似）。"""
    m = ema(close, fast) - ema(close, slow)
    k = 100.0 * (m - lowest(m, cycle)) / np.maximum(highest(m, cycle) - lowest(m, cycle), EPS)
    k = ema(k, d1)
    k2 = 100.0 * (k - lowest(k, cycle)) / np.maximum(highest(k, cycle) - lowest(k, cycle), EPS)
    return ema(k2, d2)


def stochrsi(close, rsi_n=14, stoch_n=14):
    """Stochastic RSI."""
    r = rsi(close, rsi_n)
    return 100.0 * (r - lowest(r, stoch_n)) / np.maximum(highest(r, stoch_n) - lowest(r, stoch_n), EPS)


def uo(high, low, close, n1=7, n2=14, n3=28):
    """Ultimate Oscillator."""
    pc = _shift(close, 1)
    bp = close - np.fmin(low, pc)
    tr_ = np.fmax(high, pc) - np.fmin(low, pc)
    a1 = _f(bp).rolling(n1, min_periods=n1).sum().to_numpy() / np.maximum(
        _f(tr_).rolling(n1, min_periods=n1).sum().to_numpy(), EPS)
    a2 = _f(bp).rolling(n2, min_periods=n2).sum().to_numpy() / np.maximum(
        _f(tr_).rolling(n2, min_periods=n2).sum().to_numpy(), EPS)
    a3 = _f(bp).rolling(n3, min_periods=n3).sum().to_numpy() / np.maximum(
        _f(tr_).rolling(n3, min_periods=n3).sum().to_numpy(), EPS)
    return 100.0 * (4.0 * a1 + 2.0 * a2 + a3) / 7.0


def vortex(high, low, close, n=14):
    """Vortex Indicator (VI+ - VI-)."""
    vm_p = np.abs(high - _shift(low, 1))
    vm_m = np.abs(low - _shift(high, 1))
    tr_ = tr(high, low, close)
    s = _f(tr_).rolling(n, min_periods=n).sum().to_numpy()
    vp = _f(vm_p).rolling(n, min_periods=n).sum().to_numpy() / np.maximum(s, EPS)
    vm = _f(vm_m).rolling(n, min_periods=n).sum().to_numpy() / np.maximum(s, EPS)
    return vp - vm
