#!/usr/bin/env python3
"""R15：恰好 100 个 TradingView 资产的注册表 + 统一接口。

100 = 23 内置策略（tv_strategies）+ 50 核心 ta.* 指标 + 27 社区开源脚本（tv_community）。

统一接口（每个资产）：
  - extract_features(df, params) -> (ny, ns) float  (因子值 / 特征)
  - generate_signals(df, params) -> (ny, ns) bool   (long state)
  - get_param_space() -> {name: {min, max, step, default, bucket}}  bucket ∈ {Signal, Risk}
    （Display 桶一律丢弃，不导出）

参数桶：Signal = 信号窗口/阈值；Risk = 风控阈值（止盈止损/超买超卖）。
"""
from __future__ import annotations

import numpy as np
import tv_community as tc
import tv_indicators as ti
import tv_strategies as ts

EPS = ti.EPS


def _P(mn, mx, st, df, bucket="Signal"):  # noqa: N802
    return {"min": mn, "max": mx, "step": st, "default": df, "bucket": bucket}


def _params(**kw):
    return dict(kw)


def _defaults(p):
    return {k: v["default"] for k, v in p.items()}


# ══════════════════ 50 个核心指标 ══════════════════
# id -> (name, feature(d, p), params, core_logic, ashare_fit)
def _bb_pctb(d, p):
    up, mid, lo = ti.bb(d["close"], int(p["length"]), p["mult"])  # noqa: RUF059
    return (d["close"] - lo) / np.maximum(up - lo, EPS)


def _dmi_diff(d, p):
    pdi, ndi, _adx = ti.dmi(d["high"], d["low"], d["close"], int(p["di_len"]), int(p["adx_len"]))
    return pdi - ndi


def _aroon_osc(d, p):
    au, ad = ti.aroon(d["high"], d["low"], int(p["length"]))
    return au - ad


def _kc_pos(d, p):
    up, mid, lo = ti.kc(d["high"], d["low"], d["close"], int(p["length"]), p["mult"])
    return (d["close"] - mid) / np.maximum(up - lo, EPS)


def _don_pos(d, p):
    hi, lo = ti.donchian(d["high"], d["low"], int(p["length"]))
    return (d["close"] - lo) / np.maximum(hi - lo, EPS)


IND = {}

IND["ind_sma"] = ("SMA", lambda d, p: ti.sma(d["close"], int(p["length"])),
                {"length": _P(5, 120, 5, 20)}, "close 的 n 日简单均线（趋势基准）", "纯函数指标；可做横截面因子")
IND["ind_ema"] = ("EMA", lambda d, p: ti.ema(d["close"], int(p["length"])),
                {"length": _P(5, 120, 5, 20)}, "指数加权均线（span=length）", "纯函数指标；可做横截面因子")
IND["ind_wma"] = ("WMA", lambda d, p: ti.wma(d["close"], int(p["length"])),
                {"length": _P(5, 120, 5, 20)}, "线性加权均线（权重 1..n）", "纯函数指标")
IND["ind_rsi"] = ("RSI", lambda d, p: ti.rsi(d["close"], int(p["length"])),
                {"length": _P(5, 30, 1, 14), "overbought": _P(60, 90, 5, 70, "Risk"),
                 "oversold": _P(10, 40, 5, 30, "Risk")},
                "Wilder RSI（rma 平滑）", "振荡器；超买超卖阈值可作 Risk 桶")
IND["ind_macd"] = ("MACD", lambda d, p: ti.macd(d["close"], int(p["fast"]), int(p["slow"]), int(p["sig"]))[2],
                 {"fast": _P(6, 20, 2, 12), "slow": _P(20, 40, 2, 26), "sig": _P(5, 12, 1, 9)},
                 "EMA(fast)-EMA(slow)，取 hist=line-signal", "趋势动量因子")
IND["ind_bb"] = ("Bollinger Bands %b", _bb_pctb,
               {"length": _P(10, 60, 5, 20), "mult": _P(1.0, 3.0, 0.5, 2.0)},
               "布林带内相对位置 %b=(close-lower)/(upper-lower)", "波动通道因子")
