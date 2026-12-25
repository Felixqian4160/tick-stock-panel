"""R15：TV 指标/策略的防重绘、零值、A股约束属性测试 + 第二实现重算。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import tv_indicators as ti  # noqa: E402
import tv_strategies as ts  # noqa: E402


def _mk(n=220, ns=4, seed=7):
    rng = np.random.default_rng(seed)
    c = 10.0 * np.exp(np.cumsum(rng.normal(0, 0.02, size=(n, ns)), axis=0))
    h = c * (1 + rng.uniform(0, 0.02, size=(n, ns)))
    lo = c * (1 - rng.uniform(0, 0.02, size=(n, ns)))
    o = np.r_[c[:1], c[:-1]]
    v = rng.uniform(1e5, 1e6, size=(n, ns))
    return {"open": o, "high": h, "low": lo, "close": c, "volume": v, "amount": c * v}


# 一组代表性指标（覆盖所有大类 + 状态机型）
IND = {
    "sma": lambda d: ti.sma(d["close"], 20),
    "ema": lambda d: ti.ema(d["close"], 20),
    "wma": lambda d: ti.wma(d["close"], 20),
    "rma": lambda d: ti.rma(d["close"], 14),
    "stdev": lambda d: ti.stdev(d["close"], 20),
    "highest": lambda d: ti.highest(d["high"], 20),
    "lowest": lambda d: ti.lowest(d["low"], 20),
    "rsi": lambda d: ti.rsi(d["close"], 14),
    "macd": lambda d: ti.macd(d["close"])[0],
    "bb": lambda d: ti.bb(d["close"])[0],
    "atr": lambda d: ti.atr(d["high"], d["low"], d["close"], 14),
    "dmi": lambda d: ti.dmi(d["high"], d["low"], d["close"])[2],
    "stoch": lambda d: ti.stoch(d["high"], d["low"], d["close"])[0],
    "cci": lambda d: ti.cci(d["high"], d["low"], d["close"], 20),
    "roc": lambda d: ti.roc(d["close"], 10),
    "obv": lambda d: ti.obv(d["close"], d["volume"]),
    "mfi": lambda d: ti.mfi(d["high"], d["low"], d["close"], d["volume"], 14),
    "wpr": lambda d: ti.wpr(d["high"], d["low"], d["close"], 14),
    "cmo": lambda d: ti.cmo(d["close"], 14),
    "tsi": lambda d: ti.tsi(d["close"]),
    "cog": lambda d: ti.cog(d["close"], 10),
    "dev": lambda d: ti.dev(d["close"], 20),
    "linreg": lambda d: ti.linreg(d["close"], 14),
    "correlation": lambda d: ti.correlation(d["close"], d["volume"], 20),
    "sar": lambda d: ti.sar(d["high"], d["low"]),
    "supertrend": lambda d: ti.supertrend(d["high"], d["low"], d["close"])[1],
    "kama": lambda d: ti.kama(d["close"]),
    "alma": lambda d: ti.alma(d["close"]),
    "trix": lambda d: ti.trix(d["close"]),
    "pmo": lambda d: ti.pmo(d["close"])[0],
    "smi": lambda d: ti.smi(d["high"], d["low"], d["close"])[0],
    "ulcer": lambda d: ti.ulcer(d["close"]),
    "vwap": lambda d: ti.vwap(d["high"], d["low"], d["close"], d["volume"], 20),
    "nvi": lambda d: ti.nvi(d["close"], d["volume"]),
    "pvi": lambda d: ti.pvi(d["close"], d["volume"]),
    "aroon": lambda d: ti.aroon(d["high"], d["low"], 14)[0],
    "kc": lambda d: ti.kc(d["high"], d["low"], d["close"])[0],
    "donchian": lambda d: ti.donchian(d["high"], d["low"], 20)[0],
    "percentrank": lambda d: ti.percentrank(d["close"], 50),
}


# ── 防重绘：扰动 T 之后的数据 → 前 T 行必须逐位不变 ──
@pytest.mark.parametrize("name", list(IND))
def test_no_repaint_indicator(name):
    d = _mk()
    T = 150  # noqa: N806
    base = IND[name](d)
    d2 = {k: v.copy() for k, v in d.items()}
    rng = np.random.default_rng(99)
    for k in ("open", "high", "low", "close"):
        d2[k][T:] = d2[k][T:] * (1 + rng.normal(0, 0.1, size=d2[k][T:].shape))
    d2["volume"][T:] *= 3.0
    alt = IND[name](d2)
    assert np.allclose(base[:T], alt[:T], equal_nan=True, atol=1e-12), name


# ── 零值：全零 / 全 NaN 输入不崩溃、形状不变 ──
@pytest.mark.parametrize("kind", ["zeros", "nans"])
@pytest.mark.parametrize("name", list(IND))
def test_zero_and_nan_input(name, kind):
    d = _mk(n=120, ns=2)
    for k in ("open", "high", "low", "close", "volume"):
        d[k] = np.zeros_like(d[k]) if kind == "zeros" else np.full_like(d[k], np.nan)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = IND[name](d)
    assert out.shape == d["close"].shape, name


# ── 策略：防重绘（扰动未来 → 前 T state 不变）与零值不崩溃 ──
@pytest.mark.parametrize("k", list(ts.STRATEGIES))
def test_no_repaint_strategy(k):
    d = _mk()
    T = 150  # noqa: N806
    fn = ts.STRATEGIES[k][0]
    s1 = fn(d)
    d2 = {kk: v.copy() for kk, v in d.items()}
    rng = np.random.default_rng(5)
    for kk in ("open", "high", "low", "close"):
        d2[kk][T:] = d2[kk][T:] * (1 + rng.normal(0, 0.15, size=d2[kk][T:].shape))
    s2 = fn(d2)
    assert np.array_equal(s1[:T], s2[:T]), k


@pytest.mark.parametrize("k", list(ts.STRATEGIES))
def test_strategy_zero_input_no_crash(k):
    d = _mk(n=120, ns=2)
    for kk in ("open", "high", "low", "close", "volume"):
        d[kk] = np.zeros_like(d[kk])
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        s = ts.STRATEGIES[k][0](d)
    assert s.shape == d["close"].shape


# ── A股适配：涨跌停日不可新开仓 ──
def test_ashare_limit_up_blocks_entry():
    n = 5  # noqa: F841
    close = np.array([[10.0], [11.0], [12.1], [12.2], [12.3]])   # 第 2 天 +10% 涨停
    state = np.array([[False], [True], [True], [True], [True]])
    out = ts.apply_ashare_mask(state, close)
    assert out[1, 0] is False or not out[1, 0]   # 涨停日新开仓被挡
    assert out[2, 0]                                   # 次日沿用


# ── 第二实现重算（差 < 1e-12）──
def _sma_loop(x, n):
    out = np.full_like(x, np.nan)
    for t in range(n - 1, x.shape[0]):
        out[t] = x[t - n + 1:t + 1].mean(axis=0)
    return out


def _ema_loop(x, n):
    out = np.full_like(x, np.nan)
    a = 2.0 / (n + 1)
    out[0] = x[0]
    for t in range(1, x.shape[0]):
        out[t] = a * x[t] + (1 - a) * out[t - 1]
    return out


def _rsi_loop(x, n=14):
    d = np.diff(x, axis=0)
    out = np.full_like(x, np.nan)
    up = np.zeros_like(x)
    dn = np.zeros_like(x)
    up[1:] = np.where(d > 0, d, 0)
    dn[1:] = np.where(d < 0, -d, 0)
    au = np.full(x.shape[1], np.nan)
    ad = np.full(x.shape[1], np.nan)
    for t in range(1, x.shape[0]):
        if t == 1:
            au = up[1].copy()
            ad = dn[1].copy()
        else:
            au = (au * (n - 1) + up[t]) / n
            ad = (ad * (n - 1) + dn[t]) / n
        out[t] = 100 - 100 / (1 + au / np.maximum(ad, 1e-8))
    return out


def test_second_impl_sma_ema_rsi():
    rng = np.random.default_rng(3)
    x = 10 + np.cumsum(rng.normal(0, 0.1, size=(600, 3)), axis=0)
    assert np.nanmax(np.abs(ti.sma(x, 20) - _sma_loop(x, 20))) < 1e-12
    assert np.nanmax(np.abs(ti.ema(x, 14) - _ema_loop(x, 14))) < 1e-10
    r1 = ti.rsi(x, 14)[300:]   # 暖机后比较（前段依赖 Wilder 初始化口径，300 行后收敛到 0）
    r2 = _rsi_loop(x, 14)[300:]
    m = np.isfinite(r2) & np.isfinite(r1)
    assert np.nanmax(np.abs(r1[m] - r2[m])) < 1e-8


# ── R15-100：100 资产注册表 + 全部 77 个因子资产的防重绘 / 零值 ──
import tv_assets as ta_assets  # noqa: E402


def test_registry_exactly_100():
    from collections import Counter
    assert len(ta_assets.ASSETS) == 100
    c = Counter(a["kind"] for a in ta_assets.ASSETS)
    assert c == {"strategy": 23, "indicator": 50, "community": 27}, c
    ids = [a["id"] for a in ta_assets.ASSETS]
    assert len(set(ids)) == 100


FACTOR_IDS = [a["id"] for a in ta_assets.ASSETS if a["kind"] in ("indicator", "community")]


@pytest.mark.parametrize("aid", FACTOR_IDS)
def test_no_repaint_asset(aid):
    d = _mk()
    T = 150  # noqa: N806
    A = ta_assets.get(aid)  # noqa: N806
    f1 = A.extract_features(d)
    d2 = {k: v.copy() for k, v in d.items()}
    rng = np.random.default_rng(99)
    for k in ("open", "high", "low", "close"):
        d2[k][T:] = d2[k][T:] * (1 + rng.normal(0, 0.1, size=d2[k][T:].shape))
    d2["volume"][T:] *= 3.0
    f2 = A.extract_features(d2)
    assert f1.shape == d["close"].shape
    assert np.allclose(f1[:T], f2[:T], equal_nan=True, atol=1e-12), aid


@pytest.mark.parametrize("kind", ["zeros", "nans"])
@pytest.mark.parametrize("aid", FACTOR_IDS)
def test_asset_zero_input(aid, kind):
    d = _mk(n=120, ns=2)
    for k in ("open", "high", "low", "close", "volume"):
        d[k] = np.zeros_like(d[k]) if kind == "zeros" else np.full_like(d[k], np.nan)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with np.errstate(all="ignore"):
            f = ta_assets.get(aid).extract_features(d)
    assert f.shape == d["close"].shape
