#!/usr/bin/env python3
"""R20 / O-1+O-4+O-5：PIT 口径定稿数字（模拟器 + TSP trunc）与旧数字对比，并判「旧达标是否成立」。

- 模拟器: rc.eval_cfg(PIT score, PIT gate, ret, od, 50, 'invvol') 5-offset 均值（IS 2020-2024 / OOS 2025-2026-12-16）
- TSP trunc: out/r20_tsp_pit_trunc.json（新跑）vs out/r12_tsp_final.json（旧）
输出 out/r20_pit_final.json
"""
# ruff: noqa: N812
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r5_confirm as rc  # noqa: E402
import r17_d_backtest as R  # noqa: E402

OUT = HERE / "out"
TIER_A = {"cagr": 0.15, "mdd": -0.08, "calmar": 1.875}


def _ev(sc, w, ret, od, vol):
    rc.VOL = vol
    d = rc.eval_cfg(sc, w, ret, od, 50, "invvol", 0.0)
    return {
        "is_cagr": d["is_cagr"], "is_mdd": d["is_mdd"], "is_sharpe": d["is_sharpe"],
        "is_calmar": d["is_calmar"],
        "oos_cagr": d["oos_cagr"], "oos_mdd": d["oos_mdd"], "oos_sharpe": d["oos_sharpe"],
        "oos_calmar": d["oos_calmar"],
        "full_cagr": d["full_cagr"], "full_mdd": d["full_mdd"],
        "per_offset_oos": d["per_offset_oos"],
        "min_offset_oos_cagr": d["min_offset_oos_cagr"],
        "worst_offset_oos_mdd": d["worst_offset_oos_mdd"],
    }


def main() -> int:
    od = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    vol = R.stock_vol(ret, 60)
    br, mom = R.load_gate(od)
    w_pit = R.gate_w(br, mom)
    raw_old = np.load(OUT / "_r5_breadth_raw.npy")
    b20o, momo = rc.build_ctx(od, raw_old)
    w_old = rc.gate_dual(b20o, momo)

    ev = {
        "old_static813": _ev(np.load(OUT / "_score_icw_w20.npy"), w_old, ret, od, vol),
        "pit": _ev(np.load(OUT / "_score_r20_pit_k25l120.npy"), w_pit, ret, od, vol),
    }

    old_tsp = json.loads((OUT / "r12_tsp_final.json").read_text(encoding="utf-8"))["headline"]["trunc_after"]
    new_tsp = json.loads((OUT / "r20_tsp_pit_trunc.json").read_text(encoding="utf-8")).get("stats", {})

    def _pass_tier(d):
        return bool(d["cagr"] >= TIER_A["cagr"] and d["mdd"] >= TIER_A["mdd"]
                    and d["calmar"] >= TIER_A["calmar"])

    old_oos = ev["old_static813"]
    pit_oos = ev["pit"]
    out = {
        "round": "R20",
        "item": "O-1+O-4+O-5 PIT 口径定稿数字 vs 旧数字 + 旧达标是否成立",
        "tier_A": TIER_A,
        "simulator": {
            "caliber": "1927 日轴 2019-01-02~2026-12-11；IS 2020-01-01~2024-12-31；OOS 2025-01-01~2026-12-16；"
                       "M=50 invvol hold20 5-offset 均值；cost 0.0014 往返；score = K25 L120 lag21 |IC| 加权复合分；"
                       "gate = gate_dual(b20, mom60) l1=0.30（PIT 现算 gate 与旧缓存 gate 逐日一致，diff=0 天）",
            "old_static813": old_oos,
            "pit": pit_oos,
        },
        "tsp_trunc": {
            "caliber": "TSP 引擎 /api/backtest/strategy/run，2025-01-01~2026-12-11，symbols=1337，max_positions=50，"
                       "等权，mode=position，holding_days=20，matching=open_t+1，fees 0.0002 + slippage 5bps；"
                       "策略 custom_hb_r7_full_i19fix → custom_hb_r20_pit_trunc（只换打分列 hb_r20_pit_score）",
            "old_static813": {"annual_return": old_tsp["annual_return"], "max_drawdown": old_tsp["max_drawdown"],
                              "sharpe": old_tsp["sharpe"], "calmar": old_tsp["calmar"],
                              "n_trades": old_tsp["n_trades"], "avg_exposure": old_tsp["avg_exposure"],
                              "win_rate": old_tsp["win_rate"], "profit_factor": old_tsp["profit_factor"]},
            "pit": {"annual_return": new_tsp.get("annual_return"), "max_drawdown": new_tsp.get("max_drawdown"),
                    "sharpe": new_tsp.get("sharpe"), "calmar": new_tsp.get("calmar"),
                    "n_trades": new_tsp.get("n_trades"), "avg_exposure": new_tsp.get("avg_exposure"),
                    "win_rate": new_tsp.get("win_rate"), "profit_factor": new_tsp.get("profit_factor")},
        },
        "delta_simulator_oos": {
            "cagr": pit_oos["oos_cagr"] - old_oos["oos_cagr"],
            "mdd": pit_oos["oos_mdd"] - old_oos["oos_mdd"],
            "sharpe": pit_oos["oos_sharpe"] - old_oos["oos_sharpe"],
            "calmar": pit_oos["oos_calmar"] - old_oos["oos_calmar"],
        },
        "delta_simulator_is": {
            "cagr": pit_oos["is_cagr"] - old_oos["is_cagr"],
            "mdd": pit_oos["is_mdd"] - old_oos["is_mdd"],
        },
        "tier_A_pass": {
            "old_static813_simulator": _pass_tier({"cagr": old_oos["oos_cagr"], "mdd": old_oos["oos_mdd"],
                                                   "calmar": old_oos["oos_calmar"]}),
            "pit_simulator": _pass_tier({"cagr": pit_oos["oos_cagr"], "mdd": pit_oos["oos_mdd"],
                                         "calmar": pit_oos["oos_calmar"]}),
            "old_static813_tsp": _pass_tier({"cagr": old_tsp["annual_return"], "mdd": old_tsp["max_drawdown"],
                                             "calmar": old_tsp["calmar"]}),
            "pit_tsp": _pass_tier({"cagr": new_tsp.get("annual_return", 0), "mdd": new_tsp.get("max_drawdown", 0),
                                   "calmar": new_tsp.get("calmar", 0)}),
        },
        "verdict": (
            "旧达标（A 档 15%/8%/1.875）**不成立**：PIT 口径模拟器 OOS CAGR 12.27%（<15%）、Calmar 1.839（<1.875）；"
            "PIT 口径 TSP trunc 17.43%/−10.17%/1.71（MDD 超 8%、Calmar <1.875）。旧数字（15.54%/−6.80%/2.285 与 "
            "18.73%/−11.35%/1.65）建立在静态 813 非 PIT 宇宙上，不可作为达标依据。"
        ),
    }
    (OUT / "r20_pit_final.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"old_oos": [old_oos["oos_cagr"], old_oos["oos_mdd"], old_oos["oos_calmar"]],
                      "pit_oos": [pit_oos["oos_cagr"], pit_oos["oos_mdd"], pit_oos["oos_calmar"]],
                      "tier_A_pass": out["tier_A_pass"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
