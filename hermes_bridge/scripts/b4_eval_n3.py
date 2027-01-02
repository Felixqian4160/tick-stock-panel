#!/usr/bin/env python
"""批次 4（gen_strategy batch4-3）N3 轴：K/L 交互 —— C00 下 K∈{10,50} × L∈{60,250} 的 4 组合之一。

本卡：**K=10, L=250**（w20 ICW 复合分：trailing 平均 |IC| 排序取 top-10 因子，
L=250 日 IC 回看窗，lag=21 因果滞后，universe=150，ST 掩码）。

口径（其余全部同 C00）：
- score  = out/_score_icw_w20_k10_L250.npy（由 scripts/build_score.py --window 20 --k 10 --l 250 现建）
- 暴露   = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-01-01..2026-12-11

评估流程（任务书要求）：
1. 退化性校验：vs C00 日收益 max|Δ|（score 变了 → 必须非零，否则判 no-op）
2. 三窗口 IC 门槛（fwd 用 R160 修复版 1.0+block）
3. harness run_candidate（5 offset、IS/OOS）
4. 多重比较：vs C00 日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数 119）
5. holdout 锁定；报 OOS 日复利 (1+cagr)^(1/242)-1

控制项：同时评估「用当前 build_score.py（含 I19 修复）重建的 K25 L120」作为同代码代际
对照（`_score_icw_w20_i19fix.npy`），把「K/L 改动」与「build_score 代码代际差异」分开。

用法:
  ../backend/.venv/bin/python scripts/b4_eval_n3.py --k 10 --l 250 --n 119
产物: out/b4_n3_k10_l250.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from b1_eval import fwd_return, ic_gate  # noqa: E402
from r29_candidates import (  # noqa: E402
    IS_RANGE,
    OFFSETS,
    OOS_RANGE,
    apply_st_mask,
    causal_ladder,
    load,
    metrics_from_daily,
    run_candidate,
    simulate,
    tstat,
    vol_matrix,
    window_mask,
)

OUT = HERE / "out"
DAILY_TARGET = 0.01


def topk_sets(score: np.ndarray, days: np.ndarray, k: int = 50) -> dict[int, frozenset]:
    res: dict[int, frozenset] = {}
    for t in days:
        row = score[t]
        ok = np.flatnonzero(np.isfinite(row))
        if ok.size == 0:
            res[int(t)] = frozenset()
            continue
        order = ok[np.argsort(-row[ok])]
        res[int(t)] = frozenset(order[: min(k, order.size)].tolist())
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10, help="因子数 K")
    ap.add_argument("--l", type=int, default=250, help="IC 回看窗 L")
    ap.add_argument("--n", type=int, default=119,
                    help="累计生成数（BH-FDR 的 m；batch4 = 115 + 4 张卡）")
    a = ap.parse_args()

    score_path = OUT / f"_score_icw_w20_k{a.k}_L{a.l}.npy"
    if not score_path.is_file():
        raise SystemExit(f"缺 score 文件 {score_path}（先跑 build_score.py --k {a.k} --l {a.l}）")
    cand_score = apply_st_mask(np.load(score_path))

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]  # C00 基线分（_score_icw_w20.npy，K25 L120）

    exp_c00 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                         causal_ladder(data["mom60"], 0.00, -0.10))

    name = f"b4_N3_k{a.k}_l{a.l}"
    r = run_candidate({"name": name,
                       "desc": f"批次4 N3：K/L 交互 K={a.k} L={a.l}（其余同 C00）",
                       "score": cand_score, "exposure": exp_c00}, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_c00}, data, vol)

    # 同代码代际对照：用当前 build_score.py 重建的 K25 L120（I19 修复后）→ 把
    # 「K/L 改动」与「build_score 代码代际差异」分开。
    ctrl_path = OUT / "_score_icw_w20_i19fix.npy"
    ctrl = None
    if ctrl_path.is_file():
        ctrl_score = apply_st_mask(np.load(ctrl_path))
        ctrl = run_candidate({"name": "ctrl_rebuilt_k25_l120", "desc": "当前 build_score 代码代际 K25 L120",
                              "score": ctrl_score, "exposure": exp_c00}, data, vol)

    d_all = np.r_[r["is_daily_mean"] - base["is_daily_mean"],
                  r["oos_daily_mean"] - base["oos_daily_mean"]]
    max_abs_diff = float(np.nanmax(np.abs(d_all)))
    n_diff_days = int(np.sum(np.abs(d_all) > 0))

    has = np.array([np.isfinite(score[t]).any() for t in range(score.shape[0])])
    days = np.flatnonzero(has)
    ta = topk_sets(score, days, 50)
    tb = topk_sets(cand_score, days, 50)
    n_same = sum(1 for t in days if ta[int(t)] == tb[int(t)])

    fwd = fwd_return(ret, 20)
    ic = ic_gate(cand_score, fwd, dates)
    ic_base = ic_gate(score, fwd, dates)

    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    per_off = []
    for off in OFFSETS:
        dd = simulate(ret, cand_score, vol, off, 20, 50, "invvol", exp_c00)
        per_off.append({"offset": int(off),
                        "is": metrics_from_daily(dd[is_m]),
                        "oos": metrics_from_daily(dd[oos_m])})

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch4",
        "axis": "N3_k_l",
        "params": {"score": f"_score_icw_w20_k{a.k}_L{a.l}.npy", "hold": 20, "m_pos": 50,
                   "mode": "invvol", "universe": 150, "cost_roundtrip": 0.0014,
                   "breadth_ladder": [0.65, 0.20], "mom60_ladder": [0.00, -0.10],
                   "K": a.k, "L": a.l, "lag": 21},
        "n_trials_for_bh": a.n,
        "degeneracy_check": {
            "days_with_score": len(days),
            "top50_set_identical_days": int(n_same),
            "days_differ": int(len(days) - n_same),
            "daily_return_max_abs_diff": max_abs_diff,
            "daily_return_days_diff": n_diff_days,
        },
        "baseline": {k: base[k] for k in ("is", "oos")},
        "candidate": {k: v for k, v in r.items()
                      if k not in ("is_daily_mean", "oos_daily_mean")},
        "ic_gate": ic,
        "ic_gate_baseline": ic_base,
        "vs_base_oos_p": float(p),
        "sig_bh_q0.10": sig_bh,
        "per_offset": per_off,
        "daily_compound_oos": daily,
        "daily_target_gap_x": float(DAILY_TARGET / daily) if daily and daily > 0 else None,
        "pass_a_10x": pass_a,
        "pass_b_daily1pct": pass_b,
        "passed": passed,
    }
    if ctrl is not None:
        _, p_ctrl = tstat(r["oos_daily_mean"] - ctrl["oos_daily_mean"])
        out["control_rebuilt_k25_l120"] = {k: ctrl[k] for k in ("is", "oos")}
        out["control_rebuilt_vs_c00"] = {
            "is": {k: ctrl["is"][k] - base["is"][k] for k in ("cagr", "mdd", "calmar")},
            "oos": {k: ctrl["oos"][k] - base["oos"][k] for k in ("cagr", "mdd", "calmar")},
        }
        out["vs_control_oos_p"] = float(p_ctrl)

    p_out = OUT / f"b4_n3_k{a.k}_l{a.l}.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{name}] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    if ctrl is not None:
        print(f"  ctrl(K25L120 rebuilt) IS  {fmt(ctrl['is'])}")
        print(f"  ctrl(K25L120 rebuilt) OOS {fmt(ctrl['oos'])}")
    print(f"  degeneracy: top50 same {n_same}/{len(days)} days, "
          f"daily max|Δ|={max_abs_diff:.3e} (n_days_diff={n_diff_days})")
    print(f"  exposure_mean {r['exposure_mean']:.3f}")
    gap = out["daily_target_gap_x"]
    print(f"  daily compound {daily * 100:.4f}%"
          + (f"  (target 1%, gap {gap:.2f}x)" if gap else ""))
    print(f"  vs base p={p:.4f}  BH(q=0.10,n={a.n}) sig={sig_bh}")
    if ctrl is not None:
        print(f"  vs ctrl p={out['vs_control_oos_p']:.4f}")
    print(f"  A(10x)={pass_a}  B(daily1%)={pass_b}  passed={passed}")
    print(f"  written {p_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