IND["ind_atr"] = ("ATR", lambda d, p: ti.atr(d["high"], d["low"], d["close"], int(p["length"])),
                {"length": _P(5, 30, 1, 14)}, "平均真实波幅（RMA）", "波动因子")
IND["ind_adx"] = ("ADX", lambda d, p: ti.dmi(d["high"], d["low"], d["close"], int(p["di_len"]), int(p["adx_len"]))[2],
                {"di_len": _P(5, 30, 1, 14), "adx_len": _P(5, 30, 1, 14)}, "趋势强度 ADX（DMI 第三输出）", "趋势过滤器")
IND["ind_sar"] = ("Parabolic SAR",
                lambda d, p: (d["close"] - ti.sar(d["high"], d["low"], p["step"], p["max_step"]))
                / np.maximum(d["close"], EPS),
                {"step": _P(0.01, 0.05, 0.01, 0.02), "max_step": _P(0.1, 0.3, 0.05, 0.2)},
                "抛物线 SAR（收盘相对 SAR 的距离）", "趋势反转信号")
IND["ind_stoch"] = ("Stochastic %K", lambda d, p: ti.stoch(d["high"], d["low"], d["close"], int(p["k"]), int(p["d"]))[0],
                  {"k": _P(5, 30, 1, 14), "d": _P(2, 5, 1, 3),
                   "ob": _P(70, 90, 5, 80, "Risk"), "os": _P(10, 30, 5, 20, "Risk")},
                  "随机指标 %K=(close-lowest)/(highest-lowest)*100", "振荡器")
IND["ind_cci"] = ("CCI", lambda d, p: ti.cci(d["high"], d["low"], d["close"], int(p["length"])),
                {"length": _P(10, 40, 5, 20)}, "顺势指标 (tp-sma(tp))/(0.015*dev)", "振荡器")
IND["ind_roc"] = ("ROC", lambda d, p: ti.roc(d["close"], int(p["length"])),
                {"length": _P(5, 60, 5, 10)}, "n 日变动率 %", "动量因子")
IND["ind_obv"] = ("OBV", lambda d, p: ti.change(ti.obv(d["close"], d["volume"]), int(p["length"])),
                {"length": _P(5, 60, 5, 20)}, "能量潮 OBV 的 n 日变化", "量能因子")
IND["ind_mfi"] = ("MFI", lambda d, p: ti.mfi(d["high"], d["low"], d["close"], d["volume"], int(p["length"])),
                {"length": _P(5, 30, 1, 14)}, "资金流量指标（价×量 的 RSI 化）", "量价振荡器")
IND["ind_dmi"] = ("DMI (+DI - -DI)", _dmi_diff,
                {"di_len": _P(5, 30, 1, 14), "adx_len": _P(5, 30, 1, 14)}, "+DI 减 -DI", "趋势方向")
IND["ind_supertrend"] = ("Supertrend direction",
                       lambda d, p: ti.supertrend(d["high"], d["low"], d["close"], p["factor"], int(p["period"]))[1],
                       {"factor": _P(1.0, 4.0, 0.5, 3.0), "period": _P(5, 30, 1, 10)},
                       "Supertrend 方向（+1 多 / -1 空）", "趋势")
IND["ind_kama"] = ("KAMA", lambda d, p: d["close"] / np.maximum(ti.kama(d["close"], int(p["er"]), p["fast"], p["slow"]), EPS) - 1.0,
                 {"er": _P(5, 20, 1, 10), "fast": _P(2, 5, 1, 2), "slow": _P(20, 40, 5, 30)},
                 "考夫曼自适应均线 → 收盘相对偏离", "趋势")
IND["ind_alma"] = ("ALMA", lambda d, p: d["close"] / np.maximum(ti.alma(d["close"], int(p["length"]), p["offset"], p["sigma"]), EPS) - 1.0,
                 {"length": _P(5, 30, 2, 9), "offset": _P(0.6, 0.95, 0.05, 0.85), "sigma": _P(4, 8, 1, 6)},
                 "Arnaud Legoux 高斯加权均线 → 相对偏离", "趋势")
