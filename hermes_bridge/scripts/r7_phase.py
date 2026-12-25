"""R7-1：相位一致性（单一维度）—— 把「5 相位取均值」换成「5 份资金同时持有」。

审计结论（AUDIT.md 第一条）指出：R5 冠军 5 个 offset 的 CAGR 极差 9.47pp，
只有 1/5 相位单独满足 A 档。本轮的「一维改动」只改**组合方式**：
  旧：5 个 offset 各跑一条完整策略 → 指标取均值（只消噪声，不分散）
  新：5 个 offset 的持仓**同时持有、各 1/5 资金** → 一条收益序列 → 一次指标

其余全部沿用 R5 冠军：w20 / K25 / L120 / lag21 / 面板内最小市值 150∩813 /
M50 / 逆波动(1/vol60) / 双闸门 l1=0.3 / hold 20 / 成本 0.0014 往返。

判定口径（fitness = Calmar）：
  - 主对照 (b) = 回退到 R5 口径（独立指标平均），同脚本 inline 重算
  - 官方 (a) = 813 池等权（读 benchmark.json）
  - 稳健性：按自然年逐年给指标 + 留一相位（5 个子集）

用法：../backend/.venv/bin/python scripts/r7_phase.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402

OUT = BRIDGE / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 50
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10
YEARS_ALL = [("2020", "2020-01-01", "2020-12-31"), ("2021", "2021-01-01", "2021-12-31"),
             ("2022", "2022-01-01", "2022-12-31"), ("2023", "2023-01-01", "2023-12-31"),
             ("2024", "2024-01-01", "2024-12-31"), ("2025", "2025-01-01", "2025-12-31"),
             ("2026", "2026-01-01", "2026-12-16")]


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(x.size, np.nan)
    for t in range(x.size):
        seg = x[max(0, t - n + 1):t + 1]
        if np.isfinite(seg).any():
            out[t] = np.nanmean(seg)
    return out


def gate(b20: np.ndarray, mom: np.ndarray, l1: float = L1) -> np.ndarray:
    gb = np.where(b20 > B_HI, 1.0, np.where(b20 > B_LO, l1, 0.0))
    gm = np.where(mom > M_HI, 1.0, np.where(mom > M_LO, l1, 0.0))
    return np.minimum(gb, gm)


def agg(per: list[dict]) -> dict:
    o = {}
    for f in ("cagr", "mdd", "sharpe"):
        v = [x[f] for x in per if x[f] is not None and x[f] == x[f]]
        o[f] = float(np.mean(v)) if v else None
    o["calmar"] = (o["cagr"] / abs(o["mdd"])) if (o["cagr"] and o["mdd"]) else None
    return o


def one(p: np.ndarray, dates, start: str, end: str) -> dict:
    m = metrics(p, dates, start, end)
    m["calmar"] = (m["cagr"] / abs(m["mdd"])) if (m["cagr"] and m["mdd"]) else None
    return m


def tier(c: float | None, m: float | None) -> str:
    if c is None or m is None:
        return "-"
    c, mm = c, abs(m)
    if c >= 0.08 and mm <= 0.02:
        return "D"
    if c >= 0.10 and mm <= 0.03:
        return "C"
    if c >= 0.20 and mm <= 0.10:
        return "B"
    if c >= 0.15 and mm <= 0.08:
        return "A"
    return "-"


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    vol = stock_vol(ret, 60)

    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom)
    dw = np.abs(np.diff(np.r_[1.0, w]))

    ports, ports_eq = {}, {}
    for k in OFFSETS:
        ports[k] = simulate_weighted(ret, score, k, 20, M_POS, vol, "invvol", 0.0)
        ports_eq[k] = simulate_weighted(ret, score, k, 20, M_POS, vol, "equal", 0.0)

    corrs = [float(np.corrcoef(ports[i], ports[j])[0, 1])
             for i in range(5) for j in range(i + 1, 5)]
    print(f"[R7-1] 相位两两日收益相关 均值 {np.mean(corrs):.3f} 最小 {np.min(corrs):.3f}", flush=True)

    # (b) 旧口径：独立指标平均
    per_is, per_oos = [], []
    for k in OFFSETS:
        po = apply_exposure(ports[k], w) - COST_RATE * dw
        per_is.append(one(po, dates, *IS))
        per_oos.append(one(po, dates, *OOS))
    old_is, old_oos = agg(per_is), agg(per_oos)
    per_off = [{"offset": k, "cagr": per_oos[i]["cagr"], "mdd": per_oos[i]["mdd"],
                "sharpe": per_oos[i]["sharpe"], "calmar": per_oos[i]["calmar"]}
               for i, k in enumerate(OFFSETS)]

    # 新口径：5 份资金同时持有
    blend = np.mean(np.vstack([ports[k] for k in OFFSETS]), axis=0)
    pb = apply_exposure(blend, w) - COST_RATE * dw
    new_is = one(pb, dates, *IS)
    new_oos = one(pb, dates, *OOS)
    new_full = one(pb, dates, IS[0], OOS[1])
    new_years = {nm: one(pb, dates, s, e) for nm, s, e in YEARS_ALL}

    # 留一相位
    loo = []
    for drop in OFFSETS:
        sub = np.mean(np.vstack([ports[k] for k in OFFSETS if k != drop]), axis=0)
        ps = apply_exposure(sub, w) - COST_RATE * dw
        a = one(ps, dates, *IS)
        b = one(ps, dates, *OOS)
        loo.append({"dropped": drop, "is_calmar": a["calmar"], "oos_calmar": b["calmar"],
                    "oos_cagr": b["cagr"], "oos_mdd": b["mdd"]})

    # (b2) 消融：分散但组合内等权（去逆波动）
    blend_eq = np.mean(np.vstack([ports_eq[k] for k in OFFSETS]), axis=0)
    pe = apply_exposure(blend_eq, w) - COST_RATE * dw
    b2_oos = one(pe, dates, *OOS)

    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
    a_oos = {"cagr": bench["oos_mean"]["cagr"], "mdd": bench["oos_mean"]["mdd"],
             "sharpe": bench["oos_mean"]["sharpe"]}
    a_oos["calmar"] = a_oos["cagr"] / abs(a_oos["mdd"])

    improved = (new_oos["calmar"] or 0) > (old_oos["calmar"] or 0) + 0.02
    out = {
        "round": "R7-1",
        "change": "组合方式：5 相位持仓同时持有（各 1/5 资金），单一维度；其余沿用 R5 冠军",
        "phase_corr_mean": float(np.mean(corrs)), "phase_corr_min": float(np.min(corrs)),
        "old_indep_mean": {"is": old_is, "oos": old_oos, "per_offset": per_off},
        "new_blend": {"is": new_is, "oos": new_oos, "full": new_full, "by_year": new_years,
                      "tier_oos": tier(new_oos["cagr"], new_oos["mdd"])},
        "leave_one_phase": loo,
        "loo_all_above_old": bool(all(x["is_calmar"] > (old_is["calmar"] or 0) for x in loo)),
        "bench_a": a_oos, "ablation_equal_weight_blend": b2_oos,
        "beats_a": bool(new_oos["calmar"] > a_oos["calmar"] and new_oos["cagr"] > a_oos["cagr"]),
        "beats_b": bool(new_oos["calmar"] > (old_oos["calmar"] or 0)
                        and new_oos["cagr"] > (old_oos["cagr"] or 0)),
        "fitness_old": old_oos["calmar"], "fitness_new": new_oos["calmar"],
        "improved": improved,
        "verdict": ("相位分散抬升 Calmar 且收益不降 → 采纳为新定稿" if improved
                    else "相位分散无增量 → 不采纳"),
    }
    (OUT / "r7_phase.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=float),
                                       encoding="utf-8")

    print(f"[旧] 独立指标平均 IS {old_is['cagr']:+.4f}/{old_is['mdd']:+.4f} C={old_is['calmar']:.3f} | "
          f"OOS {old_oos['cagr']:+.4f}/{old_oos['mdd']:+.4f} Sh={old_oos['sharpe']:.3f} C={old_oos['calmar']:.3f}")
    print(f"[新] 相位分散   IS {new_is['cagr']:+.4f}/{new_is['mdd']:+.4f} C={new_is['calmar']:.3f} | "
          f"OOS {new_oos['cagr']:+.4f}/{new_oos['mdd']:+.4f} Sh={new_oos['sharpe']:.3f} "
          f"C={new_oos['calmar']:.3f} → 档 {out['new_blend']['tier_oos']}")
    print("[新] 逐年:", " ".join(f"{nm}:{v['cagr']*100:+.1f}%/{v['mdd']*100:+.1f}%"
                                for nm, v in new_years.items() if v["cagr"] is not None))
    print("[留一] IS Calmar:", " ".join(f"{x['is_calmar']:.3f}" for x in loo),
          "| 全高于旧口径:", out["loo_all_above_old"])
    print(f"[双超] 超(a)={out['beats_a']} 超(b)={out['beats_b']} | 改善={improved}")
    print(f"[out] {OUT / 'r7_phase.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
