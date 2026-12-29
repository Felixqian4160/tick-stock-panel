#!/usr/bin/env python
# ruff: noqa: N806
"""R43 诊断：C20 的回撤究竟来自系统性 beta 还是个股层面？

R43 §9 结论 4 断言「回撤来自系统性 beta 而非个股事件」——依据是「否决事件股后 MDD 几乎不变」
（−6.35% → −6.29%），那是**间接**证据。本脚本给出直接分解：

1. 取 C20（R41·H01）在 OOS 的逐日组合收益 r_p，与同池等权市场收益 r_m。
2. 全样本 OLS：r_p = a + b·r_m + e，报告 beta / alpha / R²。
3. 定位 C20 的最大回撤区间（峰→谷），在该区间内分解：
   累计收益 = beta 贡献（b·Σr_m） + 残差贡献（Σe），报告两者占比。
4. 判定：若 |beta 贡献| ≥ 70% 的总跌幅 → 判「系统性 beta 主导」，
   个股层风控（事件否决/止损）在该区间结构上不可能补齐缺口。

只读已有产物，不训练、不改任何基线。

用法：
  TICK_HEAVY_MIN_AVAILABLE_BYTES=0 ../backend/.venv/bin/python scripts/r43_dd_attribution.py
输出：hermes_bridge/out/r43_dd_attribution.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"

sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    HOLD,
    M_POS,
    OFFSETS,
    causal_ladder,
    simulate,
    vol_matrix,
)
from r34_external_lab import pct_rank  # noqa: E402
from r35_valuation_lab import restrict  # noqa: E402
from r41_fullu_lab import load_log_float_mv  # noqa: E402

OOS = ("2025-01-01", "2026-12-11")


def max_dd_span(nav: np.ndarray) -> tuple[int, int, float]:
    """返回 (峰下标, 谷下标, MDD)。NAV 已前置 1.0 语义由调用方保证。"""
    peak = 0
    best = (0, 0, 0.0)
    for i in range(len(nav)):
        if nav[i] > nav[peak]:
            peak = i
        dd = nav[i] / nav[peak] - 1.0
        if dd < best[2]:
            best = (peak, i, dd)
    return best


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy").astype(str)
    syms = np.load(OUT / "_cache_symbols.npy").astype(str)
    u0 = np.load(OUT / "_score_icw_w20_u0.npy")
    breadth = np.load(OUT / "_r5_breadth.npy")
    mom60 = np.load(OUT / "_r5_mom60.npy")
    vol = vol_matrix(ret, 60)
    exp = np.minimum(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))

    logmv = load_log_float_mv(dates, syms)
    u0r, mvr = pct_rank(u0), pct_rank(logmv)
    c20 = restrict(u0r - mvr, np.isfinite(u0r) & np.isfinite(mvr))

    # 逐日组合收益（5 offset 均值，与正式口径一致）
    daily = np.mean([simulate(ret, c20, vol, o, HOLD, M_POS, "invvol", exp) for o in OFFSETS], axis=0)
    m = (dates >= OOS[0]) & (dates <= OOS[1])
    rp = daily[m]

    # 同池等权市场收益（只用当日有价的标的）
    rm = np.zeros_like(rp)
    for i, t in enumerate(np.flatnonzero(m)):
        row = ret[t]
        ok = np.isfinite(row)
        rm[i] = row[ok].mean() if ok.any() else 0.0

    # OLS
    X = np.column_stack([np.ones_like(rm), rm])
    coef, *_ = np.linalg.lstsq(X, rp, rcond=None)
    alpha_d, beta = float(coef[0]), float(coef[1])
    resid = rp - (alpha_d + beta * rm)
    ss_tot = float(((rp - rp.mean()) ** 2).sum())
    r2 = 1.0 - float((resid ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0

    # 最大回撤区间分解（NAV 前置 1.0，防首日亏损被吞）
    # 注意：nav[i] = prod(1+rp[0..i-1])，故 nav 索引 i 对应 rp 索引 i-1。
    #       峰值 nav 索引 pk → 峰值 NAV 落在 rp 索引 pk-1 的收盘；谷值同理 tr-1。
    nav = np.concatenate([[1.0], np.cumprod(1.0 + rp)])
    pk, tr, mdd = max_dd_span(nav)
    seg_p = rp[pk:tr] if tr > pk else np.array([0.0])
    seg_m = rm[pk:tr] if tr > pk else np.array([0.0])
    d_all = dates[m]
    peak_date = str(d_all[pk - 1]) if pk >= 1 else f"OOS 起点之前（{OOS[0]}）"
    trough_date = str(d_all[tr - 1]) if tr >= 1 else f"OOS 起点之前（{OOS[0]}）"
    tot = float((1 + seg_p).prod() - 1)
    beta_part = beta * float(seg_m.sum())
    resid_part = tot - beta_part
    share = abs(beta_part) / abs(tot) if tot != 0 else float("nan")

    out = {
        "target": "C20 (= R41·H01) 回撤归因", "oos": list(OOS), "n_days": int(m.sum()),
        "ols": {"alpha_daily": alpha_d, "alpha_annual": alpha_d * 244,
                "beta": beta, "r2": r2},
        "mdd": {"value": mdd, "peak_date": peak_date, "trough_date": trough_date,
                "n_days_in_span": int(tr - pk),
                "note": "nav 前置 1.0：nav 索引 i ↔ rp 索引 i-1，日期已按此对齐"},
        "decomposition": {"total_seg_return": tot, "beta_part": beta_part,
                          "resid_part": resid_part, "beta_share_of_loss": share},
        "verdict": ("系统性 beta 主导" if (share == share and share >= 0.70)
                    else "个股/alpha 层面主导"),
        "threshold": "|beta 贡献| ≥ 70% 总跌幅 → 系统性 beta 主导",
    }
    (OUT / "r43_dd_attribution.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
