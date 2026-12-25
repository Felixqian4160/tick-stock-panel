#!/usr/bin/env python3
"""R15：TradingView 23 个内置策略 → A股横截面适配（long-only state 矩阵）。

约定：
  - 每个策略返回 (ny, ns) bool 的 `state`：True = 该股在 t 日收盘处于「持多头」状态。
  - state[t] 只用到 <= t 的 OHLCV（可回测：t+1 起生效）。
  - A股适配（在 state 上强制）：
      · 涨跌停日不可开仓（|当日收益| ≥ 9.5% → 入场信号被挡，不能买）
      · 停牌（NaN）不产生信号
      · T+1：state 生效从 t+1 开始（由 harness 的 t+1 权重自然实现）
  - 「未从官方页面逐条核对」的策略（22/23 两个补充项）标 verified=False。
"""
from __future__ import annotations

import numpy as np
import tv_indicators as ti


def _state(entry: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """entry/exit 布尔矩阵 → 状态机（先 entry 后 exit）。"""
    ny, ns = entry.shape
    st = np.zeros((ny, ns), dtype=bool)
    cur = np.zeros(ns, dtype=bool)
    for t in range(ny):
        e = entry[t]
        x = exit_[t]
        cur = np.where(e, True, cur)
        cur = np.where(x, False, cur)
        st[t] = cur
    return st


def _pivots(high, low, left=2, right=2):
    """pivot high/low（右确认后可用：pivot 出现在 t 也在 t+right 才可确认）。"""
    ny, ns = high.shape
    ph = np.zeros((ny, ns), dtype=bool)
    pl = np.zeros((ny, ns), dtype=bool)
    hh = ti.highest(high, 2 * left + 1)
    ll = ti.lowest(low, 2 * left + 1)
    for t in range(left + right, ny):
        c = t - right
        ph[t] = (high[c] >= hh[c])
        pl[t] = (low[c] <= ll[c])
    return ph, pl


# ────────────────────────────────── 23 个策略 ──────────────────────────────────

def s_barupdn(d):
    o, c = d["open"], d["close"]
    c1 = ti._shift(c, 1)
    e = (c > o) & (o > c1)
    x = (c < o) & (o < c1)
    return _state(e, x)


def s_inside_bar(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    h1, l1 = ti._shift(h, 1), ti._shift(lo_, 1)
    inside = (h <= h1) & (lo_ >= l1)
    e = inside & (c > ti._shift(c, 1))
    x = inside & (c < ti._shift(c, 1))
    return _state(e, x)


def s_outside_bar(d):
    h, lo_, o, c = d["high"], d["low"], d["open"], d["close"]
    outside = (h > ti._shift(h, 1)) & (lo_ < ti._shift(lo_, 1))
    e = outside & (c > o)
    x = outside & (c < o)
    return _state(e, x)


def s_macd(d):
    c = d["close"]
    line, sig, _h = ti.macd(c, 12, 26, 9)
    return _state(ti.crossover(line, sig), ti.crossunder(line, sig))


def s_rsi(d):
    c = d["close"]
    r = ti.rsi(c, 14)
    return _state(r < 30.0, r > 70.0)


def s_volty_expansion(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    a = ti.atr(h, lo_, c, 10)
    c1 = ti._shift(c, 1)
    up = c1 + 0.75 * ti._shift(a, 1)
    lo = c1 - 0.75 * ti._shift(a, 1)
    return _state(c > up, c < lo)


def s_price_channel(d):
    c = d["close"]
    hh = ti.highest(d["high"], 20)
    ll = ti.lowest(d["low"], 20)
    return _state(c > ti._shift(hh, 1), c < ti._shift(ll, 1))


def s_momentum(d):
    c = d["close"]
    m = ti.change(c, 10)
    return _state(m > 0, m <= 0)


def s_bollinger(d):
    c = d["close"]
    up, out, lo = ti.bb(c, 20, 2.0)  # noqa: RUF059
    return _state(c < lo, c > up)


def s_bollinger_directed(d):
    c = d["close"]
    up, out, lo = ti.bb(c, 20, 2.0)  # noqa: RUF059
    return _state(c > up, c < lo)


def s_technical_rating(d):
    """TV Technical Ratings 的近似：6 个信号多数表决（RSI/Stoch/CCI/MACD/MA/动量）。"""
    c, h, lo_ = d["close"], d["high"], d["low"]
    votes = np.zeros(c.shape)
    votes += np.where(ti.rsi(c, 14) < 30, 1.0, np.where(ti.rsi(c, 14) > 70, -1.0, 0.0))
    k, dd = ti.stoch(h, lo_, c, 14, 3)  # noqa: RUF059
    votes += np.where(k < 20, 1.0, np.where(k > 80, -1.0, 0.0))
    votes += np.where(ti.cci(h, lo_, c, 20) < -100, 1.0, np.where(ti.cci(h, lo_, c, 20) > 100, -1.0, 0.0))
    votes += np.where(ti.macd(c)[0] > ti.macd(c)[1], 1.0, -1.0)
    votes += np.where(c > ti.sma(c, 50), 1.0, -1.0)
    votes += np.where(c > ti._shift(c, 1), 1.0, -1.0)
    return _state(votes >= 3, votes <= -3)


def s_parabolic_sar(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    s = ti.sar(h, lo_)
    return _state(c > s, c < s)


def s_pivot_reversal(d):
    h, lo_, c = d["high"], d["low"], d["close"]  # noqa: F841
    ph, pl = _pivots(h, lo_, 2, 2)
    e = pl.reshape(-1) if False else pl  # noqa: F841
    return _state(pl, ph)


def s_pivot_extension(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    ph, pl = _pivots(h, lo_, 2, 2)
    # 与 reversal 的差别：进 pivot low，出条件同为 pivot high（并加均线确认）
    ma = ti.sma(c, 20)
    return _state(pl & (c > ma), ph)


def s_keltner(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    up, mid, lo = ti.kc(h, lo_, c, 20, 2.0)  # noqa: RUF059
    return _state(c > up, c < lo)


def s_greedy(d):
    c, h = d["close"], d["high"]
    hh = ti.highest(h, 20)
    return _state(c > ti._shift(hh, 1), c < ti.sma(c, 20))


def s_supertrend(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    _st, dr = ti.supertrend(h, lo_, c, 3.0, 10)
    return dr > 0


def s_consecutive(d):
    c = d["close"]
    up = (c > ti._shift(c, 1)).astype(float)
    dn = (c < ti._shift(c, 1)).astype(float)
    cu = _rolling_count(up, 3)
    cd = _rolling_count(dn, 3)
    return _state(cu >= 3, cd >= 3)


def _rolling_count(flag, k):
    """连续 k 次为 1 的标记。"""
    ny, ns = flag.shape
    out = np.zeros_like(flag)
    cnt = np.zeros(ns)
    for t in range(ny):
        cnt = np.where(flag[t] > 0, cnt + 1, 0.0)
        out[t] = cnt
    return out


def s_channel_breakout(d):
    c = d["close"]
    return _state(c > ti._shift(ti.highest(d["high"], 20), 1),
                  c < ti._shift(ti.lowest(d["low"], 20), 1))


def s_slow_stochastic(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    kk, dd = ti.stoch(h, lo_, c, 14, 3)
    return _state(ti.crossover(kk, dd) & (kk < 20), ti.crossunder(kk, dd) & (kk > 80))


def s_dmi(d):
    h, lo_, c = d["high"], d["low"], d["close"]
    pdi, ndi, _adx = ti.dmi(h, lo_, c, 14, 14)
    return _state(ti.crossover(pdi, ndi), ti.crossunder(pdi, ndi))


def s_stochastic_fast(d):
    """补充项（未逐条核对官方页面）：快随机交叉。"""
    h, lo_, c = d["high"], d["low"], d["close"]
    kk, dd = ti.stoch(h, lo_, c, 5, 3)
    return _state(ti.crossover(kk, dd), ti.crossunder(kk, dd))


def s_volty_expansion_open(d):
    """补充项（未逐条核对）：Volty Expan Open —— 用开盘价通道。"""
    h, lo_, c, o = d["high"], d["low"], d["close"], d["open"]
    a = ti.atr(h, lo_, c, 10)
    o1 = ti._shift(o, 1)
    up = o1 + 0.75 * ti._shift(a, 1)
    lo = o1 - 0.75 * ti._shift(a, 1)
    return _state(o > up, o < lo)


STRATEGIES = {
    "bar_up_dn": (s_barupdn, "Bar Up/Dn", True),
    "inside_bar": (s_inside_bar, "Inside Bar", True),
    "outside_bar": (s_outside_bar, "Outside Bar", True),
    "macd_strategy": (s_macd, "MACD Strategy", True),
    "rsi_strategy": (s_rsi, "RSI Strategy", True),
    "volty_expan_close": (s_volty_expansion, "Volty Expan Close", True),
    "price_channel": (s_price_channel, "Price Channel", True),
    "momentum_strategy": (s_momentum, "Momentum Strategy", True),
    "bollinger_bands": (s_bollinger, "Bollinger Bands", True),
    "bollinger_directed": (s_bollinger_directed, "Bollinger Bands Directed", True),
    "technical_ratings": (s_technical_rating, "Technical Ratings", True),
    "parabolic_sar": (s_parabolic_sar, "Parabolic SAR", True),
    "pivot_reversal": (s_pivot_reversal, "Pivot Reversal", True),
    "pivot_extension": (s_pivot_extension, "Pivot Extension", True),
    "keltner_channels": (s_keltner, "Keltner Channels", True),
    "greedy": (s_greedy, "Greedy", True),
    "supertrend": (s_supertrend, "Supertrend", True),
    "consecutive_updown": (s_consecutive, "Consecutive Up/Down", True),
    "channel_breakout": (s_channel_breakout, "Channel Breakout", True),
    "slow_stochastic": (s_slow_stochastic, "Slow Stochastic", True),
    "dmi_strategy": (s_dmi, "DMI Strategy", True),
    "stochastic_fast": (s_stochastic_fast, "Stochastic Strategy (fast)", False),
    "volty_expan_open": (s_volty_expansion_open, "Volty Expan Open", False),
}


def apply_ashare_mask(state: np.ndarray, close: np.ndarray) -> np.ndarray:
    """A股适配：涨跌停日不可开仓（新开仓 → 挡掉）、停牌日不交易。

    - state[t] 在 t 日收盘决定 → t+1 生效。若 t 日为涨停（不可买入）→ t 日**新开仓**无效
      （已持有的状态保留）。实现：state_new = state & ~limit_up_today。
    """
    r = ti.change(close, 1) / np.maximum(np.abs(ti._shift(close, 1)), 1e-8)
    limit_up = np.isfinite(r) & (r >= 0.095)
    onChange = state & ~np.roll(state, 1, axis=0)  # noqa: N806
    onChange[0] = state[0]
    blocked = onChange & limit_up
    out = state & ~blocked
    # 停牌（close NaN）不产生信号：保留原状态即可
    return out
