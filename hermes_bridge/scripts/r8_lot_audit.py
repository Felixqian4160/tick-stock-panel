"""R8 适用性①：整手（100 股）约束下的真实可执行性。

回答：给定资金 C、暴露 w、持仓数 M，多少个标的连一手都买不起；实际暴露是多少。
核心结论会被 AUDIT_R8.md 引用，用来修正 APPLICABILITY.md 的资金下界。

产物：out/r8_lot.json
用法：../backend/.venv/bin/python scripts/r8_lot_audit.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

OUT = BRIDGE / "out"
HOLD, M_POS, L1 = 20, 50, 0.30
CAPITALS = [500_000.0, 1_000_000.0, 3_000_000.0, 5_000_000.0, 10_000_000.0, 20_000_000.0]


def lot_shares(target_value: float, price: float) -> int:
    """按 100 股整手向下取整的股数（0 表示买不起）。"""
    if not np.isfinite(price) or price <= 0:
        return 0
    if not np.isfinite(target_value) or target_value <= 0:
        return 0
    return int(np.floor(target_value / price / 100.0)) * 100


def effective_exposure(capital: float, target_w: float, m_pos: int, prices: np.ndarray) -> dict:
    """统计整手约束下的实际暴露。

    预算按**可用标的数**分摊（与 simulate_weighted 的 w/w.sum() 归一化一致），
    而不是死按 m_pos 摊——否则候选不足 50 只的日子会被人为低估。

    契约（R9 属性测试锁定）：只买**前 slots = min(m_pos, 可用数) 只**，
    调用方传入的价格按优先级（排名）排列。若不对 prices 截断，
    传 60 只价格而 m_pos=50 时会把预算按 50 份摊、却对 60 只各买一份，
    实际暴露最多可达名义的 1.2 倍 —— 那是超配，违反「纯多头、无杠杆、暴露 ≤ 目标」。
    """
    px = np.asarray(prices, dtype=float)
    px = px[np.isfinite(px) & (px > 0)]
    if m_pos <= 0:
        return {'achieved_w': 0.0, 'n_unaffordable': int(px.size),
                'n_total': int(px.size), 'min_ticket': 0.0}
    if capital <= 0 or px.size == 0 or not np.isfinite(target_w) or target_w <= 0:
        return {"achieved_w": 0.0, "n_unaffordable": int(px.size), "n_total": int(px.size),
                "min_ticket": 0.0}
    slots = max(1, min(m_pos, int(px.size)))
    px = px[:slots]                       # ← 只买 slots 只，保证 sum ≤ capital*target_w
    per = capital * target_w / slots
    shares = np.array([lot_shares(per, p) for p in px], dtype=float)
    value = float((shares * px).sum())
    return {"achieved_w": value / capital, "n_unaffordable": int((shares == 0).sum()),
            "n_total": int(px.size), "min_ticket": float(per)}


def main() -> int:
    from build_score import load_close_mv
    from r7_phase import gate, smooth

    ret = np.load(OUT / "_cache_ret.npy")           # noqa: F841  仅为确认缓存存在
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    close, _mv = load_close_mv(dates, syms)

    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, L1)

    rows = []
    for cap in CAPITALS:
        achieved, unaff, nominal = [], [], []
        for t in range(0, dates.size - 1):
            if t % HOLD or not np.isfinite(w[t]) or float(w[t]) <= 0:
                continue                      # 全现金日不建仓，不参与整手可行性统计
            row = score[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            top = ok[np.argsort(-row[ok])[:M_POS]]
            e = effective_exposure(cap, float(w[t]), M_POS, close[t][top])
            if e["n_total"] < 10:
                continue
            achieved.append(e["achieved_w"])
            unaff.append(e["n_unaffordable"] / e["n_total"])
            nominal.append(float(w[t]))
        nom = float(np.mean(nominal)) if nominal else 0.0
        ach = float(np.mean(achieved)) if achieved else 0.0
        rows.append({
            "capital": cap,
            "nominal_w_mean": nom,
            "achieved_w_mean": ach,
            "achieved_over_nominal": (ach / nom) if nom > 0 else None,
            "unaffordable_ratio_mean": float(np.mean(unaff)) if unaff else None,
            "n_rebalance_days": len(achieved),
        })
        r = rows[-1]
        ratio = f"{r['achieved_over_nominal']:.1%}" if r["achieved_over_nominal"] is not None else "n/a"
        print(f"  资金 {cap / 1e4:>6.0f}万: 名义 {nom:.3f} → 实际 {ach:.3f}（达成 {ratio}）"
              f"｜买不起比例 {r['unaffordable_ratio_mean'] or 0:.1%}", flush=True)

    pairs = [(float(r["achieved_over_nominal"]), i) for i, r in enumerate(rows)
             if r["achieved_over_nominal"] is not None]
    worst = rows[min(pairs)[1]] if pairs else None
    verdict = {
        "min_viable_capital": next((r["capital"] for r in rows
                                    if (r["achieved_over_nominal"] or 0) >= 0.85), None),
        "worst_capital": worst["capital"] if worst else None,
        "worst_ratio": worst["achieved_over_nominal"] if worst else None,
        "rule": "达成率 >= 85% 视为可跑",
    }
    (OUT / "r8_lot.json").write_text(
        json.dumps({"rows": rows, "verdict": verdict}, ensure_ascii=False, indent=2, default=float),
        encoding="utf-8")
    mv = verdict["min_viable_capital"]
    print(f"[判定] 可跑资金下界 ≈ {mv / 1e4:.0f}万（达成率>=85%）" if mv
          else "[判定] 所有档位达成率均 <85%，资金下界高于 2000万")
    print(f"[out] {OUT / 'r8_lot.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
