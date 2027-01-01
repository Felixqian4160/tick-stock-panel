"""R7-2：容量审计（ADTV 过滤）+ R7-3：B 档再尝试（IS MDD ≤12%）。

R7-2 容量：在候选池上追加「过去 20 日均成交额 ≥ 阈值」硬过滤，重跑定稿策略（相位分散口径），
          量化 Calmar 衰减，并用单笔占 ADTV 比例估计可承载资金上限。
R7-3 B 档：扫中档暴露 l1 ∈ {0.30,0.40,0.50,0.60,0.70} × 相位分散，要求
          IS MDD ≤ 12% 且 OOS 达 20%/10%；不满足则重申 IS 否决。

用法：../backend/.venv/bin/python scripts/r7_capacity.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402
from r7_phase import gate, smooth  # noqa: E402

OUT = BRIDGE / "out"
FV = BRIDGE.parent / "data" / "factor_values"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 50


def load_adtv(dates: np.ndarray, syms: list[str]) -> np.ndarray:
    """20 日均成交额（元），滞后 1 日（因果）。"""
    ny, ns = dates.size, len(syms)
    di = {str(d): i for i, d in enumerate(dates)}
    si = {s: j for j, s in enumerate(syms)}
    amt = np.full((ny, ns), np.nan)
    for y in range(2019, 2027):
        p = FV / f"{y}.parquet"
        if not p.is_file():
            continue
        cols = set(pl.read_parquet_schema(p).keys())
        if "amount" not in cols:
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "amount"])
        i = np.array([di.get(str(d), -1) for d in df["date"].to_list()])
        j = np.array([si.get(s, -1) for s in df["symbol"].to_list()])
        ok = (i >= 0) & (j >= 0)
        amt[i[ok], j[ok]] = df["amount"].to_numpy().astype(float)[ok]
    x = np.nan_to_num(amt, nan=0.0)
    cs = np.cumsum(np.r_[np.zeros((1, ns)), x], axis=0)
    out = np.full((ny, ns), np.nan)
    for t in range(21, ny):
        out[t] = (cs[t - 1] - cs[t - 21]) / 20.0          # 滞后 1 日
    return out


def one(p: np.ndarray, dates, s: str, e: str) -> dict:
    m = metrics(p, dates, s, e)
    m["calmar"] = (m["cagr"] / abs(m["mdd"])) if (m["cagr"] and m["mdd"]) else None
    return m


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    vol = stock_vol(ret, 60)
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    adtv = load_adtv(dates, syms)

    w_base = gate(b20, mom, 0.30)
    dw_base = np.abs(np.diff(np.r_[1.0, w_base]))

    def run(score_use, w, dw, mode="invvol"):
        ports = [simulate_weighted(ret, score_use, k, 20, M_POS, vol, mode, 0.0)
                 for k in OFFSETS]
        blend = np.mean(np.vstack(ports), axis=0)
        pb = apply_exposure(blend, w) - COST_RATE * dw
        return one(pb, dates, *IS), one(pb, dates, *OOS), ports

    is0, oos0, _ = run(score, w_base, dw_base)
    print(f"[R7-2] 无容量约束  IS {is0['cagr']:+.4f}/{is0['mdd']:+.4f} C={is0['calmar']:.3f} | "
          f"OOS {oos0['cagr']:+.4f}/{oos0['mdd']:+.4f} C={oos0['calmar']:.3f}")

    # ── ADTV 门槛扫描（单一维度：候选池流动性下限）──
    rows = []
    for thr in (0.0, 1e7, 3e7, 5e7, 1e8, 2e8):
        s2 = score.copy()
        if thr > 0:
            s2 = np.where(np.isfinite(adtv) & (adtv >= thr), s2, np.nan)
        cand = np.isfinite(s2).sum(axis=1)
        is_m, oos_m, _ports = run(s2, w_base, dw_base)
        rows.append({"adtv_min": thr, "is": is_m, "oos": oos_m,
                     "cand_median": int(np.median(cand[cand > 0])) if (cand > 0).any() else 0,
                     "calmar_retention": (oos_m["calmar"] / oos0["calmar"]) if oos0["calmar"] else None})
        print(f"  ADTV≥{thr/1e4:>7.0f}万: 候选中位 {rows[-1]['cand_median']:>3} | "
              f"IS {is_m['cagr']:+.4f}/{is_m['mdd']:+.4f} C={is_m['calmar']:.3f} | "
              f"OOS {oos_m['cagr']:+.4f}/{oos_m['mdd']:+.4f} C={oos_m['calmar']:.3f} | "
              f"保留 {(rows[-1]['calmar_retention'] or 0):.0%}")

    # ── 容量上限估计：单笔占 ADTV 比例 ──
    # 组合资金 C、M=50 只 ⇒ 单笔 ≈ C/50；要求单笔 ≤ 5% 的 20 日均 ADTV（冲击成本可控）
    p = np.isfinite(score) & np.isfinite(adtv)
    adtv_sel = adtv[p]
    med_adtv = float(np.median(adtv_sel))
    q25 = float(np.percentile(adtv_sel, 25))
    cap_5pct = q25 * 0.05 * M_POS          # 用 25 分位 ADTV 保守估计
    cap_10pct = q25 * 0.10 * M_POS
    print(f"[容量] 候选 ADTV 中位 {med_adtv/1e8:.2f}亿 / 25 分位 {q25/1e8:.2f}亿")
    print(f"[容量] 单笔占 5% ADTV → 资金上限 ≈ {cap_5pct/1e8:.2f} 亿；占 10% → {cap_10pct/1e8:.2f} 亿")

    # ── R7-3 B 档：中档暴露 l1 扫描（要求 IS MDD ≤12%）──
    bt = []
    for l1 in (0.30, 0.40, 0.50, 0.60, 0.70):
        w = gate(b20, mom, l1)
        dw = np.abs(np.diff(np.r_[1.0, w]))
        is_m, oos_m, _ = run(score, w, dw)
        tier = ("B" if (oos_m["cagr"] or 0) >= 0.20 and abs(oos_m["mdd"] or 9) <= 0.10 else
                "A" if (oos_m["cagr"] or 0) >= 0.15 and abs(oos_m["mdd"] or 9) <= 0.08 else "-")
        bt.append({"l1": l1, "is": is_m, "oos": oos_m, "tier": tier,
                   "is_mdd_ok": abs(is_m["mdd"] or 9) <= 0.12})
        print(f"  l1={l1:.2f}: IS {is_m['cagr']:+.4f}/{is_m['mdd']:+.4f} C={is_m['calmar']:.3f} | "
              f"OOS {oos_m['cagr']:+.4f}/{oos_m['mdd']:+.4f} C={oos_m['calmar']:.3f} → {tier} | "
              f"IS MDD≤12% {bt[-1]['is_mdd_ok']}")

    b_ok = [x for x in bt if x["tier"] == "B" and x["is_mdd_ok"]]
    out = {
        "capacity": {"rows": rows, "med_adtv": med_adtv, "q25_adtv": q25,
                     "cap_5pct_adtv": cap_5pct, "cap_10pct_adtv": cap_10pct},
        "b_tier": {"rows": bt, "b_with_is_mdd_le_12pct": b_ok,
                   "verdict": ("B 档可达成且 IS MDD≤12%" if b_ok
                               else "B 档 IS MDD≤12% 条件下不可达 → 维持 IS 否决")},
    }
    (OUT / "r7_capacity.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=float),
                                          encoding="utf-8")
    print(f"[判定] B 档：{out['b_tier']['verdict']}")
    print(f"[out] {OUT / 'r7_capacity.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
