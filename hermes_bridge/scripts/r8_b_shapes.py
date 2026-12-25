"""R8-B：重试 B 档（20%/10%，Calmar 2.0）——换**暴露形状**而不是只扫 l1。

上一轮 IS 否决的是「l1=0.60 单阶梯」（IS Calmar 0.667 / IS MDD 18.04%）。
本轮试三种**形状**变体（每次只改一维：暴露形状）：

  B1 连续线性：w = clip(0.5 + 3*(breadth20 - 0.5), 0, 1)          —— 去掉三档台阶
  B2 二维斜坡：w = clip(breadth20,0,1) * clip(mom60*5, 0, 1)      —— 两个闸门相乘而非取 min
  B3 第三闸门：w = min(B2, clip(1 - 2*vol_rank, 0, 1))            —— 再加市场波动闸

判据（写死）：IS MDD <= 12% 且 IS Calmar >= 0.973 才进入 OOS 判定；
否则记「IS 否决」，并给出 IS MDD 的实测分布（不许只写一句不可达）。

产物：out/r8_b_shapes.json
用法：../backend/.venv/bin/python scripts/r8_b_shapes.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
COST_RT = 0.0014
B_IS_MDD = 0.12          # IS 回撤预算（B 档门槛）
B_IS_CALMAR = 0.973      # 基线 IS Calmar（R7-1 相位分散）


def shape_continuous(b20: np.ndarray, mom: np.ndarray, _vol: np.ndarray) -> np.ndarray:
    w = 0.5 + 3.0 * (b20 - 0.5)
    return np.clip(w, 0.0, 1.0)


def shape_2d_ramp(b20: np.ndarray, mom: np.ndarray, _vol: np.ndarray) -> np.ndarray:
    return np.clip(b20, 0.0, 1.0) * np.clip(mom * 5.0, 0.0, 1.0)


def shape_third_gate(b20: np.ndarray, mom: np.ndarray, vol: np.ndarray) -> np.ndarray:
    """市场波动闸：横截面平均 60 日波动越高，暴露越低（滚动分位，滞后 1 日）。"""
    mv = np.nanmean(np.where(np.isfinite(vol), vol, np.nan), axis=1)
    mv = np.r_[np.nan, mv[:-1]]                       # 滞后 1 日
    rank = np.full(mv.size, np.nan)
    for t in range(60, mv.size):
        seg = mv[t - 59:t + 1]
        if np.isfinite(seg).sum() >= 30:
            rank[t] = float(np.mean(seg <= mv[t]))
    base = shape_2d_ramp(b20, mom, vol)
    return np.minimum(base, np.clip(1.0 - 2.0 * rank, 0.0, 1.0))


SHAPES = {"B1_连续线性": shape_continuous,
          "B2_二维斜坡": shape_2d_ramp,
          "B3_第三闸门": shape_third_gate}


def main() -> int:
    import audit_r7 as audit

    dates = np.load(OUT / "_cache_dates.npy")
    audit.DATES = dates
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    vol = audit.stock_vol_indep(ret, 60)
    from r7_phase import smooth
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, mom60[:-1]]

    ports = {k: audit.simulate_indep(ret, *audit.build_weight_matrix(score, k, audit.M_POS, vol, "invvol"))
             for k in audit.OFFSETS}

    rows = []
    for name, fn in SHAPES.items():
        w = fn(b20, mom, vol)
        dw = np.abs(np.diff(np.r_[1.0, w]))
        per_is, per_oos, parts = [], [], []
        for k in audit.OFFSETS:
            ps = audit.exposure_indep(ports[k], w) - COST_RT * dw
            parts.append(ps)
            per_is.append(audit.m_metrics(ps, dates, *IS))
            per_oos.append(audit.m_metrics(ps, dates, *OOS))
        is_agg, oos_agg = audit.m_agg(per_is), audit.m_agg(per_oos)
        blend = np.mean(np.vstack(parts), axis=0)
        gate_ok = bool(is_agg["mdd"] is not None and abs(is_agg["mdd"]) <= B_IS_MDD
                       and is_agg["calmar"] is not None and is_agg["calmar"] >= B_IS_CALMAR)
        rows.append({"shape": name,
                     "exposure_mean": float(np.nanmean(w)),
                     "is": is_agg, "oos": oos_agg,
                     "blend_oos": audit.m_metrics(blend, dates, *OOS),
                     "pass_is_gate": gate_ok,
                     "verdict": "IS 通过 → 进入 OOS 判定" if gate_ok else "IS 否决"})
        print(f"[{name}] 暴露均值 {np.nanmean(w):.3f} | IS C={is_agg['calmar']:.3f} "
              f"MDD={is_agg['mdd']:+.2%} | OOS C={oos_agg['cagr']:+.2%} "
              f"MDD={oos_agg['mdd']:+.2%} Calmar={oos_agg['calmar']:.3f} | {rows[-1]['verdict']}",
              flush=True)

    mdds = [abs(r["is"]["mdd"]) for r in rows if r["is"]["mdd"] is not None]
    out = {"criteria": {"is_mdd_max": B_IS_MDD, "is_calmar_min": B_IS_CALMAR},
           "rows": rows,
           "is_mdd_distribution": {"min": float(min(mdds)) if mdds else None,
                                   "max": float(max(mdds)) if mdds else None},
           "b_tier_reachable": bool(any(r["pass_is_gate"] for r in rows))}
    (OUT / "r8_b_shapes.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print(f"[IS MDD 分布] {min(mdds):.2%} ~ {max(mdds):.2%}" if mdds else "[IS MDD] n/a")
    print(f"[判定] B 档 IS 门槛{'可过' if out['b_tier_reachable'] else '仍不可过（三种形状全部 IS 否决）'}")
    print(f"[out] {OUT / 'r8_b_shapes.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