IND["ind_trix"] = ("TRIX", lambda d, p: ti.trix(d["close"], int(p["length"])),
                 {"length": _P(5, 30, 1, 15)}, "三重 EMA 的变动率 (%)", "动量")
IND["ind_pmo"] = ("PMO", lambda d, p: ti.pmo(d["close"], int(p["l1"]), int(p["l2"]))[0],
                {"l1": _P(20, 50, 5, 35), "l2": _P(10, 30, 5, 20)}, "Price Momentum Oscillator", "动量")
IND["ind_smi"] = ("SMI", lambda d, p: ti.smi(d["high"], d["low"], d["close"], int(p["length"]))[0],
                {"length": _P(5, 30, 2, 14)}, "Stochastic Momentum Index", "振荡器")
IND["ind_ulcer"] = ("Ulcer Index", lambda d, p: ti.ulcer(d["close"], int(p["length"])),
                  {"length": _P(5, 40, 1, 14)}, "回撤平方均根（Ulcer）", "风险/波动")
IND["ind_vwap"] = ("VWAP distance",
                 lambda d, p: d["close"] / np.maximum(ti.vwap(d["high"], d["low"], d["close"], d["volume"], int(p["length"])), EPS) - 1.0,
                 {"length": _P(5, 60, 5, 20)}, "滚动 VWAP → 收盘相对偏离", "量价")
IND["ind_nvi"] = ("NVI slope", lambda d, p: ti.change(ti.nvi(d["close"], d["volume"]), int(p["length"])),
                {"length": _P(5, 60, 5, 20)}, "负成交量指数 n 日变化", "量能")
IND["ind_pvi"] = ("PVI slope", lambda d, p: ti.change(ti.pvi(d["close"], d["volume"]), int(p["length"])),
                {"length": _P(5, 60, 5, 20)}, "正成交量指数 n 日变化", "量能")
IND["ind_hma"] = ("HMA", lambda d, p: d["close"] / np.maximum(ti.hma(d["close"], int(p["length"])), EPS) - 1.0,
                {"length": _P(5, 60, 5, 16)}, "Hull 均线 → 相对偏离", "趋势")
IND["ind_rma"] = ("RMA", lambda d, p: d["close"] / np.maximum(ti.rma(d["close"], int(p["length"])), EPS) - 1.0,
                {"length": _P(5, 60, 5, 14)}, "Wilder 平滑均线 → 相对偏离", "趋势")
IND["ind_tsi"] = ("TSI", lambda d, p: ti.tsi(d["close"], int(p["long"]), int(p["short"])),
                {"long": _P(20, 40, 5, 25), "short": _P(8, 20, 1, 13)}, "True Strength Index", "动量")
IND["ind_wpr"] = ("Williams %R", lambda d, p: ti.wpr(d["high"], d["low"], d["close"], int(p["length"])),
                {"length": _P(5, 30, 1, 14)}, "Williams %R (-100..0)", "振荡器")
IND["ind_ao"] = ("Awesome Oscillator", lambda d, p: ti.ao(d["high"], d["low"], int(p["fast"]), int(p["slow"])),
               {"fast": _P(3, 10, 1, 5), "slow": _P(20, 60, 2, 34)}, "SMA(hl2,5) - SMA(hl2,34)", "动量")
IND["ind_cmo"] = ("CMO", lambda d, p: ti.cmo(d["close"], int(p["length"])),
                {"length": _P(5, 30, 2, 14)}, "Chande 动量振荡器", "振荡器")
IND["ind_dpo"] = ("DPO", lambda d, p: ti.dpo(d["close"], int(p["length"])),
                {"length": _P(10, 60, 5, 20)}, "Detrended Price Oscillator（近似：close-sma）", "周期")
IND["ind_efi"] = ("Elder Force Index", lambda d, p: ti.efi(d["close"], d["volume"], int(p["length"])),
                {"length": _P(5, 30, 1, 13)}, "EMA(change(close)*volume)", "量价")
