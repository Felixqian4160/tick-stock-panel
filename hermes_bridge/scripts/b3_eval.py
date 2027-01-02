#!/usr/bin/env python
"""批次 3 候选评估（gen_strategy batch3，机制轴）—— M1 分数加权。

单变量候选：只改一个**机制**，gate 阶梯参数完全不动（C00 双闸门原基线）：
- 打分 out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 基础暴露 = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-2026-12-11

M1（本卡）：把 gate 信号从「暴露乘子」改成「分数乘子」：
    score' = score × gate_t     （gate = 因果滞后 1 日的双闸门阶梯，取 0 / 0.3 / 1.0）
    exposure ≡ 1.0              （暴露不再缩放）
  - gate == 0 的交易日：score' 置 NaN（无选股信号 → 不新开 cohort），
    而不是 score×0=0（那会让全体同分，argmax 退化成按代码顺序取前 50，
    等于静默回退选股 —— 与 TSP「无 score 时静默回退」同类陷阱）。
  - gate > 0 的交易日：乘正标量不改变当日排名 → top-50 与基线逐位相同，
    差异只来自 gate=0.3 日不再打折、gate=0 日不再停仓（已有 cohort 继续按 1.0 持有）。

评估流程（任务书要求）：
1. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026）
2. harness run_candidate（5 offset、IS/OOS）
3. 多重比较：vs C00 基线日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
4. holdout 锁定：脚本不读 2026 做任何选参
5. 日复利：(1+cagr)^(1/242)-1 与 1%/日 差距

用法:
  ../backend/.venv/bin/python scripts/b3_eval.py --axis m1 --n 111
产物: out/b3_m1.json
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
BREADTH_BASE = (0.65, 0.20)   # C00 基线 breadth 阶梯（本批不动 gate 参数）
MOM_BASE = (0.00, -0.10)      # C00 基线 mom60 阶梯


def m1_score(score: np.ndarray, gate: np.ndarray) -> np.ndarray:
    """M1：分数乘子机制。gate==0 的日子置 NaN（不选股），其余按标量缩放。"""
    g = np.asarray(gate, dtype="float64")
    sc = score * g[:, None]
    sc[~np.isfinite(g) | (g <= 0)] = np.nan
    return sc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--axis", required=True, choices=["m1"])
    ap.add_argument("--n", type=int, default=111,
                    help="累计生成数（BH-FDR 的 m；batch2 累计 111 + batch3 3 张卡）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]

    gate = np.minimum(causal_ladder(data["breadth"], *BREADTH_BASE),
                      causal_ladder(data["mom60"], *MOM_BASE))
    exp_c00 = gate.copy()

    sc = m1_score(score, gate)
    cand = {"name": "b3_M1_score_weight",
            "desc": "批次3 机制 M1：score' = score × gate_t（gate=双闸门阶梯，暴露恒 1.0）；"
                    "gate=0 日 score 置 NaN",
            "score": sc, "exposure": np.ones_like(gate)}
    r = run_candidate(cand, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_c00}, data, vol)

    # 三窗口 IC 门槛：用 M1 的 score'（gate=0 置 NaN 的因果版）
    fwd = fwd_return(ret, 20)
    ic = ic_gate(sc, fwd, dates)
    ic_base = ic_gate(score, fwd, dates)

    # 多重比较：候选 vs C00 基线 的 OOS 日收益差
    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    gate_vals = {f"{v:g}": int((gate == v).sum()) for v in (0.0, 0.3, 1.0)}

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch3",
        "axis": "M1_score_weight",
        "params": {"breadth_ladder": list(BREADTH_BASE), "mom60_ladder": list(MOM_BASE),
                   "hold": 20, "m_pos": 50, "mode": "invvol", "cost_roundtrip": 0.0014,
                   "gate_value_counts": gate_vals},
        "n_trials_for_bh": a.n,
        "baseline": {k: base[k] for k in ("is", "oos")},
        "candidate": {k: v for k, v in r.items()
                      if k not in ("is_daily_mean", "oos_daily_mean")},
        "ic_gate": ic,
        "ic_gate_baseline": ic_base,
        "vs_base_oos_p": float(p),
        "sig_bh_q0.10": sig_bh,
        "daily_compound_oos": daily,
        "daily_target_gap_x": float(DAILY_TARGET / daily) if daily and daily > 0 else None,
        "pass_a_10x": pass_a,
        "pass_b_daily1pct": pass_b,
        "passed": passed,
    }
    p_out = OUT / "b3_m1.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{cand['name']}] gate counts {gate_vals}")
    print("  IC gate(M1 score'): "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print("  IC gate(baseline) : "
          + " ".join(f"{w}={ic_base[w]['ic_mean']:+.4f}"
                     for w in ic_base if w not in ("pass", "rule"))
          + f" -> pass={ic_base['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  exposure_mean {r['exposure_mean']:.3f}")
    print(f"  daily compound {daily * 100:.4f}%  (target 1%, gap "
          f"{out['daily_target_gap_x']:.2f}x)")
    print(f"  vs base p={p:.4f}  BH(q=0.10,n={a.n}) sig={sig_bh}")
    print(f"  A(10x)={pass_a}  B(daily1%)={pass_b}  passed={passed}")
    print(f"  written {p_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
