#!/usr/bin/env python
"""批次 4（gen_strategy batch4-2）N2 轴：换 mode —— mode=riskscore（权重=分数/波动）。

口径（其余全部同 C00）：
- score   = out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 暴露    = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, **mode=riskscore**, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-01-01..2026-12-11

N2 机制（与 C00 的 mode=invvol 的唯一差别）：
    simulate() 里权重从  w_i ∝ 1/vol_i        （invvol，基线）
                    改为 w_i ∝ score_i / vol_i （riskscore，候选）
  两者都只用 score 的**排序**选 top(m_pos)（top-50 集合不变），
  差别只在选中标的之间的权重分配。

评估流程（任务书要求）：
1. 退化性核验：vs C00 日收益 max|Δ|（score 未改 → top-50 集合应 100% 同，
   但权重不同 → 日收益必须不同；若 max|Δ|==0 则判 no-op）
2. 三窗口 IC 门槛（fwd 用 R160 修复版 1.0+block；score 未改 → 同 C00）
3. harness run_candidate（5 offset、IS/OOS）
4. 多重比较：vs C00 日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数 119）
5. holdout 锁定；报 OOS 日复利 (1+cagr)^(1/242)-1

用法:
  ../backend/.venv/bin/python scripts/b4_eval_n2.py --mode riskscore --n 119
产物: out/b4_n2_mode_riskscore.json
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


def weight_diag(score: np.ndarray, vol: np.ndarray, days: np.ndarray,
                m_pos: int = 50, mode: str = "riskscore") -> dict:
    """诊断候选权重分布 vs invvol 基线的差别有多大。

    每期（调仓日）取 top(m_pos)，比较
      invvol:     w_i ∝ 1/vol_i（基线）
      riskscore:  w_i ∝ max(score_i, 1e-6)/vol_i
      equal:      w_i = 1/有效数
    报告：权重 Spearman 相关中位 / max 权重中位 / 权重 Gini / 有效标的数 (Σw²)^{-1}
    """
    corrs, wmax, gini, effn = [], [], [], []
    for t in days:
        row = score[t]
        ok = np.flatnonzero(np.isfinite(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])][:m_pos]
        top = order[: min(m_pos, order.size)]
        if top.size < 2:
            continue
        v = vol[t][top]
        good = np.isfinite(v) & (v > 0)
        if good.sum() < 2:
            continue
        if mode == "equal":
            wr = np.where(good, 1.0, 0.0)
        else:
            wr = np.where(good, np.maximum(row[top], 1e-6) / np.maximum(v, 1e-9), 0.0)
        wi = np.where(good, 1.0 / np.maximum(v, 1e-9), 0.0)
        if wi.sum() <= 0 or wr.sum() <= 0:
            continue
        wi = wi / wi.sum()
        wr = wr / wr.sum()
        a = np.argsort(np.argsort(wr[good])).astype(float)
        b = np.argsort(np.argsort(wi[good])).astype(float)
        a -= a.mean()
        b -= b.mean()
        den = np.sqrt((a ** 2).sum() * (b ** 2).sum())
        if den > 0:
            corrs.append(float((a * b).sum() / den))
        wr = wr[good]
        wmax.append(float(wr.max()))
        s = np.sort(wr)
        n = s.size
        # Gini = (2Σ i·x_i)/(n Σx_i) - (n+1)/n  （i=1..n）
        idx = np.arange(1, n + 1)
        gini.append(float((2.0 * (idx * s).sum()) / (n * s.sum()) - (n + 1) / n))
        effn.append(float(1.0 / (wr ** 2).sum()))
    f = lambda x: float(np.median(x)) if x else float("nan")  # noqa: E731
    return {
        "rebalance_days": len(corrs),
        "weight_spearman_vs_invvol_median": f(corrs),
        "weight_spearman_vs_invvol_min": float(np.min(corrs)) if corrs else float("nan"),
        "max_weight_median": f(wmax),
        "gini_median": f(gini),
        "eff_n_median": f(effn),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="riskscore", choices=["riskscore", "equal"],
                    help="N2 候选权重模式（C00 基线是 invvol）")
    ap.add_argument("--n", type=int, default=119,
                    help="累计生成数（BH-FDR 的 m；batch4 = 115 + 4 张卡）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]

    exp_c00 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                         causal_ladder(data["mom60"], 0.00, -0.10))

    cand = {"name": f"b4_N2_mode_{a.mode}",
            "desc": f"批次4 N2：模式权重 1/vol（invvol）→ {'score/vol（riskscore）' if a.mode == 'riskscore' else 'equal（等权）'}；"
                    "score/暴露/持有期/成本/universe 全部同 C00",
            "score": score, "exposure": exp_c00, "mode": a.mode}
    r = run_candidate(cand, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线（mode=invvol）",
                          "score": score, "exposure": exp_c00}, data, vol)

    d_all = np.r_[r["is_daily_mean"] - base["is_daily_mean"],
                  r["oos_daily_mean"] - base["oos_daily_mean"]]
    max_abs_diff = float(np.nanmax(np.abs(d_all)))
    n_diff_days = int(np.sum(np.abs(d_all) > 0))

    # score 未改 → 排序不变；退化信号看日收益差（差异只来自权重分配）
    has = np.array([np.isfinite(score[t]).any() for t in range(score.shape[0])])
    days = np.flatnonzero(has)

    fwd = fwd_return(ret, 20)
    ic = ic_gate(score, fwd, dates)

    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    wdiag = weight_diag(score, vol, days, 50, a.mode)

    # 逐 offset 明细（5 offset 均值之外的稳定性信息）
    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    per_off = []
    for off in OFFSETS:
        dd = simulate(ret, score, vol, off, 20, 50, a.mode, exp_c00)
        per_off.append({"offset": int(off),
                        "is": metrics_from_daily(dd[is_m]),
                        "oos": metrics_from_daily(dd[oos_m])})

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch4",
        "axis": "N2_mode",
        "mode": a.mode,
        "params": {"score": "_score_icw_w20.npy", "hold": 20, "m_pos": 50,
                   "mode": a.mode, "universe": 150, "cost_roundtrip": 0.0014,
                   "breadth_ladder": [0.65, 0.20], "mom60_ladder": [0.00, -0.10],
                   "K": 25, "L": 120, "lag": 21},
        "n_trials_for_bh": a.n,
        "degeneracy_check": {
            "days_with_score": len(days),
            "daily_return_max_abs_diff": max_abs_diff,
            "daily_return_days_diff": n_diff_days,
            "topk_sets_unchanged": True,  # score 未改，排序不变；差异只在权重
        },
        "weight_diag": wdiag,
        "per_offset": per_off,
        "baseline": {k: base[k] for k in ("is", "oos")},
        "candidate": {k: v for k, v in r.items()
                      if k not in ("is_daily_mean", "oos_daily_mean")},
        "ic_gate": ic,
        "vs_base_oos_p": float(p),
        "sig_bh_q0.10": sig_bh,
        "daily_compound_oos": daily,
        "daily_target_gap_x": float(DAILY_TARGET / daily) if daily and daily > 0 else None,
        "pass_a_10x": pass_a,
        "pass_b_daily1pct": pass_b,
        "passed": passed,
    }
    p_out = OUT / f"b4_n2_mode_{a.mode}.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{cand['name']}] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  weight diag: spearman_vs_invvol_med={wdiag['weight_spearman_vs_invvol_median']:.3f} "
          f"max_w_med={wdiag['max_weight_median']:.4f} eff_n_med={wdiag['eff_n_median']:.1f} "
          f"gini_med={wdiag['gini_median']:.3f}")
    print(f"  degeneracy: daily max|Δ|={max_abs_diff:.3e} (n_days_diff={n_diff_days})")
    print(f"  exposure_mean {r['exposure_mean']:.3f}")
    gap = out["daily_target_gap_x"]
    print(f"  daily compound {daily * 100:.4f}%"
          + (f"  (target 1%, gap {gap:.2f}x)" if gap else ""))
    print(f"  vs base p={p:.4f}  BH(q=0.10,n={a.n}) sig={sig_bh}")
    print(f"  A(10x)={pass_a}  B(daily1%)={pass_b}  passed={passed}")
    print(f"  written {p_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