IND["ind_eom"] = ("Ease of Movement", lambda d, p: ti.eom(d["high"], d["low"], d["volume"], int(p["length"])),
                {"length": _P(5, 30, 1, 14)}, "SMA(dist*(high-low)/volume)", "量价")
IND["ind_fisher"] = ("Fisher Transform", lambda d, p: ti.fisher(d["high"], d["low"], d["close"], int(p["length"])),
                   {"length": _P(5, 30, 1, 10)}, "Ehlers Fisher 变换", "振荡器")
IND["ind_kst"] = ("KST", lambda d, p: ti.kst(d["close"], int(p["r1"]), int(p["r2"]), int(p["r3"]), int(p["r4"])),
                {"r1": _P(5, 20, 1, 10), "r2": _P(10, 25, 1, 15), "r3": _P(15, 30, 1, 20), "r4": _P(20, 40, 1, 30)},
                "Know Sure Thing（4 个 ROC 的加权平滑和）", "动量")
IND["ind_mass"] = ("Mass Index", lambda d, p: ti.mass(d["high"], d["low"], int(p["n"]), int(p["n2"])),
                 {"n": _P(15, 30, 1, 25), "n2": _P(5, 15, 1, 9)}, "sum(range,n)/sum(range,n2)", "反转")
IND["ind_pgo"] = ("Pretty Good Oscillator", lambda d, p: ti.pgo(d["close"], d["high"], d["low"], int(p["length"])),
                {"length": _P(5, 30, 1, 14)}, "(close-sma)/ATR", "振荡器")
IND["ind_ppo"] = ("PPO", lambda d, p: ti.ppo(d["close"], int(p["fast"]), int(p["slow"]), int(p["sig"]))[0],
                {"fast": _P(6, 20, 2, 12), "slow": _P(20, 40, 2, 26), "sig": _P(5, 12, 1, 9)},
                "Percentage Price Oscillator", "动量")
IND["ind_qstick"] = ("Qstick", lambda d, p: ti.qstick(d["open"], d["close"], int(p["length"])),
                   {"length": _P(3, 30, 1, 10)}, "SMA(close-open,n) 多头力度", "K线结构")
IND["ind_rvi"] = ("Relative Vigor Index", lambda d, p: ti.rvi(d["open"], d["close"], d["high"], d["low"], int(p["length"])),
                {"length": _P(5, 30, 1, 10)}, "RVI（SMA 近似）", "动量")
IND["ind_stc"] = ("Schaff Trend Cycle", lambda d, p: ti.stc(d["close"], int(p["fast"]), int(p["slow"]), int(p["cycle"])),
                {"fast": _P(10, 30, 1, 23), "slow": _P(30, 70, 5, 50), "cycle": _P(5, 20, 1, 10)},
                "STC（MACD 的循环随机化，近似实现）", "趋势/周期")
IND["ind_stochrsi"] = ("Stochastic RSI", lambda d, p: ti.stochrsi(d["close"], int(p["rsi_n"]), int(p["stoch_n"])),
                     {"rsi_n": _P(7, 21, 1, 14), "stoch_n": _P(7, 21, 1, 14)}, "RSI 的随机化", "振荡器")
IND["ind_uo"] = ("Ultimate Oscillator", lambda d, p: ti.uo(d["high"], d["low"], d["close"], int(p["n1"]), int(p["n2"]), int(p["n3"])),
               {"n1": _P(5, 10, 1, 7), "n2": _P(10, 20, 1, 14), "n3": _P(20, 40, 2, 28)}, "Ultimate Oscillator", "动量")
IND["ind_vortex"] = ("Vortex Indicator", lambda d, p: ti.vortex(d["high"], d["low"], d["close"], int(p["length"])),
                   {"length": _P(5, 30, 1, 14)}, "VI+ - VI-", "趋势")
IND["ind_aroon"] = ("Aroon oscillator", _aroon_osc,
                  {"length": _P(5, 40, 1, 14)}, "Aroon up - down (-100..100)", "趋势/反转")
