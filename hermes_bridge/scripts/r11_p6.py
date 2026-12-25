#!/usr/bin/env python3
"""R11 ⑥：收益逼近 B2 上界（目标：在 MDD 不变差的前提下提高 OOS CAGR）。

纪律（写死，不许改）：
  · IS = 2020-01-01 ~ 2024-12-31 —— **只在这里选参**
  · OOS = 2025-01-01 ~ 2026-12-11 —— **只判定一次**
  · 判据：IS 上 MDD ≤ 基线 MDD（不变差）的前提下，取 CAGR 最高；
          再用该参数跑一次 TSP OOS，若 OOS MDD > 11.36% 或 CAGR 不升 ⇒ 判「不成立」
  · 5 offset 均值，不取最优

本轮扫描维度：双闸门阶梯 (B_HI, B_LO, L1)。其余参数（M=50, hold=20, 逆波动）冻结。

用法: ../backend/.venv/bin/python scripts/r11_p6.py
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent
OUT = BRIDGE / "out"
sys.path.insert(0, str(HERE))

import audit_r7 as audit  # noqa: E402

IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
BASE_MDD_OOS = -0.1136          # TSP 口径 652 笔 / 19.00% 的 MDD
GRID = {
    "b_hi": (0.55, 0.65, 0.75),
    "b_lo": (0.15, 0.20, 0.25),
    "l1": (0.20, 0.30, 0.40),
}


def gate_with(br, mom, b_hi: float, b_lo: float, l1: float) -> np.ndarray:
    """与 audit_r7.gate_indep 同构，但把阈值参数化（便于单变量扫描）。"""
    ny = br.size
    b20 = np.full(ny, np.nan)
    for t in range(ny):
        a = max(0, t - 19)
        seg = br[a:t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    b20 = np.r_[np.nan, b20[:-1]]
    mm = np.r_[np.nan, mom[:-1]]
    gb = np.where(b20 > b_hi, 1.0, np.where(b20 > b_lo, l1, 0.0))
    gm = np.where(mm > audit.M_HI, 1.0, np.where(mm > audit.M_LO, l1, 0.0))
    return np.minimum(gb, gm)


def eval_cfg(xret, ret, score, vol, w) -> dict:
    ports = {k: audit.simulate_indep_pretty(xret, *audit.wm_cached(score, k, audit.M_POS, vol, "invvol"))
             for k in audit.OFFSETS}
    po = {k: audit.exposure_indep(p, w) for k, p in ports.items()}
    is_m = audit.m_agg([audit.m_metrics(p, audit.DATES, *IS) for p in po.values()])
    oos_m = audit.m_agg([audit.m_metrics(p, audit.DATES, *OOS) for p in po.values()])
    return {"is": is_m, "oos": oos_m, "exposure": float(np.nanmean(w))}


def main() -> int:
    audit.DATES = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    br = np.load(OUT / "_r5_breadth_raw.npy")
    mom = np.load(OUT / "_r5_mom60.npy")
    vol = audit.stock_vol_indep(ret, 60)
    xret = audit.prepare_ret(ret)

    # 基线（B_HI=.65 / B_LO=.20 / L1=.30，与 R7 定稿一致）
    base = eval_cfg(xret, ret, score, vol,
                    gate_with(br, mom, audit.B_HI, audit.B_LO, audit.L1))
    rows = [{"tag": "base", "b_hi": audit.B_HI, "b_lo": audit.B_LO, "l1": audit.L1,
             "is_cagr": base["is"]["cagr"], "is_mdd": base["is"]["mdd"],
             "is_calmar": base["is"]["calmar"], "exposure": base["exposure"],
             "oos_cagr": base["oos"]["cagr"], "oos_mdd": base["oos"]["mdd"]}]

    for b_hi, b_lo, l1 in itertools.product(GRID["b_hi"], GRID["b_lo"], GRID["l1"]):
        if (b_hi, b_lo, l1) == (audit.B_HI, audit.B_LO, audit.L1):
            continue
        w = gate_with(br, mom, b_hi, b_lo, l1)
        r = eval_cfg(xret, ret, score, vol, w)
        rows.append({"tag": f"hi{b_hi}_lo{b_lo}_l1{l1}", "b_hi": b_hi, "b_lo": b_lo, "l1": l1,
                     "is_cagr": r["is"]["cagr"], "is_mdd": r["is"]["mdd"],
                     "is_calmar": r["is"]["calmar"], "exposure": r["exposure"],
                     "oos_cagr": r["oos"]["cagr"], "oos_mdd": r["oos"]["mdd"]})

    # ── IS 选参（判据写死）：MDD 不变差 且 CAGR 最高 ──
    base_mdd = abs(base["is"]["mdd"])
    ok = [r for r in rows if abs(r["is_mdd"]) <= base_mdd + 1e-12]
    ok.sort(key=lambda r: -r["is_cagr"])
    best = ok[0] if ok else None
    payload = {
        "discipline": {"IS": IS, "OOS": OOS, "selection": "IS MDD 不变差 且 IS CAGR 最高",
                       "n_configs": len(rows), "frozen": {"M": audit.M_POS, "hold": audit.HOLD,
                                                          "weight": "invvol"}},
        "baseline": {"is_cagr": base["is"]["cagr"], "is_mdd": base["is"]["mdd"],
                     "oos_cagr": base["oos"]["cagr"], "oos_mdd": base["oos"]["mdd"]},
        "best_is": best,
        "improvement_is_pp": ((best["is_cagr"] - base["is"]["cagr"]) * 100) if best else None,
        "verdict": ("IS 有改进，待 OOS 判定" if best and best["is_cagr"] > base["is"]["cagr"] + 0.005
                    else "IS 无改进（不足 0.5pp）→ 不成立"),
        "rows": rows,
    }
    (OUT / "r11_p6.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=float),
                                     encoding="utf-8")
    print(f"[base] IS {base['is']['cagr']:+.4f}/{base['is']['mdd']:+.4f} "
          f"Calmar {base['is']['calmar']:.3f} | OOS {base['oos']['cagr']:+.4f}/{base['oos']['mdd']:+.4f}")
    print(f"[扫描] {len(rows)} 组；IS MDD≤{base_mdd:.4f} 的 {len(ok)} 组")
    if best:
        print(f"[IS 最优] {best['tag']} IS {best['is_cagr']:+.4f}/{best['is_mdd']:+.4f} "
              f"Calmar {best['is_calmar']:.3f} 暴露 {best['exposure']:.3f} "
              f"| OOS {best['oos_cagr']:+.4f}/{best['oos_mdd']:+.4f}")
    print(f"[判定] {payload['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
