#!/usr/bin/env python
"""R46 — 结构性上限：验证 Calmar/Sharpe = σ/|MDD| 恒等式在 120 条候选上的离散度。

预注册：`PREREG_BOUND_R46.md`（§1–§6 冻结于跑实验之前）。

**本轮不找 alpha**。要回答的是：13 轮 120 条假设全部呈「MDD 与 CAGR 同向、Calmar 不升」
这一形态，究竟是巧合，还是**风险标量机制的数学必然**。

核心恒等式（rf=0，同一 CAGR）：
    Calmar = CAGR/|MDD|,  Sharpe = CAGR/σ  ⇒  Calmar/Sharpe = σ/|MDD|
该比值只依赖收益分布形状，**与收益水平无关**。若它在 120 条候选上近似常数，
则「10× Calmar」≡「10× Sharpe」，而任何只缩放风险的手段都不可能单独提高 Calmar。

只读既有产物，不重跑任何回测，不改任何基线。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r46_bound_lab.py
输出：hermes_bridge/out/r46_bound_results.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

# 12 份结果文件（轮次 → 文件名）
SOURCES = [
    ("R34", "r34_external_results.json"),
    ("R35", "r35_valuation_results.json"),
    ("R36", "r36_express_results.json"),
    ("R37", "r37_forecast_results.json"),
    ("R38", "r38_behavioral_results.json"),
    ("R39", "r39_analyst_results.json"),
    ("R40", "r40_neutral_results.json"),
    ("R41", "r41_fullu_results.json"),
    ("R42", "r42_sw_results.json"),
    ("R43", "r43_event_results.json"),
    ("R44", "r44_notice_results.json"),
    ("R45", "r45_indcap_results.json"),
]

# 冻结口径（预注册 §4）
BASE = {"cagr": 0.079343, "mdd": -0.060210, "sharpe": 0.949, "calmar": 1.3297}
TARGET_MULT = 10.0
TARGET_CALMAR = BASE["calmar"] * TARGET_MULT      # 13.297
CV_THRESHOLD = 0.15


def load_candidates() -> tuple[list[dict], list[str]]:
    """读 12 份结果，返回 (候选列表, 缺文件列表)。每条带 source 字段（I3）。"""
    cands, missing = [], []
    for tag, fn in SOURCES:
        p = OUT / fn
        if not p.is_file():
            missing.append(fn)
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for r in d.get("results", []):
            o = r.get("oos") or {}
            if not all(k in o for k in ("cagr", "mdd", "sharpe", "calmar")):
                continue
            cands.append({
                "source": tag, "file": fn, "name": r.get("name", "?"),
                "cagr": float(o["cagr"]), "mdd": float(o["mdd"]),
                "sharpe": float(o["sharpe"]), "calmar": float(o["calmar"]),
                "n_trials": d.get("n_trials"),
            })
    return cands, missing


def main() -> int:
    cands, missing = load_candidates()
    if not cands:
        print("没有任何候选可读")
        return 1

    # ── I2：Calmar == CAGR/|MDD| 逐条校验 ────────────────────────────
    bad_identity = []
    for c in cands:
        if c["mdd"] == 0:
            bad_identity.append((c["source"], c["name"], "mdd=0"))
            continue
        calc = c["cagr"] / abs(c["mdd"])
        if abs(calc - c["calmar"]) > 1e-9:
            bad_identity.append((c["source"], c["name"], f"{calc:.6f} vs {c['calmar']:.6f}"))

    # ── H0：Calmar/Sharpe 比值的离散度 ───────────────────────────────
    ratios = []
    for c in cands:
        if abs(c["sharpe"]) < 1e-9:
            continue
        ratios.append(c["calmar"] / c["sharpe"])
    ratios = np.array(ratios, dtype="float64")
    ratios = ratios[np.isfinite(ratios)]
    r_mean = float(ratios.mean())
    r_std = float(ratios.std(ddof=1)) if ratios.size > 1 else float("nan")
    r_cv = float(r_std / abs(r_mean)) if r_mean else float("nan")
    h0_ok = bool(np.isfinite(r_cv) and r_cv < CV_THRESHOLD)

    # ── H1：达成目标所需 CAGR 与 Sharpe ──────────────────────────────
    # |MDD| 被硬约束钉在基线水平 → 所需 CAGR = 目标 Calmar × |基线 MDD|
    required_cagr = TARGET_CALMAR * abs(BASE["mdd"])
    # σ 用基线口径：由 Calmar/Sharpe 恒等式反解 σ = ratio × |MDD|
    # （不用候选 σ：候选 σ 已被风险标量压缩，会让所需 Sharpe 偏小、结论偏乐观）
    sigma_base = r_mean * abs(BASE["mdd"]) if np.isfinite(r_mean) else float("nan")
    required_sharpe = required_cagr / sigma_base if sigma_base else float("nan")

    # ── H2：120 条的 Sharpe 上界 vs 所需 Sharpe ─────────────────────
    sh = np.array([c["sharpe"] for c in cands], dtype="float64")
    sh = sh[np.isfinite(sh)]
    sharpe_max = float(sh.max())
    sharpe_p50 = float(np.median(sh))
    gap_mult = required_sharpe / sharpe_max if sharpe_max > 0 else float("inf")
    h2_ok = bool(gap_mult >= 3.0)

    # ── H3：帕累托前沿上是否存在同改善点 ────────────────────────────
    pareto_pts = []
    for c in cands:
        if c["mdd"] >= BASE["mdd"] and c["calmar"] >= BASE["calmar"]:
            pareto_pts.append({"source": c["source"], "name": c["name"],
                               "calmar": c["calmar"], "mdd": c["mdd"],
                               "cagr": c["cagr"], "sharpe": c["sharpe"]})
    h3_falsified = bool(len(pareto_pts) > 0)

    # ── 帕累托前沿（Calmar 最大 / MDD 最小 的二维非支配集）───────────
    front = []
    for c in cands:
        dominated = any(
            (o["calmar"] >= c["calmar"] and o["mdd"] >= c["mdd"])
            and (o["calmar"] > c["calmar"] or o["mdd"] > c["mdd"])
            for o in cands if o is not c
        )
        if not dominated:
            front.append({"source": c["source"], "name": c["name"],
                          "cagr": round(c["cagr"] * 100, 4),
                          "mdd": round(c["mdd"] * 100, 4),
                          "sharpe": round(c["sharpe"], 4),
                          "calmar": round(c["calmar"], 4)})
    front.sort(key=lambda z: -z["calmar"])

    # ── 每轮的 Calmar 上界（用于「逐轮一致」的证据）──────────────────
    by_round = {}
    for c in cands:
        by_round.setdefault(c["source"], []).append(c)
    round_max = {k: round(max(x["calmar"] for x in v), 4) for k, v in sorted(by_round.items())}

    verdict_parts = []
    verdict_parts.append(
        f"Calmar/Sharpe 比值 {r_mean:.4f}±{r_std:.4f}（CV={r_cv:.4f}，阈值 {CV_THRESHOLD}）"
        f" → {'近似常数' if h0_ok else '离散度偏大'}")
    verdict_parts.append(
        f"目标 Calmar {TARGET_CALMAR:.4f} 需 CAGR {required_cagr * 100:.2f}%"
        f"（|MDD| 被钉在 {abs(BASE['mdd']) * 100:.4f}%）")
    verdict_parts.append(
        f"所需 Sharpe ≈ {required_sharpe:.2f}；120 条实测 Sharpe max {sharpe_max:.3f}"
        f"（中位 {sharpe_p50:.3f}），差 {gap_mult:.1f}×")
    if h0_ok and h2_ok:
        verdict_parts.append("⇒ 在**当前约束集**下判「结构性不可达」")
    else:
        verdict_parts.append("⇒ 只能判「当前已试路径未达标」，不得写「不可达」")

    payload = {
        "prereg": "hermes_bridge/PREREG_BOUND_R46.md",
        "n_candidates": len(cands),
        "n_rounds": len(by_round),
        "missing_files": missing,
        "baseline": BASE,
        "target": {"mult": TARGET_MULT, "calmar": TARGET_CALMAR,
                   "mdd_floor": BASE["mdd"]},
        "identity_check": {"n_bad": len(bad_identity),
                           "bad_sample": bad_identity[:5],
                           "note": "I2：Calmar == CAGR/|MDD|，容差 1e-9"},
        "H0": {"ratio_mean": r_mean, "ratio_std": r_std, "ratio_cv": r_cv,
               "threshold": CV_THRESHOLD, "supported": h0_ok,
               "note": "Calmar/Sharpe = σ/|MDD|，只依赖分布形状"},
        "H1": {"required_cagr_pct": required_cagr * 100,
               "sigma_base_annual": sigma_base,
               "required_sharpe": required_sharpe,
               "note": "σ 用基线口径反解，不用候选 σ（避免结论偏乐观）"},
        "H2": {"sharpe_max": sharpe_max, "sharpe_p50": sharpe_p50,
               "gap_multiple": gap_mult, "supported": h2_ok,
               "threshold_multiple": 3.0},
        "H3": {"same_improvement_points": pareto_pts,
               "falsified": h3_falsified},
        "pareto_front": front,
        "round_calmar_max": round_max_func(by_round),
        "verdict": " | ".join(verdict_parts),
    }
    (OUT / "r46_bound_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"候选 {len(cands)} 条 / {len(by_round)} 轮；缺文件 {missing or '无'}")
    print(f"I2 恒等式：{len(bad_identity)} 条不成立")
    print(f"H0 Calmar/Sharpe = {r_mean:.4f} ± {r_std:.4f}  CV={r_cv:.4f} → {h0_ok}")
    print(f"H1 需 CAGR {required_cagr * 100:.2f}% / σ {sigma_base * 100:.2f}% / "
          f"Sharpe {required_sharpe:.2f}")
    print(f"H2 实测 Sharpe max {sharpe_max:.3f}（中位 {sharpe_p50:.3f}）差 {gap_mult:.1f}× → {h2_ok}")
    print(f"H3 同改善点 {len(pareto_pts)} 条 → 证伪={h3_falsified}")
    print("帕累托前沿：")
    for p in front[:8]:
        print(f"  {p['source']} {p['name']:24s} Calmar {p['calmar']:6.3f} "
              f"MDD {p['mdd']:7.3f}% CAGR {p['cagr']:6.2f}%")
    print("逐轮 Calmar 上界：", round_max)
    print("WROTE out/r46_bound_results.json")
    return 0


def round_max_func(by_round: dict) -> dict:
    return {k: round(max(x["calmar"] for x in v), 4) for k, v in sorted(by_round.items())}


if __name__ == "__main__":
    raise SystemExit(main())
