#!/usr/bin/env python
"""批次 3（gen_strategy batch3）M3 轴：分数正交化（横截面去均值）。

本脚本只做 M3（卡片 t_45dfc45a）；M1 由 sibling 的 b3_eval.py 负责。

口径（其余全部同 C00）：
- 打分 out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 暴露 = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
  （不动 gate 阶梯）
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-01-01..2026-12-11

M3 机制：
  score'[t, i] = score[t, i] - mean_i(score[t, :])   （横截面内，仅对有限值求均值）
  → 再取 top-K

退化性说明（先验 + 脚本实测）：
  harness 的选股 = 逐日横截面排序取 top(m_pos)（mode=invvol 不按分数加权），
  行常数（每天一个均值）不改变排序 → M3 应与 C00 基线逐位相同。
  脚本显式核验：每日 top-50 集合是否一致 + 日收益差 max|Δ|。

评估流程（任务书要求）：
1. 三窗口 IC 门槛（fwd_return 用 R160 修复版 1.0+block 口径）
2. harness run_candidate（5 offset、IS/OOS）
3. 多重比较：vs C00 基线日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
4. holdout 锁定：不读 2026 做选参
5. 日复利：(1+cagr)^(1/242)-1 与 1%/日 差距

用法:
  ../backend/.venv/bin/python scripts/b3_eval_m3.py --n 115
产物: out/b3_m3_demean.json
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

OUT = HERE / "out"
DAILY_TARGET = 0.01


def cross_section_demean(score: np.ndarray) -> np.ndarray:
    """逐日横截面去均值（仅对有限值求均值，NaN 保持 NaN）。"""
    s = score.astype("float64", copy=True)
    ok = np.isfinite(s)
    cnt = ok.sum(axis=1)
    tot = np.where(ok, s, 0.0).sum(axis=1)
    mean = np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan)
    return np.where(ok, s - mean[:, None], np.nan)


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
    ap.add_argument("--n", type=int, default=115,
                    help="累计生成数（BH-FDR 的 m；batch1 107 + batch2 4 + batch3 4 = 115）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]

    exp_c00 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                         causal_ladder(data["mom60"], 0.00, -0.10))

    sc_m3 = cross_section_demean(score)

    # 退化性核验：每个有分数交易日 top-50 集合是否相同
    has = np.array([np.isfinite(score[t]).any() for t in range(score.shape[0])])
    days = np.flatnonzero(has)
    ta = topk_sets(score, days, 50)
    tb = topk_sets(sc_m3, days, 50)
    n_days = len(days)
    n_same = sum(1 for t in days if ta[int(t)] == tb[int(t)])
    differ_days = [int(t) for t in days if ta[int(t)] != tb[int(t)]]

    r = run_candidate({"name": "b3_M3_demean",
                       "desc": "批次3 M3：横截面 score - mean(score) 后取 top-K；其余同 C00",
                       "score": sc_m3, "exposure": exp_c00}, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_c00}, data, vol)

    # 逐位核验：候选 vs 基线日收益差（IS+OOS）
    d_all = np.r_[r["is_daily_mean"] - base["is_daily_mean"],
                  r["oos_daily_mean"] - base["oos_daily_mean"]]
    max_abs_diff = float(np.nanmax(np.abs(d_all)))
    n_diff_days = int(np.sum(np.abs(d_all) > 0))

    # 三窗口 IC 门槛（M3 分数；fwd 为 R160 修复版）
    fwd = fwd_return(ret, 20)
    ic = ic_gate(sc_m3, fwd, dates)

    # 多重比较：候选 vs C00 基线 的 OOS 日收益差
    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch3",
        "axis": "M3_demean",
        "params": {"score": "_score_icw_w20.npy", "hold": 20, "m_pos": 50, "mode": "invvol",
                   "universe": 150, "cost_roundtrip": 0.0014,
                   "breadth_ladder": [0.65, 0.20], "mom60_ladder": [0.00, -0.10],
                   "K": 25, "L": 120, "lag": 21},
        "n_trials_for_bh": a.n,
        "degeneracy_check": {
            "days_with_score": int(n_days),
            "top50_set_identical_days": int(n_same),
            "days_differ": len(differ_days),
            "first_differ_days": differ_days[:10],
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
    p_out = OUT / "b3_m3_demean.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print("[b3_M3_demean] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  degeneracy: top50 same {n_same}/{n_days} days, diff days={len(differ_days)}, "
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
