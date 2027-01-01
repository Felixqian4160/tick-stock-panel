#!/usr/bin/env python3
"""R151 —— 暴露轴重搜（PREREG_R151_EXPOSURE_AXIS.md）。

H1 无闸门 / H2 阈值放宽 / H3 单闸门 / H4 无闸门+回撤止损（对组合回撤，因果滞后 1 日）。
两套判据并列：A 套（原）OOS Calmar>1.33 且 MDD 不劣于 −6.02%；B 套（外部对标）OOS CAGR≥30%。
产物：out/r151_exposure_axis.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import causal_ladder, exposure_from_ladder, load, run_candidate, vol_matrix  # noqa: E402

OUT = HERE / "out"


def dd_stop(ret: np.ndarray, thresh: float = 0.10, low: float = 0.5) -> np.ndarray:
    """因果回撤止损闸：用已实现净值回撤（滞后 1 日）→ 回撤>thresh 时暴露降为 low。"""
    daily = np.nan_to_num(ret, nan=0.0).mean(axis=1)   # 等权近似（仅用于状态判定）
    nav = np.cumprod(1.0 + daily)
    peak = np.maximum.accumulate(nav)
    dd = nav / peak - 1.0
    ex = np.where(dd > -thresh, 1.0, low)
    out = np.zeros_like(ex)                            # 滞后 1 日
    out[1:] = ex[:-1]
    return out


def main() -> int:
    data = load()
    ret = data["ret"]
    vol = vol_matrix(ret, 60)
    br, mo = data["breadth"], data["mom60"]

    exp_dual = np.minimum(causal_ladder(br, 0.65, 0.20), causal_ladder(mo, 0.00, -0.10))
    exp_seed = causal_ladder(br, 0.65, 0.20)
    exps = {
        "H1_nogate": np.ones_like(exp_dual),
        "H2_relaxed": np.minimum(causal_ladder(br, 0.50, 0.20), causal_ladder(mo, -0.05, -0.10)),
        "H3_breadth_only": exp_seed,
        "H4_nogate_ddstop": np.minimum(np.ones_like(exp_dual), dd_stop(ret)),
    }
    res = {"round": "R151", "prereg": "PREREG_R151_EXPOSURE_AXIS.md", "candidates": []}
    r0 = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线", "score": data["score"],
                        "exposure": exp_dual}, data, vol)
    r0.pop("is_daily_mean", None); r0.pop("oos_daily_mean", None)
    res["candidates"].append(r0)
    print(f"C00_baseline  IS {r0['is']['cagr']:7.2%} {r0['is']['calmar']:5.2f} | "
          f"OOS {r0['oos']['cagr']:7.2%} {r0['oos']['calmar']:5.2f} mdd {r0['oos']['mdd']:7.2%} "
          f"exp {float(exp_dual.mean()):.2f}")
    for name, ex in exps.items():
        r = run_candidate({"name": name, "desc": "exposure axis", "score": data["score"],
                           "exposure": ex}, data, vol)
        r.pop("is_daily_mean", None); r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
        print(f"{name:18s} IS {r['is']['cagr']:7.2%} {r['is']['calmar']:5.2f} | "
              f"OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:5.2f} mdd {r['oos']['mdd']:7.2%} "
              f"exp {float(ex.mean()):.2f}")
    (OUT / "r151_exposure_axis.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
