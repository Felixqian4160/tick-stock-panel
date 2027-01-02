#!/usr/bin/env python
"""批次 2 候选评估（gen_strategy batch2）—— 围绕 b1_gate_relax 的邻域搜索。

单变量候选：只动一个闸门阶梯轴（mom60 或 breadth），其余完全固定为 b1_gate_relax 口径：
- 打分 out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 基础暴露 = min(causal_ladder(breadth, 0.55, 0.10), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-2026-12-11

评估流程（任务书要求）：
1. 三窗口 IC 门槛（train 2020-2024 / oos 2025-2026 / holdout 2026）
2. harness run_candidate（5 offset、IS/OOS）
3. 多重比较：vs C00 基线日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
4. holdout 锁定：脚本不读 2026 做任何选参
5. 日复利：(1+cagr)^(1/242)-1 与 1%/日 差距

用法:
  ../backend/.venv/bin/python scripts/b2_eval.py --axis mom --value -0.05,-0.10 --n 111
  ../backend/.venv/bin/python scripts/b2_eval.py --axis breadth --value 0.55,0.15 --n 111
产物: out/b2_<axis>_<value>.json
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
BREADTH_BASE = (0.55, 0.10)   # b1_gate_relax 的 breadth 阶梯
MOM_BASE = (0.00, -0.10)      # C00 的 mom60 阶梯


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--axis", required=True, choices=["mom", "breadth"])
    ap.add_argument("--value", required=True,
                    help="hi,mid 两个数，如 -0.05,-0.10 或 0.55,0.15")
    ap.add_argument("--n", type=int, default=111,
                    help="累计生成数（BH-FDR 的 m；batch2 = 107 + 4 张卡）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]

    br_hi, br_mid = BREADTH_BASE
    mom_hi, mom_mid = MOM_BASE
    hi, mid = (float(x) for x in a.value.split(","))
    if a.axis == "mom":
        mom_hi, mom_mid = hi, mid
        name = f"b2_mom_{hi:+g}_{mid:+g}".replace("+", "")
    else:
        br_hi, br_mid = hi, mid
        name = f"b2_br_{hi:g}_{mid:g}"

    exp = np.minimum(causal_ladder(data["breadth"], br_hi, br_mid),
                     causal_ladder(data["mom60"], mom_hi, mom_mid))

    # C00 原基线双闸门（0.65/0.20 与 0.00/-0.10）—— BH 对照基准
    exp_c00 = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                         causal_ladder(data["mom60"], 0.00, -0.10))

    cand = {"name": name,
            "desc": f"批次2 单变量：{a.axis} 阶梯 ({hi:+g}, {mid:+g})；"
                    f"breadth=({br_hi:g},{br_mid:g}) mom60=({mom_hi:+g},{mom_mid:+g})",
            "score": score, "exposure": exp}
    r = run_candidate(cand, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_c00}, data, vol)

    # 三窗口 IC 门槛（score 未改，与 b1_eval 修复后口径同）
    fwd = fwd_return(ret, 20)
    ic = ic_gate(score, fwd, dates)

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
        "batch": "batch2",
        "axis": a.axis,
        "value": a.value,
        "params": {"breadth_ladder": [br_hi, br_mid], "mom60_ladder": [mom_hi, mom_mid],
                   "hold": 20, "m_pos": 50, "mode": "invvol", "cost_roundtrip": 0.0014},
        "n_trials_for_bh": a.n,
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
    p_out = OUT / f"b2_{a.axis}_{a.value.replace(',', '_')}.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{name}] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w != "pass" and w != "rule")
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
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