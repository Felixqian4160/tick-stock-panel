"""第五轮定稿：双闸门策略的 5 相位 + 两套对照 (a)(b) + 达标判定。

策略（IS 选参得到）：
  打分  icw_small：panel_w20（248 技术因子）→ 全市场 150 只最小市值 ∩ 813 池 作候选宇宙
        → trailing 平均 |IC|（L=120, lag=21）取 top-25 因子 → |IC| 加权合成横截面分位 rank 复合分
  持仓  M=50，逆波动加权（1/vol60），每 20 交易日换仓，5 相位取均值
  暴露  w = min( breadth20 阶梯, momentum60 阶梯 )，均以 l1=0.3 为中档、空仓为低档
          breadth20 > 0.65 → 1.0 ；> 0.20 → l1 ；else 0
          mom60     > 0.00 → 1.0 ；> -0.10 → l1 ；else 0

用法: ../backend/.venv/bin/python scripts/r5_confirm.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_combo import smooth  # noqa: E402
from r5_exposure import OUT  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402
from regime_core import FV_DIR, YEARS  # noqa: E402

OFFSETS = (0, 1, 2, 3, 4)
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
M_POS = 50
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10


def market_mom60(dates: np.ndarray) -> np.ndarray:
    cache = OUT / "_r5_mom60.npy"
    if cache.is_file():
        return np.load(cache)
    acc = {}
    for y in YEARS:
        p = FV_DIR / f"{y}.parquet"
        if not p.is_file():
            continue
        df = pl.read_parquet(p, columns=["date", "mkt_ret_1d"])
        for d, r in df.group_by("date").agg(pl.col("mkt_ret_1d").first()).iter_rows():
            if r is not None:
                acc[str(d)] = float(r)
    r = np.array([acc.get(str(d), np.nan) for d in dates])
    nav = np.cumprod(1 + np.nan_to_num(r))
    mom = np.full(r.size, np.nan)
    for t in range(61, r.size):
        mom[t] = nav[t - 1] / nav[t - 61] - 1.0
    np.save(cache, mom)
    return mom


def build_ctx(dates, raw):
    b20 = np.r_[np.nan, smooth(raw, 20)[:-1]]
    mom = np.r_[np.nan, market_mom60(dates)[:-1]]
    return b20, mom


def gate_dual(b20, mom, l1=L1):
    gb = np.where(b20 > B_HI, 1.0, np.where(b20 > B_LO, l1, 0.0))
    gm = np.where(mom > M_HI, 1.0, np.where(mom > M_LO, l1, 0.0))
    return np.minimum(gb, gm)


def eval_cfg(score, w, ret, dates, m_pos, mode, sw=0.0, ports=None):
    per = {"is": [], "oos": [], "full": []}
    ph = []
    for k in OFFSETS:
        port = (ports[k] if ports is not None
                else simulate_weighted(ret, score, k, 20, m_pos, VOL, mode, sw))
        dw = np.abs(np.diff(np.r_[1.0, w]))
        po = apply_exposure(port, w) - COST_RATE * dw
        mi, mo, mf = (metrics(po, dates, *IS), metrics(po, dates, *OOS),
                      metrics(po, dates, IS[0], OOS[1]))
        per["is"].append(mi)
        per["oos"].append(mo)
        per["full"].append(mf)
        ph.append({"offset": k, "oos_cagr": mo["cagr"], "oos_mdd": mo["mdd"],
                   "oos_sharpe": mo["sharpe"]})
    out = {}
    for tag in ("is", "oos", "full"):
        for f in ("cagr", "mdd", "sharpe"):
            v = [x[f] for x in per[tag] if x[f] is not None and x[f] == x[f]]
            out[f"{tag}_{f}"] = float(np.mean(v)) if v else None
        c, m = out[f"{tag}_cagr"], out[f"{tag}_mdd"]
        out[f"{tag}_calmar"] = c / abs(m) if (c and m) else None
    out["per_offset_oos"] = ph
    out["min_offset_oos_cagr"] = min(p["oos_cagr"] for p in ph)
    out["worst_offset_oos_mdd"] = min(p["oos_mdd"] for p in ph)
    out["fitness_calmar"] = out["oos_calmar"]
    return out


def main() -> int:
    global VOL
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw = np.load(OUT / "_r5_breadth_raw.npy")
    VOL = stock_vol(ret, 60)
    b20, mom = build_ctx(dates, raw)

    score = np.load(OUT / "_score_icw_w20.npy")
    score_eq = np.load(OUT / "_score_eq_all.npy")
    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))

    w_main = gate_dual(b20, mom, L1)
    ports = {k: simulate_weighted(ret, score, k, 20, M_POS, VOL, "invvol", 0.0) for k in OFFSETS}

    rows = []
    main_r = eval_cfg(score, w_main, ret, dates, M_POS, "invvol", 0.0, ports)
    rows.append({"tag": "strategy", "name": f"w20_icw25_invvol_m50_gate_dual_l1{int(L1*100)}",
                 "desc": "icw_small(w20,K25,L120,lag21,U150) + M50 逆波动 + min(宽度20,动量60) 双闸门 l1=0.3",
                 **main_r})

    # (a) 等权全池（同成本 / 同 5 相位 / 同期间）
    rows.append({"tag": "a_equal_pool", "name": "equal_weight_pool_813",
                 "desc": "813 池 close 等权，每 20 日换仓，无择时",
                 "is_cagr": bench["is_mean"]["cagr"], "is_mdd": bench["is_mean"]["mdd"],
                 "is_sharpe": bench["is_mean"]["sharpe"],
                 "oos_cagr": bench["oos_mean"]["cagr"], "oos_mdd": bench["oos_mean"]["mdd"],
                 "oos_sharpe": bench["oos_mean"]["sharpe"],
                 "full_cagr": bench["full_mean"]["cagr"], "full_mdd": bench["full_mean"]["mdd"],
                 "full_sharpe": bench["full_mean"]["sharpe"],
                 "is_calmar": bench["is_mean"]["cagr"] / abs(bench["is_mean"]["mdd"]),
                 "oos_calmar": bench["oos_mean"]["cagr"] / abs(bench["oos_mean"]["mdd"]),
                 "full_calmar": bench["full_mean"]["cagr"] / abs(bench["full_mean"]["mdd"]),
                 "fitness_calmar": bench["oos_mean"]["cagr"] / abs(bench["oos_mean"]["mdd"])})

    # (b1) 去择时（w≡1）
    rows.append({"tag": "b_no_gate", "name": "same_score_no_timing",
                 "desc": "同打分同 M 同加权，暴露恒为 1（去掉双闸门）",
                 **eval_cfg(score, np.ones_like(w_main), ret, dates, M_POS, "invvol", 0.0, ports)})
    # (b2) 去逆波动加权（等权持仓）
    rows.append({"tag": "b_no_invvol", "name": "same_gate_equal_weight",
                 "desc": "同打分同闸门，组合内等权（去掉逆波动加权）",
                 **eval_cfg(score, w_main, ret, dates, M_POS, "equal", 0.0)})
    # (b3) 去 |IC| 加权（全因子等权打分）
    rows.append({"tag": "b_no_icw", "name": "eqall_score_same_gate",
                 "desc": "全 248 因子等权打分 + 同闸门（去掉 |IC| 加权 top-25 选因子）",
                 **eval_cfg(score_eq, w_main, ret, dates, M_POS, "invvol", 0.0)})
    # (b4) 去单边闸门（只留宽度）
    rows.append({"tag": "b_breadth_only", "name": "breadth_gate_only",
                 "desc": "只用 20 日宽度闸门（去掉动量闸门）",
                 **eval_cfg(score, np.where(b20 > B_HI, 1.0, np.where(b20 > B_LO, L1, 0.0)),
                            ret, dates, M_POS, "invvol", 0.0, ports)})
    # (b5) 去单边闸门（只留动量）
    rows.append({"tag": "b_mom_only", "name": "momentum_gate_only",
                 "desc": "只用 60 日市场动量闸门（去掉宽度闸门）",
                 **eval_cfg(score, np.where(mom > M_HI, 1.0, np.where(mom > M_LO, L1, 0.0)),
                            ret, dates, M_POS, "invvol", 0.0, ports)})

    for r in rows:
        if r.get("fitness_calmar") is None and r.get("oos_calmar"):
            r["fitness_calmar"] = r["oos_calmar"]

    def tier(r):
        c, m = r.get("oos_cagr") or 0, abs(r.get("oos_mdd") or 9)
        if c >= 0.08 and m <= 0.02:
            return "D"
        if c >= 0.10 and m <= 0.03:
            return "C"
        if c >= 0.20 and m <= 0.10:
            return "B"
        if c >= 0.15 and m <= 0.08:
            return "A"
        return "-"

    for r in rows:
        r["tier"] = tier(r)

    strat = rows[0]
    abl = max(rows[1:], key=lambda r: r["fitness_calmar"] or -9)
    out = {
        "generated_at": datetime.now(UTC).astimezone().isoformat(),
        "protocol": {
            "is": IS, "oos": OOS, "cost_round_trip": COST_RATE,
            "offsets": list(OFFSETS), "selection": "IS Calmar（5 年聚合）argmax，同 Calmar 优先 IS CAGR",
            "note": "OOS 仅用于判定，未参与任何参数选择",
        },
        "config": {
            "score": "icw_small w20 K25 L120 lag21 universe=150(全市场最小市值 ∩ 813 池)",
            "m_pos": M_POS, "weight": "invvol(1/vol60)", "hold": 20,
            "gate": {"breadth20_hi": B_HI, "breadth20_lo": B_LO,
                     "mom60_hi": M_HI, "mom60_lo": M_LO, "l1": L1,
                     "rule": "w = min(breadth_ladder, momentum_ladder)"},
        },
        "table": rows,
        "strategy_tier": strat["tier"],
        "beats_a_calmar": (strat["oos_calmar"] or 0) > (rows[1]["oos_calmar"] or 0),
        "beats_a_cagr": (strat["oos_cagr"] or 0) > (rows[1]["oos_cagr"] or 0),
        "beats_b_calmar": (strat["fitness_calmar"] or 0) > (abl["fitness_calmar"] or -9),
        "beats_b_cagr": (strat["oos_cagr"] or 0) > (abl["oos_cagr"] or 0),
        "best_ablation": {"tag": abl["tag"], "name": abl["name"],
                          "oos_cagr": abl["oos_cagr"], "oos_mdd": abl["oos_mdd"],
                          "fitness_calmar": abl["fitness_calmar"]},
        "all_offsets_pass_tier": bool(all(
            p["oos_cagr"] >= 0.15 and abs(p["oos_mdd"]) <= 0.08
            for p in strat["per_offset_oos"])) if strat["tier"] == "A" else None,
    }
    (OUT / "result_r5.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"  {r['tag']:16} {r['name'][:34]:34} IS {r['is_cagr']:+.4f}/{r['is_mdd']:+.4f} "
              f"C={r['is_calmar'] or 0:+.3f} | OOS {r['oos_cagr']:+.4f}/{r['oos_mdd']:+.4f} "
              f"Sh={r['oos_sharpe'] or 0:+.3f} C={r['oos_calmar'] or 0:+.3f} → 档 {r['tier']}")
    print(f"\n  档位: {out['strategy_tier']} | 超(a) Calmar={out['beats_a_calmar']} CAGR={out['beats_a_cagr']} | "
          f"超(b) Calmar={out['beats_b_calmar']} CAGR={out['beats_b_cagr']}")
    print(f"  5 相位全达标: {out['all_offsets_pass_tier']}")
    for p in strat["per_offset_oos"]:
        print(f"    offset {p['offset']}: {p['oos_cagr']:+.4f} / {p['oos_mdd']:+.4f} / {p['oos_sharpe']:+.3f}")
    print(f"[out] {OUT / 'result_r5.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