IND["ind_kc"] = ("Keltner position", _kc_pos,
               {"length": _P(10, 40, 5, 20), "mult": _P(1.0, 3.0, 0.5, 2.0)}, "Keltner 通道内相对位置", "通道")
IND["ind_linreg"] = ("Linear Regression resid", lambda d, p: ti.linreg(d["close"], int(p["length"])),
                   {"length": _P(5, 40, 1, 14)}, "滚动线性回归残差（price - fit）", "趋势偏离")
IND["ind_stdev"] = ("Stdev %", lambda d, p: ti.stdev(d["close"], int(p["length"])) / np.maximum(d["close"], EPS),
                  {"length": _P(5, 60, 5, 20)}, "close 的 n 日标准差 / close", "波动")
IND["ind_donchian"] = ("Donchian position", _don_pos,
                     {"length": _P(10, 60, 5, 20)}, "Donchian 通道内相对位置", "通道突破")

# 27 个社区脚本：id -> (name, feature(d,p), params, core_logic)
C = {
    "c_dema": ("DEMA", lambda d, p: tc.c_dema(d, int(p["length"])), {"length": _P(5, 50, 2, 14)}, "2*EMA-EMA(EMA)"),
    "c_alma": ("ALMA (community)", lambda d, p: tc.c_alma(d, int(p["length"])), {"length": _P(5, 30, 2, 9)}, "ALMA 源码实现"),
    "c_lwma": ("LWMA", lambda d, p: tc.c_lwma(d, int(p["length"])), {"length": _P(5, 60, 5, 14)}, "线性加权均线"),
    "c_ao": ("AO (community)", lambda d, p: tc.c_ao(d, int(p["fast"]), int(p["slow"])),
             {"fast": _P(3, 10, 1, 5), "slow": _P(20, 60, 2, 34)}, "Awesome Oscillator 源码实现"),
    "c_cmo": ("CMO (community)", lambda d, p: tc.c_cmo(d, int(p["length"])), {"length": _P(5, 30, 2, 9)}, "Chande CMO"),
    "c_coppock": ("Coppock", lambda d, p: tc.c_coppock(d, int(p["length"]), int(p["l1"]), int(p["l2"])),
                  {"length": _P(5, 20, 1, 10), "l1": _P(10, 20, 1, 14), "l2": _P(8, 16, 1, 11)}, "Coppock Curve"),
    "c_demarker": ("DeMarker", lambda d, p: tc.c_demarker(d, int(p["length"])), {"length": _P(5, 30, 1, 14)}, "DeMarker"),
    "c_kairi": ("Kairi", lambda d, p: tc.c_kairi(d, int(p["length"])), {"length": _P(5, 30, 1, 14)}, "Kairi Relative Index"),
    "c_ppo": ("PPO (community)", lambda d, p: tc.c_ppo(d, int(p["fast"]), int(p["slow"]), int(p["sig"])),
              {"fast": _P(6, 20, 2, 12), "slow": _P(20, 40, 2, 26), "sig": _P(5, 12, 1, 9)}, "PPO 源码实现"),
    "c_pgo": ("PGO (community)", lambda d, p: tc.c_pgo(d, int(p["length"])), {"length": _P(5, 30, 1, 14)}, "Pretty Good Oscillator"),
    "c_damping": ("Damping Index", lambda d, p: tc.c_damping(d, int(p["n"])), {"n": _P(3, 10, 1, 5)}, "sma[1]/sma[6] 阻尼"),
    "c_natr": ("NATR", lambda d, p: tc.c_natr(d, int(p["length"])), {"length": _P(5, 30, 1, 14)}, "100*ATR/close"),
    "c_volratio": ("Volatility Ratio", lambda d, p: tc.c_volratio(d, int(p["length"])), {"length": _P(5, 30, 1, 14)}, "tr/(max-min)"),
    "c_mayer": ("Mayer Multiple", lambda d, p: tc.c_mayer(d, int(p["length"])), {"length": _P(50, 250, 50, 200)}, "price/SMA"),
    "c_klinger": ("Klinger VO", lambda d, p: tc.c_klinger(d, int(p["fast"]), int(p["slow"])),
                  {"fast": _P(20, 50, 2, 34), "slow": _P(40, 80, 5, 55)}, "Klinger Volume Oscillator"),
    "c_nvi": ("NVI (community)", lambda d, p: tc.c_nvi(d), {}, "Negative Volume Index（初始 100）"),
    "c_pvi": ("PVI (community)", lambda d, p: tc.c_pvi(d), {}, "Positive Volume Index（初始 100）"),
    "c_pvt": ("PVT", lambda d, p: tc.c_pvt(d), {}, "Price Volume Trend（累计）"),
    "c_netvol": ("Net Volume", lambda d, p: tc.c_netvol(d), {}, "sign(Δclose)*volume"),
    "c_kurtosis": ("Kurtosis", lambda d, p: tc.c_kurtosis(d, int(p["mom_len"]), int(p["fast"]), int(p["slow"])),
                   {"mom_len": _P(2, 6, 1, 3), "fast": _P(30, 100, 2, 66), "slow": _P(2, 8, 1, 3)}, "Kurtosis (FK-FSK)"),
    "c_kendall": ("Kendall tau(c,v)", lambda d, p: tc.c_kendall(d, int(p["n"])), {"n": _P(10, 40, 5, 20)},
                  "滚动 Kendall tau（close vs volume，原跨品种→同标的两序列适配）"),
    "c_mad": ("MAD", lambda d, p: tc.c_mad(d, int(p["n"])), {"n": _P(5, 30, 1, 14)}, "Mean Absolute Deviation"),
    "c_accel_bands": ("Acceleration Bands", lambda d, p: tc.c_accel_bands(d, int(p["n"]), p["factor"]),
                      {"n": _P(10, 40, 5, 20), "factor": _P(0.0005, 0.003, 0.0005, 0.001)}, "Acceleration Bands 位置"),
    "c_iqr_bands": ("IQR Bands", lambda d, p: tc.c_iqr_bands(d, int(p["n"]), p["mult"]),
                    {"n": _P(7, 30, 1, 14), "mult": _P(1.0, 3.0, 0.5, 1.5)}, "四分位带位置"),
    "c_zscore": ("Z-Score", lambda d, p: tc.c_zscore(d, int(p["n"])), {"n": _P(5, 60, 5, 14)}, "z=(close-sma)/stdev"),
    "c_ulcer": ("Ulcer (community)", lambda d, p: tc.c_ulcer(d, int(p["n"])), {"n": _P(5, 40, 1, 14)}, "Ulcer Index 源码实现"),
    "c_vortex_bands": ("Vortex Bands", lambda d, p: tc.c_vortex_bands(d, int(p["n"]), p["mult"]),
                       {"n": _P(10, 40, 5, 20), "mult": _P(1.0, 3.0, 0.5, 2.0)}, "Vortex Bands (close-basis)/dev"),
}

