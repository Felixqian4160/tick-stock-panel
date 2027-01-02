#!/usr/bin/env python
"""批次 4（gen_strategy batch4-1）N1 轴：风险因子残差化（真 OLS 回归，不是去均值）。

口径（其余全部同 C00）：
- score = out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 暴露 = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-01-01..2026-12-11

N1 机制：
  逐日横截面 OLS 回归  score ~ 1 + log_float_mv + vol60
  取残差 residual 后再按残差排序取 top(m_pos)

  与 M3（横截面减均值）的区别：M3 只减一个常数 → 排序不变 → no-op；
  N1 是真回归，残差排序会改变 → 必须做退化性核验（若 max|Δ|==0 → 判 no-op）。

评估流程（任务书要求）：
1. 退化性核验：vs C00 日收益 max|Δ|、top-50 集合一致天数
2. 三窗口 IC 门槛（fwd 用 R160 修复版 1.0+block）
3. harness run_candidate（5 offset、IS/OOS）
4. 多重比较：vs C00 日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
5. holdout 锁定；报 OOS 日复利 (1+cagr)^(1/242)-1

用法:
  ../backend/.venv/bin/python scripts/b4_eval_n1.py --n 119
产物: out/b4_n1_resid.json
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
    causal_ladder,
    load,
    run_candidate,
    tstat,
    vol_matrix,
)
from r144_score_signed import load_close_mv  # noqa: E402

OUT = HERE / "out"
DAILY_TARGET = 0.01


def residualize(score: np.ndarray, mv: np.ndarray, vol: np.ndarray) -> tuple[np.ndarray, dict]:
    """逐日横截面 OLS：score ~ 1 + log_float_mv + vol60，返回残差矩阵 + 诊断。"""
    ny, _ns = score.shape
    resid = np.full_like(score, np.nan, dtype="float64")
    r2s: list[float] = []
    ns_used: list[int] = []
    coef_mv: list[float] = []
    coef_vol: list[float] = []
    t_mv: list[float] = []
    t_vol: list[float] = []
    for t in range(ny):
        y_all = score[t]
        ok = np.isfinite(y_all) & np.isfinite(mv[t]) & np.isfinite(vol[t])
        n = int(ok.sum())
        if n < 5:          # 样本太少不做回归（残差保持 NaN）
            continue
        y = y_all[ok]
        xmat = np.column_stack([np.ones(n), mv[t][ok], vol[t][ok]])
        beta, *_ = np.linalg.lstsq(xmat, y, rcond=None)
        fitted = xmat @ beta
        r = y - fitted
        resid[t][ok] = r
        ss_tot = float(((y - y.mean()) ** 2).sum())
        ss_res = float((r ** 2).sum())
        r2s.append(1.0 - ss_res / ss_tot if ss_tot > 0 else np.nan)
        ns_used.append(n)
        coef_mv.append(float(beta[1]))
        coef_vol.append(float(beta[2]))
        # 系数 t 值（正态近似）
        dof = n - 3
        if dof > 0:
            s2 = ss_res / dof
            try:
                cov = s2 * np.linalg.inv(xmat.T @ xmat)
                se = np.sqrt(np.maximum(np.diag(cov), 1e-30))
                t_mv.append(float(beta[1] / se[1]))
                t_vol.append(float(beta[2] / se[2]))
            except np.linalg.LinAlgError:
                pass
    diag = {
        "days_regressed": len(r2s),
        "n_obs_median": float(np.median(ns_used)) if ns_used else float("nan"),
        "n_obs_min": int(min(ns_used)) if ns_used else 0,
        "r2_mean": float(np.mean(r2s)) if r2s else float("nan"),
        "r2_median": float(np.median(r2s)) if r2s else float("nan"),
        "coef_mv_mean": float(np.mean(coef_mv)) if coef_mv else float("nan"),
        "coef_vol_mean": float(np.mean(coef_vol)) if coef_vol else float("nan"),
        "t_mv_mean_abs": float(np.mean(np.abs(t_mv))) if t_mv else float("nan"),
        "t_vol_mean_abs": float(np.mean(np.abs(t_vol))) if t_vol else float("nan"),
        "t_mv_frac_abs_gt2": float(np.mean(np.abs(t_mv) > 2)) if t_mv else float("nan"),
        "t_vol_frac_abs_gt2": float(np.mean(np.abs(t_vol) > 2)) if t_vol else float("nan"),
    }
    return resid, diag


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
    ap.add_argument("--n", type=int, default=119,
                    help="累计生成数（BH-FDR 的 m；batch4 = 115 + 4 张卡）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]

    exp_c00 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                         causal_ladder(data["mom60"], 0.00, -0.10))

    symbols = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    _, mv = load_close_mv(dates, symbols)

    sc_n1, rdiag = residualize(score, mv, vol)

    # 退化性核验：每个有分数交易日 top-50 集合是否与 C00 一致
    has = np.array([np.isfinite(score[t]).any() for t in range(score.shape[0])])
    days = np.flatnonzero(has)
    ta = topk_sets(score, days, 50)
    tb = topk_sets(sc_n1, days, 50)
    n_same = sum(1 for t in days if ta[int(t)] == tb[int(t)])

    r = run_candidate({"name": "b4_N1_resid",
                       "desc": "批次4 N1：逐日横截面 OLS score~log_float_mv+vol60 取残差后 top-K；其余同 C00",
                       "score": sc_n1, "exposure": exp_c00}, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_c00}, data, vol)

    d_all = np.r_[r["is_daily_mean"] - base["is_daily_mean"],
                  r["oos_daily_mean"] - base["oos_daily_mean"]]
    max_abs_diff = float(np.nanmax(np.abs(d_all)))
    n_diff_days = int(np.sum(np.abs(d_all) > 0))

    fwd = fwd_return(ret, 20)
    ic = ic_gate(sc_n1, fwd, dates)

    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch4",
        "axis": "N1_resid",
        "params": {"score": "_score_icw_w20.npy", "hold": 20, "m_pos": 50, "mode": "invvol",
                   "universe": 150, "cost_roundtrip": 0.0014,
                   "breadth_ladder": [0.65, 0.20], "mom60_ladder": [0.00, -0.10],
                   "K": 25, "L": 120, "lag": 21,
                   "regressors": ["log_float_mv", "vol60"]},
        "n_trials_for_bh": a.n,
        "regression": rdiag,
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
        "vs_base_oos_p": float(p),
        "sig_bh_q0.10": sig_bh,
        "daily_compound_oos": daily,
        "daily_target_gap_x": float(DAILY_TARGET / daily) if daily and daily > 0 else None,
        "pass_a_10x": pass_a,
        "pass_b_daily1pct": pass_b,
        "passed": passed,
    }
    p_out = OUT / "b4_n1_resid.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print("[b4_N1_resid] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  regression: days={rdiag['days_regressed']} n_med={rdiag['n_obs_median']:.0f} "
          f"R2_med={rdiag['r2_median']:.4f} coef_mv={rdiag['coef_mv_mean']:+.4f} "
          f"coef_vol={rdiag['coef_vol_mean']:+.4f}")
    print(f"  degeneracy: top50 same {n_same}/{len(days)} days, "
          f"daily max|Δ|={max_abs_diff:.3e} (n_days_diff={n_diff_days})")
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
