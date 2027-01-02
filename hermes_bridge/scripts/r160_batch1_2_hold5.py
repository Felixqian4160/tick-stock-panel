#!/usr/bin/env python3
"""R160 batch1-2 —— 单变量 hold=5（其余全部 C00 基线口径）。

预注册（card_body_batch1.md）：
- 打分 C00 `_score_icw_w20.npy`（ICW K25 L120 lag21），universe=150，成本 0.0014
- 只动 hold：20 → 5；m_pos=50、mode=invvol、双闸门阶梯不变
- 评估：三窗口 IC 门槛 → run_candidate（5 offset IS/OOS）→ BH-FDR q=0.10（n=累计生成数）
- 判据 A：OOS Calmar > 1.33 且 OOS MDD 不劣于 −6.02%
- 判据 B：OOS 日复利 ≥ 1%

产物：out/r160_batch1_2_hold5.json
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r29_candidates  # noqa: E402

OUT = HERE / "out"
WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}
FWD = 20
MIN_STOCKS = 30
N_CUMULATIVE = 107  # 累计生成数：R157 的 102 + R159 的 1 + batch1 四张卡（含本卡）


def _avg_rank(x: np.ndarray) -> np.ndarray:
    """平均秩（处理并列），返回 1..n。"""
    order = np.argsort(x, kind="stable")
    s = x[order]
    r = np.empty(x.size, dtype="float64")
    i = 0
    while i < s.size:
        j = i
        while j + 1 < s.size and s[j + 1] == s[i]:
            j += 1
        r[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return r


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = _avg_rank(a), _avg_rank(b)
    ra -= ra.mean()
    rb -= rb.mean()
    den = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / den) if den > 0 else float("nan")


def three_window_ic(score: np.ndarray, ret: np.ndarray, dates: np.ndarray) -> dict:
    """score 对 fwd20 的逐日横截面 Spearman IC，按三窗口汇总。"""
    x = np.nan_to_num(ret, nan=0.0)
    ny, ns = x.shape
    fwd = np.full((ny, ns), np.nan)
    fin = np.isfinite(ret)
    for t in range(0, ny - FWD):
        # 窗口内任一日无收益（停牌/未上市）→ fwd 置 NaN
        okw = fin[t + 1:t + 1 + FWD].all(axis=0)
        f = np.prod(1.0 + x[t + 1:t + 1 + FWD], axis=0) - 1.0
        fwd[t] = np.where(okw, f, np.nan)
    per = {}
    for wname, (a, b) in WINDOWS.items():
        m = (dates >= a) & (dates <= b)
        ics = []
        for t in np.flatnonzero(m):
            s, f = score[t], fwd[t]
            ok = np.isfinite(s) & np.isfinite(f)
            if ok.sum() < MIN_STOCKS:
                continue
            ic = _spearman(s[ok], f[ok])
            if np.isfinite(ic):
                ics.append(ic)
        arr = np.array(ics)
        per[wname] = {
            "n_dates": int(arr.size),
            "ic_mean": float(arr.mean()) if arr.size else None,
            "ic_ir": float(arr.mean() / arr.std(ddof=1)) if arr.size > 1 and arr.std(ddof=1) > 0 else None,
            "ic_pos": float((arr > 0).mean()) if arr.size else None,
        }
    ics3 = [per[w]["ic_mean"] for w in WINDOWS]
    ok3 = all(v is not None and v > 0 for v in ics3)
    gate = bool(ok3 and per["holdout_2026"]["ic_mean"] is not None
                and abs(per["holdout_2026"]["ic_mean"]) >= 0.02)
    return {"windows": per, "gate_pass": gate}


def main() -> int:
    data = r29_candidates.load()
    vol = r29_candidates.vol_matrix(data["ret"], 60)
    exp = np.minimum(r29_candidates.causal_ladder(data["breadth"], 0.65, 0.20),
                     r29_candidates.causal_ladder(data["mom60"], 0.00, -0.10))

    ic = three_window_ic(data["score"], data["ret"], data["dates"])

    base = r29_candidates.run_candidate({"name": "C00_baseline", "desc": "基线对照",
                            "score": data["score"], "exposure": exp}, data, vol)
    cand = r29_candidates.run_candidate({"name": "b1_2_hold5", "desc": "单变量 hold 20→5（其余同 C00）",
                            "score": data["score"], "exposure": exp, "hold": 5}, data, vol)

    daily = (1.0 + cand["oos"]["cagr"]) ** (1.0 / 242.0) - 1.0
    mult250 = (1.0 + daily) ** 250.0
    diff = cand["oos_daily_mean"] - base["oos_daily_mean"]
    t, p = r29_candidates.tstat(diff)
    # BH-FDR 单候选最保守门槛（rank 1 阈值）
    bh_thresh_rank1 = 0.10 / N_CUMULATIVE
    bh_pass = bool(p <= bh_thresh_rank1)
    dsr = r29_candidates.deflated_sharpe(cand["oos_daily_mean"], N_CUMULATIVE)

    crit_a = bool(cand["oos"]["calmar"] > 1.33 and cand["oos"]["mdd"] >= -0.0602)
    crit_b = bool(daily >= 0.01)
    passed = bool((crit_a or crit_b) and bh_pass and ic["gate_pass"])

    res = {
        "round": "R160",
        "card": "t_10a50f89 batch1-2 hold=5",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "axis": "hold", "param": {"hold": 5, "m_pos": 50, "mode": "invvol",
                                  "exposure": "min(causal_ladder(breadth,0.65,0.20), causal_ladder(mom60,0.00,-0.10))"},
        "protocol": {"is": list(r29_candidates.IS_RANGE), "oos": list(r29_candidates.OOS_RANGE),
                     "offsets": list(r29_candidates.OFFSETS), "cost_roundtrip": 0.0014,
                     "n_cumulative_for_bh": N_CUMULATIVE},
        "ic_gate": ic,
        "baseline": {k: base[k] for k in ("name", "is", "oos", "exposure_mean")},
        "candidate": {"name": cand["name"], "is": cand["is"], "oos": cand["oos"],
                      "exposure_mean": cand["exposure_mean"]},
        "daily_compound": daily,
        "multiple_250d": mult250,
        "gap_to_12_03x": 12.03 / mult250,
        "vs_baseline": {"t": t, "p": p, "bh_thresh_rank1_q0.10_n107": bh_thresh_rank1,
                        "bh_pass": bh_pass, "dsr": dsr},
        "criteria": {"A_calmar_gt_1.33_and_mdd_ge_-6.02pct": crit_a,
                     "B_daily_compound_ge_1pct": crit_b,
                     "ic_gate": ic["gate_pass"], "bh_fdr": bh_pass},
        "passed": passed,
    }
    (OUT / "r160_batch1_2_hold5.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")

    print("IC gate:", json.dumps(ic["windows"], ensure_ascii=False))
    print(f"IC gate_pass={ic['gate_pass']}")
    print(f"C00 baseline: IS {base['is']} OOS {base['oos']}")
    print(f"b1_2_hold5:   IS {cand['is']}")
    print(f"b1_2_hold5:   OOS {cand['oos']} exp={cand['exposure_mean']:.3f}")
    print(f"daily_compound={daily:.6f} 250d_mult={mult250:.3f} gap_to_12.03x={12.03/mult250:.2f}")
    print(f"vs_base t={t:.3f} p={p:.4g} bh_thresh={bh_thresh_rank1:.6f} bh_pass={bh_pass} dsr={dsr['dsr']:.3f}")
    print(f"critA={crit_a} critB={crit_b} PASSED={passed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
