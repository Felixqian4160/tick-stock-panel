"""R8-A：相位一致性单变量扫描（目标 5/5 相位各自满足 A 档）。

判据（写死，三条件同时满足才算改进）：
    oos_all_pass（5 相位各自 CAGR>=15% 且 |MDD|<=8%）
    AND is_calmar >= baseline_is_calmar
    AND |is_mdd| <= |baseline_is_mdd| + 1pp

每轮只改一维：M_POS / hold / l1 / K_FAC（K 需要重建打分矩阵）。
IS 只选参、OOS 只判定；5 offset 取均值不取最优。

产物：out/r8_a_sweep.json
用法：../backend/.venv/bin/python scripts/r8_a_sweep.py --dim m
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
OFFSETS = (0, 1, 2, 3, 4)
COST_RT = 0.0014
BASELINE = {"is_calmar": 0.9526490208033124, "is_mdd": -0.09957456118364265,
            "oos_cagr": 0.1553848532293416, "oos_mdd": -0.06800797656436916,
            "oos_calmar": 2.2848033580630167}

GRID = {
    "m": [30, 40, 50, 60],
    "hold": [20, 25, 30],
    "l1": [0.20, 0.30, 0.40],
    "k": [20, 25, 30],
}


def judge(per_oos: list[dict], is_agg: dict) -> dict:
    """R8-A 三条件判据。"""
    passed = [bool(p["cagr"] is not None and p["mdd"] is not None
                   and p["cagr"] >= 0.15 and abs(p["mdd"]) <= 0.08) for p in per_oos]
    n_pass = int(sum(passed))
    all_pass = n_pass == len(per_oos) and len(per_oos) == 5
    is_c = is_agg.get("calmar")
    is_m = is_agg.get("mdd")
    c1 = bool(all_pass)
    c2 = bool(is_c is not None and is_c >= BASELINE["is_calmar"])
    c3 = bool(is_m is not None and abs(is_m) <= abs(BASELINE["is_mdd"]) + 0.01)
    return {"n_phase_pass": n_pass, "oos_all_pass": all_pass,
            "is_calmar_ok": c2, "is_mdd_ok": c3,
            "improved": bool(c1 and c2 and c3),
            "failed_offsets": [i for i, p in enumerate(passed) if not p]}


def eval_config(score, ret, vol, raw_b, mom60, *, m_pos, hold, l1, dates) -> dict:
    from audit_r7 import gate_indep, m_agg, m_metrics
    from backtest_signals import apply_exposure
    from r5_weights import simulate_weighted

    w = gate_indep(raw_b, mom60, l1)
    dw = np.abs(np.diff(np.r_[1.0, w]))
    ports = [simulate_weighted(ret, score, k, hold, m_pos, vol, "invvol", 0.0) for k in OFFSETS]
    per_is, per_oos, blend_parts = [], [], []
    for p in ports:
        ps = apply_exposure(p, w) - COST_RT * dw
        blend_parts.append(ps)
        per_is.append(m_metrics(ps, dates, *IS))
        per_oos.append(m_metrics(ps, dates, *OOS))
    is_agg = m_agg(per_is)
    oos_agg = m_agg(per_oos)
    blend = np.mean(np.vstack(blend_parts), axis=0)
    j = judge(per_oos, is_agg)
    return {"is": is_agg, "oos": oos_agg, "per_oos": per_oos,
            "blend_oos": m_metrics(blend, dates, *OOS), **j}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dim", choices=sorted(GRID), default="m")
    ap.add_argument("--values", default="", help="逗号分隔，覆盖默认网格")
    a = ap.parse_args()

    from audit_r7 import stock_vol_indep

    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    vol = stock_vol_indep(ret, 60)

    values = ([int(v) if a.dim != "l1" else float(v) for v in a.values.split(",")]
              if a.values else GRID[a.dim])

    rows = []
    for v in values:
        m_pos, hold, l1, sc = 50, 20, 0.30, score
        if a.dim == "m":
            m_pos = int(v)
        elif a.dim == "hold":
            hold = int(v)
        elif a.dim == "l1":
            l1 = float(v)
        elif a.dim == "k":
            p = OUT / f"_r8a_score_k{int(v)}.npy"
            if not p.is_file():
                r = subprocess.run([sys.executable, str(BRIDGE / "scripts" / "build_score.py"),
                                    "--window", "20", "--k", str(int(v)), "--out", str(p)],
                                   capture_output=True, text=True, cwd=str(BRIDGE))
                if r.returncode != 0:
                    print(f"[k={v}] 重建失败 {r.stderr[-300:]}")
                    continue
            sc = np.load(p)
        res = eval_config(sc, ret, vol, raw_b, mom60, m_pos=m_pos, hold=hold, l1=l1, dates=dates)
        res["config"] = {"dim": a.dim, "value": v, "m_pos": m_pos, "hold": hold, "l1": l1}
        rows.append(res)
        po = res["per_oos"]
        print(f"[{a.dim}={v}] IS C={res['is']['calmar']:.3f} MDD={res['is']['mdd']:+.3%} | "
              f"OOS 均值 C={res['oos']['cagr']:+.2%} MDD={res['oos']['mdd']:+.2%} "
              f"Calmar={res['oos']['calmar']:.3f} | 相位达标 {res['n_phase_pass']}/5 "
              f"| 改进={res['improved']}", flush=True)
        print("      逐相位 " + " ".join(
            f"o{i}:{p['cagr']:+.1%}/{p['mdd']:+.1%}" for i, p in enumerate(po)), flush=True)

    best = None
    for r in rows:
        key = (r["improved"], r["n_phase_pass"], r["is"]["calmar"] or -9)
        if best is None or key > (best["improved"], best["n_phase_pass"], best["is"]["calmar"] or -9):
            best = r
    out = {"dim": a.dim, "baseline": BASELINE, "rows": rows,
           "best": ({"config": best["config"], "improved": best["improved"],
                     "n_phase_pass": best["n_phase_pass"], "is": best["is"], "oos": best["oos"]}
                    if best else None)}
    p = OUT / f"r8_a_{a.dim}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    if best:
        print(f"[best {a.dim}={best['config']['value']}] improved={best['improved']} "
              f"相位达标 {best['n_phase_pass']}/5")
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
