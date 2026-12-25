"""R5 定稿策略 → 最新调仓日的建议指令（只输出，不下单）。

契约与桥接器一致：symbol / action / qty_ratio / signal_source / strategy_version / timestamp。
qty_ratio = 组合权重 × 当日暴露 w_t（逆波动加权），空仓部分留现金。

运行: ../backend/.venv/bin/python scripts/r5_orders.py
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

from r5_combo import smooth  # noqa: E402
from r5_confirm import market_mom60  # noqa: E402
from r5_exposure import OUT  # noqa: E402
from r5_weights import stock_vol  # noqa: E402

HOLD = 20
M_POS = 50
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    symbols = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    sc = np.load(OUT / "_score_icw_w20.npy")
    raw = np.load(OUT / "_r5_breadth_raw.npy")

    b20 = smooth(raw, 20)
    mom = market_mom60(dates)
    vol = stock_vol(ret, 60)

    t = max(t for t in range(sc.shape[0]) if t % HOLD == 0 and np.any(~np.isnan(sc[t])))
    row = sc[t]
    ok = np.flatnonzero(~np.isnan(row))
    top = ok[np.argsort(-row[ok])[:M_POS]]

    # 暴露：用 t 日收盘的宽度与动量（作用于 t+1）
    b, m = b20[t], mom[t]
    w_b = 1.0 if b > B_HI else (L1 if b > B_LO else 0.0)
    w_m = 1.0 if m > M_HI else (L1 if m > M_LO else 0.0)
    w = min(w_b, w_m)

    v = vol[t][top]
    iv = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-12), np.nan)
    if np.isfinite(iv).any():
        iv = np.where(np.isfinite(iv), iv, np.nanmedian(iv))
    else:
        iv = np.ones(top.size)
    iv = iv / iv.sum()

    ts = datetime.now(UTC).astimezone().isoformat()
    ver = f"adaptive-r5/icw25_w20_invvol_m50_gate_dual_l130/{ts[:10]}"
    ins = [{"symbol": symbols[j], "action": "buy",
            "qty_ratio": round(float(w * iv[i]), 6),
            "signal_source": "tsp:factor:icw_w20_top25_composite",
            "strategy_version": ver, "timestamp": ts,
            "score": round(float(row[j]), 6), "invvol_w": round(float(iv[i]), 6)}
           for i, j in enumerate(top)]
    payload = {
        "rebalance_date": str(dates[t]),
        "regime_exposure": round(float(w), 4),
        "cash_ratio": round(max(0.0, 1.0 - w), 6),
        "n_positions": len(ins),
        "exposure_detail": {"breadth20": round(float(b), 4), "mom60": round(float(m), 4),
                            "w_breadth": w_b, "w_momentum": w_m,
                            "rule": "w = min(breadth_ladder, momentum_ladder)"},
        "instructions": ins,
        "note": "仅建议指令，不自动下单；qty_ratio 为组合权重（已含暴露），现金部分不下单",
    }
    p = OUT / "final_instructions_r5.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[orders] {dates[t]} | breadth20 {b:.3f} mom60 {m:+.3f} → 暴露 {w:.2f} 现金 {1-w:.2f}")
    print(f"[orders] {len(ins)} 只，qty_ratio 合计 {sum(float(i['qty_ratio']) for i in ins):.4f}")
    print("[orders] 首 3: " + ", ".join(f"{i['symbol']}({i['qty_ratio']:.4f})" for i in ins[:3]))

    # 追加一个满仓示例日（最近一次 w=1.0 的调仓日），便于核对非零权重形态
    ex = None
    for t2 in range(sc.shape[0] - 1, -1, -1):
        if t2 % HOLD or t2 == t or not np.any(~np.isnan(sc[t2])):
            continue
        bb, mm = b20[t2], mom[t2]
        w2 = min(1.0 if bb > B_HI else (L1 if bb > B_LO else 0.0),
                 1.0 if mm > M_HI else (L1 if mm > M_LO else 0.0))
        if w2 >= 0.999:
            row2 = sc[t2]
            ok2 = np.flatnonzero(~np.isnan(row2))
            top2 = ok2[np.argsort(-row2[ok2])[:M_POS]]
            v2 = vol[t2][top2]
            iv2 = np.where(np.isfinite(v2) & (v2 > 0), 1.0 / np.maximum(v2, 1e-12), np.nan)
            iv2 = np.where(np.isfinite(iv2), iv2, np.nanmedian(iv2))
            iv2 = iv2 / iv2.sum()
            ex = {"rebalance_date": str(dates[t2]),
                  "regime_exposure": round(float(w2), 4), "cash_ratio": 0.0,
                  "exposure_detail": {"breadth20": round(float(bb), 4), "mom60": round(float(mm), 4)},
                  "instructions": [{"symbol": symbols[j], "action": "buy",
                                    "qty_ratio": round(float(w2 * iv2[i]), 6),
                                    "signal_source": "tsp:factor:icw_w20_top25_composite",
                                    "strategy_version": ver, "timestamp": ts,
                                    "score": round(float(row2[j]), 6),
                                    "invvol_w": round(float(iv2[i]), 6)}
                                   for i, j in enumerate(top2)],
                  "note": "满仓示例日，仅建议指令，不自动下单"}
            print(f"[orders] 满仓示例 {dates[t2]} | breadth20 {bb:.3f} mom60 {mm:+.3f}")
            break
    payload["full_exposure_example"] = ex
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[out] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
