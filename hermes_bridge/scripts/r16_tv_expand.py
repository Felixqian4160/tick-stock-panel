#!/usr/bin/env python3
"""R16 四、TV 资产扩展学习：剩余 183 个 .pine 的分类 + 新增 14 个移植 + 评估。

分类规则（可复核，regression）：
  - non_portable：用到 Pine 独有特性（security/request/strategy/barstate/session/drawing/syminfo/time…）
  - duplicate_of_r15：文件 stem 与 R15 已做资产同名同义（sma/ema/wma/hma/kama/psar/supertrend/cci/mfi/mass/pmo/stochastic/stc/tsi/trix/obv）
  - portable_new：其余可按公式直译 → 本轮 port 14 个（tv_expand.py），其余记 backlog
产物：out/r16_tv_expand.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402
import tv_assets as ta  # noqa: E402
import tv_expand as tve  # noqa: E402
import tv_indicators as ti  # noqa: E402
from adaptive_lab import load_pool_mask  # noqa: E402

OUT = HERE / "out"
ROOT = HERE / "vendor" / "tradingview" / "pinecoders_tradingview-pinescript-indicators"
NON = ["security(", "request.", "strategy.", "barstate", "timenow", "session.", "chart.", "line.new",
       "label.new", "box.new", "table.", "syminfo", "heikin", "renko", "kagi",
       "point_and_figure", "array.new", "matrix.", "varip", "time(", "timeframe", "polyline",
       "tickerid", "ticker.new"]
DUP_STEMS = {"simple_moving_average", "exponential_moving_average", "weighted_moving_average",
             "hull_moving_average", "kaufman_adaptive_moving_average", "parabolic_sar", "supertrend",
             "cci_commodity_channel_index", "mfi_money_flow_index", "mass_index",
             "price_momentum_oscillator", "stochastic", "stc_schaff_trend_cycle",
             "tsi_true_strength_index", "trix", "on_balance_volume"}
PATHS = {"exp_adema": "movings/alpha_decreasing_exponential_moving_average.pine",
         "exp_lsma": "movings/least_squares_moving_average.pine",
         "exp_vhf": "oscillators/vertical_horizontal_filter.pine",
         "exp_gapo": "volatility/gopalakrishnan_range_index.pine",
         "exp_mgm": "movings/moving_geometric_mean.pine",
         "exp_rms": "movings/moving_quadratic_mean.pine",
         "exp_rwi": "oscillators/random_walk_index.pine",
         "exp_dwma": "movings/double_weighted_moving_average.pine",
         "exp_lma": "movings/leo_moving_average.pine",
         "exp_median": "movings/moving_median.pine",
         "exp_tma": "movings/triangular_moving_average.pine",
         "exp_disparity": "oscillators/disparity_index.pine",
         "exp_ac": "oscillators/accelerator_oscillator.pine",
         "exp_trd": "oscillators/true_range_double.pine",
         "exp_ahma": "movings/ahrens_moving_average.pine",
         "exp_madb": "bands_and_channels/mean_absolute_deviation_bands.pine",
         "exp_distwma": "movings/distance_weighted_moving_average.pine",
         "exp_cma": "movings/corrected_moving_average.pine",
         "exp_fwma": "movings/fibonacci_weighted_moving_average.pine",
         "exp_swma_s": "movings/sine_weighted_moving_average.pine",
         "exp_sewma": "movings/self_weighted_moving_average.pine",
         "exp_mhlma": "movings/middle_high_low_moving_average.pine",
         "exp_hema": "movings/holt_exponential_moving_average.pine",
         "exp_mhm": "movings/moving_harmonic_mean.pine",
         "exp_trimean": "movings/trimean.pine",
         "exp_pema": "movings/pentuple_exponential_moving_average.pine",
         "exp_qma": "movings/quick_moving_average.pine",
         "exp_zlema": "movings/zero_lag_exponential_moving_average.pine",
         "exp_spma15": "movings/spencer_15_point_moving_average.pine",
         "exp_dosc": "oscillators/derivative_oscillator.pine",
         "exp_didi": "oscillators/didi_index.pine",
         "exp_inertia": "oscillators/dorsey_inertia.pine",
         "exp_tii": "oscillators/trend_intensity_index.pine",
         "exp_tdi": "oscillators/trend_detection_index.pine",
         "exp_tpi": "oscillators/total_power_indicator.pine",
         "exp_rrsi": "oscillators/rapid_rsi.pine",
         "exp_rmi": "oscillators/relative_momentum_index.pine",
         "exp_sroc": "oscillators/smoothed_rate_of_change.pine",
         "exp_rosc": "oscillators/regression_oscillator.pine",
         "exp_repulse": "oscillators/repulse.pine",
         "exp_stiff": "oscillators/stiffness_indicator.pine",
         "exp_tscore": "oscillators/trendscore.pine",
         "exp_rocket": "oscillators/rocket_rsi.pine",
         "exp_pwma": "movings/parabolic_weighted_moving_average.pine",
         "exp_idwma": "movings/inverse_distance_weighted_moving_average.pine",
         "exp_wmma": "movings/wilder_modified_moving_average.pine",
         "exp_shmma": "movings/sharp_modified_moving_average.pine",
         "exp_hwma": "movings/henderson_weighted_moving_average.pine",
         "exp_mcginley": "movings/mcginley_dynamic.pine",
         "exp_regema": "movings/regularized_exponential_moving_average.pine",
         "exp_pvo": "oscillators/percentage_volume_oscillator.pine",
         "exp_cog": "oscillators/center_of_gravity_oscillator.pine",
         "exp_rmta": "movings/recursive_moving_trend_average.pine",
         "exp_asi": "oscillators/accumulative_swing_index.pine",
         "exp_arsi": "oscillators/asymmetrical_rsi.pine",
         "exp_dmidyn": "oscillators/dynamic_momentum_index.pine",
         "exp_ergodic": "oscillators/ergodic_oscillator.pine",
         "exp_imi": "oscillators/intraday_momentum_index.pine",
         "exp_pmo": "oscillators/price_momentum_oscillator.pine",
         "exp_smi": "oscillators/stochastic_momentum_index.pine",
         "exp_vmacd": "oscillators/v_macd.pine",
         "exp_vwmacd": "oscillators/vw_macd.pine",
         "exp_rss": "oscillators/relative_spread_strength.pine",
         "exp_kband": "bands_and_channels/kirshenbaum_bands.pine",
         "exp_machan": "bands_and_channels/moving_average_channel.pine",
         "exp_starc": "bands_and_channels/stoller_average_range_channels.pine",
         "exp_ao": "oscillators/awesome_oscillator.pine",
         "exp_cmo": "oscillators/chande_momentum_oscillator.pine",
         "exp_coppock": "oscillators/coppock_curve.pine",
         "exp_demarker": "oscillators/demarker.pine",
         "exp_kri": "oscillators/kairi_relative_index.pine",
         "exp_dema": "movings/double_exponential_moving_average.pine",
         "exp_lwma": "movings/linear_weighted_moving_average.pine",
         "exp_qema": "movings/quadruple_exponential_moving_average.pine",
         "exp_spma21": "movings/spencer_21_point_moving_average.pine",
         "exp_t3": "movings/t3_moving_average.pine",
         "exp_mnma": "movings/mcnicholl_moving_average.pine",
         "exp_mhma": "movings/multiple_hull_moving_average.pine",
         "exp_rmf": "movings/recursive_median_filter.pine",
         "exp_gf": "movings/gaussian_filter.pine",
         "exp_evwma": "movings/elastic_volume_weighted_moving_average.pine",
         "exp_vidya": "movings/vidya_variable_index_dynamic_average.pine",
         "exp_essf": "movings/ehlers_super_smoother_filter.pine",
         "exp_firf": "movings/finite_impulse_response_filter.pine",
         "exp_edcf": "movings/ehlers_distance_coefficient_filter.pine",
         "exp_gator": "oscillators/gator_oscillator.pine",
         "exp_rvi": "oscillators/relative_volatility_index.pine",
         "exp_rsi_pc": "oscillators/rsi_relative_strength_index.pine",
         "exp_scrsi": "oscillators/stochastic_connors_rsi.pine",
         "exp_tlmo": "oscillators/tick_line_momentum_oscillator.pine",
         "exp_tcf": "oscillators/trend_continuation_factor.pine",
         "exp_ttf": "oscillators/trend_trigger_factor.pine",
         "exp_pci": "oscillators/phase_change_index.pine",
         "exp_ravi": "oscillators/range_action_verification_index.pine",
         "exp_nrvi": "oscillators/normalized_relative_vigor_index.pine",
         "exp_psk": "oscillators/pring_special_k.pine",
         "exp_pvol": "volume/percent_volume.pine",
         "exp_accdist": "volume/accumulation_distribution_line.pine",
         "exp_mom_pc": "research/momentum.pine",
         "exp_roc_pc": "research/rate_of_change.pine",
         "exp_prank_shim": "research/percentrank_bug.pine",
         "exp_nrtr": "trailing_stops/nrtr_nick_rypock_trailing_reverse.pine",
         "exp_decycler": "oscillators/ehlers_decycler_oscillator.pine",
         "exp_roofing": "oscillators/ehlers_roofing_filter.pine",
         "exp_cyber": "oscillators/ehlers_cyber_cycle.pine",
         "exp_eli": "movings/ehlers_leading_indicator.pine",
         "exp_edsma": "movings/ehlers_deviation_scaled_moving_average.pine",
         "exp_estoch": "oscillators/ehlers_stochastic.pine",
         "exp_escc": "oscillators/ehlers_stochastic_cyber_cycle.pine",
         "exp_espf": "oscillators/ehlers_super_passband_filter.pine",
         "exp_tdld": "oscillators/ehlers_triple_delay_line_detrender.pine",
         "exp_bf": "movings/butterworth_filter.pine",
         "exp_hampel": "movings/hampel_filter.pine",
         "exp_fswma": "movings/farey_sequence_weighted_moving_average.pine",
         "exp_arsima": "movings/adaptive_rsi_moving_average.pine",
         "exp_bama": "movings/bryant_adaptive_moving_average.pine",
         "exp_frama": "movings/fractal_adaptive_moving_average.pine",
         "exp_aama": "movings/apirine_adaptive_moving_average.pine",
         "exp_aema": "movings/apirine_adaptive_exponential_moving_average.pine",
         "exp_laguerre": "movings/laguerre_filter.pine",
         "exp_iirf": "movings/infinite_impulse_response_filter.pine",
         "exp_rmf_osc": "movings/recursive_median_oscillator.pine",
         "exp_fosc": "oscillators/forecast_oscillator.pine",
         "exp_dcf2": "movings/distance_coefficient_filter.pine",
         "exp_lrsi": "oscillators/laguerre_rsi.pine",
         "exp_sarsi": "oscillators/self_adjusting_rsi.pine",
         "exp_rainbow": "oscillators/rainbow_oscillator.pine",
         "exp_efdso": "oscillators/ehlers_fisherized_deviation_scaled_oscillator.pine",
         "exp_oef": "movings/ehlers_optimum_elliptic_filter.pine",
         "exp_moef": "movings/ehlers_modified_optimum_elliptic_filter.pine",
         "exp_jma": "movings/jurik_moving_average.pine",
         "exp_rmo": "oscillators/recursive_median_oscillator.pine",
         "exp_ath_drop": "statistics/all_time_high_percent_drop.pine",
         "exp_ath_days": "statistics/all_time_high_days.pine",
         "exp_ytd": "statistics/ytd_year_to_date_percent_return.pine",
         "exp_rsx": "oscillators/rsx.pine",
         "exp_jurik_rsx": "oscillators/jurik_rsx.pine",
         "exp_lrsi_fe": "oscillators/laguerre_rsi_self_adjusting_alpha_with_fractals_energy.pine",
         "exp_mesa": "movings/ehlers_mesa_adaptive_moving_averages.pine",
         "exp_esam": "oscillators/ehlers_smoothed_adaptive_momentum.pine",
         "exp_halftrend": "trailing_stops/halftrend.pine"}

IS, OOS = bt.IS, bt.OOS
OFFSETS = (0, 1, 2, 3, 4)
COST = a.COST_RT


def _cs_rank(A):  # noqa: N803
    return pd.DataFrame(A).rank(axis=1, pct=True).to_numpy()


def main() -> int:
    used = {a_.get("source_path") for a_ in ta.ASSETS if a_["kind"] == "community"}
    allf = [x.strip() for x in (ROOT / "tree_paths.txt").read_text().splitlines() if x.strip().endswith(".pine")]
    rem = sorted(set(allf) - used)
    nonp, dup, portnew = [], [], []
    for p in rem:
        txt = (ROOT / p.replace("/", "_")).read_text(errors="ignore")
        if p.split("/")[1].replace(".pine", "") in DUP_STEMS:
            dup.append(p)
        elif any(k in txt for k in NON):
            nonp.append(p)
        else:
            portnew.append(p)
    from collections import Counter
    print("total", len(allf), "used", len(used), "rem", len(rem),
          "nonportable", len(nonp), "dup", len(dup), "portable_new", len(portnew))

    # ── 评估新增 14 个（同 R15 单因子 harness，813 池）──
    dates, x, vol, br, mom = bt.load_core()  # noqa: RUF059
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    pool = load_pool_mask(dates, syms)
    ohlc = ti.load_ohlcv()
    c = ohlc["close"]
    fwd20 = np.full_like(c, np.nan)
    fwd20[:-20] = c[20:] / c[:-20] - 1.0

    def eval_score(score):
        sc = np.where(pool[None, :], score, np.nan)
        pi, po = [], []
        for k in OFFSETS:
            wm, cd = bt.build_wm(sc, k, 50, vol, 20, "equal")
            p = (wm * x).sum(axis=1)
            p[cd] -= COST
            pi.append(a.m_metrics(p, dates, *IS))
            po.append(a.m_metrics(p, dates, *OOS))
        return a.m_agg(pi), a.m_agg(po)

    rows = []
    for k, (fn, name, params) in tve.EXPANDED.items():
        f = tve.run(fn, ohlc, params)
        # IS rank IC 定方向
        ds = np.array([str(d) for d in dates])
        m = (ds >= IS[0]) & (ds <= IS[1])
        rf = _cs_rank(f)[m]
        rr = _cs_rank(fwd20)[m]
        ics = []
        for i in range(rf.shape[0]):
            ok = np.isfinite(rf[i]) & np.isfinite(rr[i])
            if ok.sum() > 50:
                ics.append(float(np.corrcoef(rf[i][ok], rr[i][ok])[0, 1]))
        ic = float(np.mean(ics)) if ics else 0.0
        direction = 1.0 if ic >= 0 else -1.0
        is_m, oos_m = eval_score(_cs_rank(f) * direction)
        rows.append({"id": k, "name": name, "path": PATHS[k], "ic_is": ic, "direction": direction,
                     "is": is_m, "oos": oos_m,
                     "consistency_ok": bool(oos_m["calmar"] is not None and is_m["calmar"] is not None
                                            and oos_m["calmar"] >= 0.5 * is_m["calmar"])})
        print("  ", k, round(ic, 4), round(oos_m["cagr"] or 0, 3), round(oos_m["calmar"] or 0, 2))

    res = {"round": "R16", "tv_expansion": {
        "total_pine": len(allf), "used_r15": len(used), "remaining": len(rem),
        "classification": {"non_portable": len(nonp), "duplicate_of_r15": len(dup),
                           "portable_new": len(portnew), "ported_this_round": len(tve.EXPANDED),
                           "backlog": len(portnew) - len(tve.EXPANDED)},
        "non_portable_categories": dict(Counter(p.split("/")[0] for p in nonp)),
        "duplicate_paths": dup,
        "ported_ids": list(tve.EXPANDED),
        "backlog_sample": sorted(set(portnew) - set(PATHS.values()))[:40],
        "new_assets": rows,
        "note": "backlog = portable_new 未移植（单轮工作量）；non_portable 逐类原因：Pine 独有特性（security/strategy/drawing/session/time 等）",
    }}
    (OUT / "r16_tv_expand.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float),
                                            encoding="utf-8")
    print("WROTE out/r16_tv_expand.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
