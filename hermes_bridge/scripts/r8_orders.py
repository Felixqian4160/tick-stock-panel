"""R8 落地：整手感知的指令生成器（只输出，不下单）。

给定资金、暴露档位、选中的 (symbol, price) 与逆波动权重，生成 A 股可执行的买入清单：
- 每笔股数是 100 的整数倍（A 股最小交易单位）；
- 买不起一手（目标金额 < 一手市值）的标的剔除并计数；
- 权重先归一化，全零/全 NaN 退回等权。

产物（--date latest）：out/r8_orders_latest.json
用法：../backend/.venv/bin/python scripts/r8_orders.py --date latest --capital 1000000
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "out"
STRATEGY_VERSION = "r7-1-phase-blend-v2"
SIGNAL_SOURCE = "hb_r7_icw25"
HOLD = 20
M_POS = 50
OFFSETS = (0, 1, 2, 3, 4)


def _norm_weights(invvol: list[float] | np.ndarray, n: int) -> np.ndarray:
    """逆波动权重归一化；非有限或和 <=0 时退回等权。"""
    v = np.asarray(invvol, dtype=float).reshape(-1)
    if v.size != n:
        return np.full(n, 1.0 / n) if n else np.zeros(0)
    good = np.isfinite(v) & (v > 0)
    if not good.any():
        return np.full(n, 1.0 / n) if n else np.zeros(0)
    v = np.where(good, v, np.nanmedian(v[good]))
    s = float(v.sum())
    if not np.isfinite(s) or s <= 0:
        return np.full(n, 1.0 / n) if n else np.zeros(0)
    return v / s


def build_orders(capital: float, exposure: float,
                 picks: list[tuple[str, float]], invvol: list[float]) -> dict:
    """生成整手感知的买入清单。

    picks: [(symbol, price), ...]；invvol: 与 picks 等长的逆波动权重（未归一化）。
    """
    n = len(picks)
    if n == 0 or exposure <= 0 or capital <= 0:
        return {"instructions": [], "n_dropped": 0, "cash_after": float(max(capital, 0.0)),
                "invested": 0.0, "exposure_target": float(exposure)}

    w = _norm_weights(invvol, n)
    budget = float(capital) * float(exposure)
    instructions = []
    dropped = 0
    invested = 0.0

    for (sym, px), wt in zip(picks, w, strict=True):
        target_value = budget * float(wt)
        if not np.isfinite(px) or px <= 0 or target_value <= 0:
            dropped += 1
            continue
        qty = int(np.floor(target_value / px / 100.0)) * 100
        if qty <= 0:
            dropped += 1
            continue
        value = qty * float(px)
        invested += value
        instructions.append({
            "symbol": sym,
            "action": "buy",
            "qty": qty,
            "qty_ratio": float(wt),
            "price_ref": float(px),
            "value": float(value),
            "target_value": float(target_value),
            "signal_source": SIGNAL_SOURCE,
            "strategy_version": STRATEGY_VERSION,
        })

    cash_after = float(capital) - invested
    return {"instructions": instructions, "n_dropped": dropped,
            "cash_after": cash_after, "invested": invested,
            "exposure_target": float(exposure),
            "exposure_actual": invested / float(capital),
            "capital": float(capital)}


def _latest_rebalance_index(dates: np.ndarray, score: np.ndarray) -> tuple[int, int]:
    """最近一个满足 (t - offset) % HOLD == 0 且有非空打分行的 t，返回 (t, offset)。"""
    for t in range(dates.size - 1, -1, -1):
        if not np.isfinite(score[t]).any():
            continue
        for k in OFFSETS:
            if (t - k) % HOLD == 0:
                return t, k
    raise RuntimeError("找不到任何有效调仓日")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="latest", help="latest 或 YYYY-MM-DD")
    ap.add_argument("--capital", type=float, default=1_000_000.0)
    args = ap.parse_args()

    from r7_phase import gate, smooth

    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20 = np.r_[np.nan, smooth(raw_b, 20)[:-1]]
    mom = np.r_[np.nan, np.load(OUT / "_r5_mom60.npy")[:-1]]
    w = gate(b20, mom, 0.30)
    from audit_r7 import stock_vol_indep
    vol = stock_vol_indep(ret, 60)

    if args.date == "latest":
        t, off = _latest_rebalance_index(dates, score)
    else:
        t = int(np.flatnonzero(dates.astype(str) == args.date)[0])
        off = next(k for k in OFFSETS if (t - k) % HOLD == 0)

    row = score[t]
    ok = np.flatnonzero(~np.isnan(row))
    top = ok[np.argsort(-row[ok])[:M_POS]]
    exposure = float(w[t]) if np.isfinite(w[t]) else 0.0

    # 价格来自 factor_values 的 close
    from build_score import load_close_mv
    close, _mv = load_close_mv(dates, syms)
    picks = [(syms[i], float(close[t][i])) for i in top]
    if vol is not None:
        invvol = [float(1.0 / vol[t][i]) if np.isfinite(vol[t][i]) and vol[t][i] > 0 else 1.0
                  for i in top]
    else:
        invvol = [1.0] * len(top)

    res = build_orders(args.capital, exposure, picks, invvol)
    res.update({"date": str(dates[t]), "offset": off, "row_index": t,
                "gate": exposure, "n_picks": int(top.size),
                "generated_at": str(np.datetime64("now", "s"))})

    (OUT / "r8_orders_latest.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"[orders] {res['date']} | gate {exposure:.2f} | 目标 {len(res['instructions'])} 只 | "
          f"现金 {res['cash_after'] / args.capital:.1%} | 买不起剔除 {res['n_dropped']} 只")
    print(f"[out] {OUT / 'r8_orders_latest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