# 社区脚本 → vendor 相对路径
COMMUNITY_PATHS = {
    "c_dema": "movings/double_exponential_moving_average.pine",
    "c_alma": "movings/arnaud_legoux_moving_average.pine",
    "c_lwma": "movings/linear_weighted_moving_average.pine",
    "c_ao": "oscillators/awesome_oscillator.pine",
    "c_cmo": "oscillators/chande_momentum_oscillator.pine",
    "c_coppock": "oscillators/coppock_curve.pine",
    "c_demarker": "oscillators/demarker.pine",
    "c_kairi": "oscillators/kairi_relative_index.pine",
    "c_ppo": "oscillators/percentage_price_oscillator.pine",
    "c_pgo": "oscillators/pretty_good_oscillator.pine",
    "c_damping": "volatility/damping_index.pine",
    "c_natr": "volatility/normalized_average_true_range.pine",
    "c_volratio": "volatility/volatility_ratio.pine",
    "c_mayer": "volatility/mayer_multiple.pine",
    "c_klinger": "volume/klinger_volume_oscillator.pine",
    "c_nvi": "volume/negative_volume_index.pine",
    "c_pvi": "volume/positive_volume_index.pine",
    "c_pvt": "volume/price_volume_trend.pine",
    "c_netvol": "volume/net_volume.pine",
    "c_kurtosis": "statistics/kurtosis_indicator.pine",
    "c_kendall": "statistics/kendall_rank_correlation_coefficient.pine",
    "c_mad": "research/mean_absolute_deviation.pine",
    "c_accel_bands": "bands_and_channels/acceleration_bands.pine",
    "c_iqr_bands": "bands_and_channels/interquartile_range_bands.pine",
    "c_zscore": "statistics/z_score.pine",
    "c_ulcer": "volatility/ulcer_index.pine",
    "c_vortex_bands": "bands_and_channels/vortex_bands.pine",
}


