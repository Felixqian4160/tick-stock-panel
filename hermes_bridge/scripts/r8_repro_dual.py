"""R8 Phase 0.5 ③：双超 (b) 稳健性敏感性测试。

最强消融 (b) = 去掉逆波动加权（等权），R7 报 OOS Calmar 2.177 vs 定稿 2.285，
边际 Calmar +0.108 / CAGR +0.27pp —— 处于噪声带边缘，必须做三组敏感性：

  1. 成本 ±20%（0.00112 / 0.0014 / 0.00168）
  2. OOS 切三段（2025H1 / 2025H2 / 2026）
  3. 5 个相位各自比较（每个 offset 单独算 定稿 Calmar − 消融 Calmar）

判定（写死）：三项全部同号为正才算「双超稳健」，否则「双超不稳健」。

产物：out/r8_repro_dual.json
用法：../backend/.venv/bin/python scripts/r8_repro_dual.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
OOS = ("2025-01-01", "2026-12-11")
SEGMENTS = {"2025H1": ("2025-01-01", "2025-06-30"),
            "2025H2": ("2025-07-01", "2025-12-31"),
            "2026": ("2026-01-01", "2026-12-11")}
COSTS = {"cost_-20%": 0.0014 * 0.8, "cost_base": 0.0014, "cost_+20%": 0.0014 * 1.2}


def main() -> int:
    import audit_r7 as audit

    dates = np.load(OUT / "_cache_dates.npy")
    audit.DATES = dates                                   # eval_full 依赖模块级 DATES
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    vol = audit.stock_vol_indep(ret, 60)
    w = audit.gate_indep(raw_b, mom60)

    # ── 1) 成本 ±20% ──
    cost_rows = {}
    for name, c in COSTS.items():
        main_ports = {k: audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, audit.M_POS, vol, "invvol"), c)
                      for k in audit.OFFSETS}
        eq_ports = {k: audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, audit.M_POS, vol, "equal"), c)
                    for k in audit.OFFSETS}
        ev_m = audit.eval_full(ret, score, vol, w, cost=c, ports=main_ports)
        ev_e = audit.eval_full(ret, score, vol, w, cost=c, ports=eq_ports)
        cost_rows[name] = {
            "strat_calmar": ev_m["oos"]["calmar"], "b2_calmar": ev_e["oos"]["calmar"],
            "margin_calmar": ev_m["oos"]["calmar"] - ev_e["oos"]["calmar"],
            "strat_cagr": ev_m["oos"]["cagr"], "b2_cagr": ev_e["oos"]["cagr"],
            "positive": bool(ev_m["oos"]["calmar"] > ev_e["oos"]["calmar"]),
        }
        print(f"[成本 {name}] 定稿 C={cost_rows[name]['strat_calmar']:.3f} vs "
              f"消融 C={cost_rows[name]['b2_calmar']:.3f} → 边际 "
              f"{cost_rows[name]['margin_calmar']:+.3f}", flush=True)

    # ── 2) OOS 切三段 ──
    main_ports = {k: audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, audit.M_POS, vol, "invvol"))
                  for k in audit.OFFSETS}
    eq_ports = {k: audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, audit.M_POS, vol, "equal"))
                for k in audit.OFFSETS}
    seg_rows = {}
    for nm, (s, e) in SEGMENTS.items():
        ms, me = [], []
        for k in audit.OFFSETS:
            ms.append(audit.m_metrics(audit.exposure_indep(main_ports[k], w), dates, s, e))
            me.append(audit.m_metrics(audit.exposure_indep(eq_ports[k], w), dates, s, e))
        am, ae = audit.m_agg(ms), audit.m_agg(me)
        margin = (am["calmar"] - ae["calmar"]) if (am["calmar"] and ae["calmar"]) else None
        pos = bool(margin is not None and margin > 0)
        seg_rows[nm] = {"strat": am, "b2": ae, "margin_calmar": margin, "positive": pos}
        print(f"[分段 {nm}] 定稿 C={am.get('calmar')} vs 消融 C={ae.get('calmar')} → 正={pos}",
              flush=True)

    # ── 3) 5 相位各自比较 ──
    phase_rows = []
    for k in audit.OFFSETS:
        mm = audit.m_metrics(audit.exposure_indep(main_ports[k], w), dates, *OOS)
        ee = audit.m_metrics(audit.exposure_indep(eq_ports[k], w), dates, *OOS)
        margin = (mm["calmar"] - ee["calmar"]) if (mm["calmar"] and ee["calmar"]) else None
        phase_rows.append({"offset": k, "strat_calmar": mm["calmar"],
                           "b2_calmar": ee["calmar"], "margin": margin,
                           "positive": bool(margin is not None and margin > 0)})
        print(f"[相位 {k}] 定稿 C={mm['calmar']} 消融 C={ee['calmar']} "
              f"→ 边际 {margin}", flush=True)

    n_cost_pos = sum(1 for v in cost_rows.values() if v["positive"])
    n_seg_pos = sum(1 for v in seg_rows.values() if v["positive"])
    n_phase_pos = sum(1 for v in phase_rows if v["positive"])
    stable = (n_cost_pos == len(cost_rows) and n_seg_pos == len(seg_rows)
              and n_phase_pos == len(phase_rows))
    out = {
        "oos": list(OOS),
        "cost_sensitivity": cost_rows,
        "segment_sensitivity": seg_rows,
        "phase_sensitivity": phase_rows,
        "counts": {"cost_positive": f"{n_cost_pos}/{len(cost_rows)}",
                   "segment_positive": f"{n_seg_pos}/{len(seg_rows)}",
                   "phase_positive": f"{n_phase_pos}/{len(phase_rows)}"},
        "stable": bool(stable),
        "verdict": "双超稳健" if stable else "双超不稳健",
    }
    (OUT / "r8_repro_dual.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"[判定] {out['verdict']}（成本 {n_cost_pos}/3 ｜ 分段 {n_seg_pos}/3 ｜ "
          f"相位 {n_phase_pos}/5）")
    print(f"[out] {OUT / 'r8_repro_dual.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