class TVAsset:
    """统一接口封装。"""

    def __init__(self, spec: dict):
        self.spec = spec

    # ---- 三接口 ----
    def extract_features(self, df, params=None):
        p = _defaults(self.spec["params"])
        if params:
            p.update(params)
        if self.spec["kind"] == "strategy":
            st = self.spec["signal"](df, p)
            return st.astype(float)
        return self.spec["feature"](df, p)

    def generate_signals(self, df, params=None):
        p = _defaults(self.spec["params"])
        if params:
            p.update(params)
        if self.spec["kind"] == "strategy":
            return self.spec["signal"](df, p)
        f = self.spec["feature"](df, p)
        med = np.nanmedian(f, axis=1, keepdims=True)
        return f > med

    def get_param_space(self):
        return dict(self.spec["params"])


def _build():
    assets: list[dict] = []
    # 23 策略
    for k, (fn, name, verified) in ts.STRATEGIES.items():
        assets.append({
            "id": f"st_{k}", "kind": "strategy", "name": name, "type": "strategy",
            "pine_version": "v5 (官方帮助页示例)",
            "source_availability": "official_docs_rebuild（文档重建，非原码）",
            "core_logic": f"内置策略（文档重建）：{name}",
            "ashare_fit": "横截面 long-only（state 矩阵）+ 涨跌停/停牌/T+1；20 日动量 tie-break",
            "verified": bool(verified),
            "params": {"risk_stop": _P(0.0, 0.3, 0.05, 0.0, "Risk")},
            "feature": None,
            "signal": (lambda d, p, f=fn: ts.apply_ashare_mask(f(d), d["close"])),
            "port_fn": f"tv_strategies.{k}",
        })
    # 50 指标
    for k, (name, fp, params, logic, fit) in IND.items():
        assets.append({
            "id": k, "kind": "indicator", "name": name, "type": "study",
            "pine_version": "v5 ta.* / 官方文档公式",
            "source_availability": "TradingView ta.* 官方文档公式（向量化重建）",
            "core_logic": logic, "ashare_fit": fit, "verified": True,
            "params": params, "feature": fp, "signal": None, "port_fn": f"tv_indicators.{k}",
        })
    # 27 社区
    for k, (name, fp, params, logic) in C.items():
        assets.append({
            "id": k, "kind": "community", "name": name, "type": "study",
            "pine_version": "v4/v5 (见源码头)",
            "source_availability": "open-source (GPL-3.0, pinecoders/tradingview-pinescript-indicators)",
            "core_logic": logic,
            "ashare_fit": "纯函数指标；可作横截面因子",
            "verified": True, "params": params, "feature": fp, "signal": None,
            "port_fn": f"tv_community.{k}",
            "source_path": COMMUNITY_PATHS.get(k),
            "license": "GPL-3.0",
        })
    return assets


ASSETS: list[dict] = _build()
BY_ID = {a["id"]: a for a in ASSETS}
assert len(ASSETS) == 100, len(ASSETS)


def get(asset_id: str) -> TVAsset:
    return TVAsset(BY_ID[asset_id])


def ids_by_kind(kind: str) -> list[str]:
    return [a["id"] for a in ASSETS if a["kind"] == kind]
