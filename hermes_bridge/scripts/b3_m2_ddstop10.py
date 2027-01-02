#!/usr/bin/env python
"""批次 3 卡 3（gen_strategy batch3-3）—— 机制 M2：分级止损，X = 10%。

单变量候选：只改一个**机制**，gate 阶梯参数完全不动（C00 双闸门原基线）：
- 打分 out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 基础暴露 = min(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))
- hold=20, m_pos=50, mode=invvol, universe=150, 成本 0.0014 往返, 5 offset 均值
- IS 2020-2024 / OOS 2025-2026-12-11

M2 分级止损（X=10%，减半到 0.5，因果滞后 1 日）：
    mult_t = 0.5 if drawdown_{t-1} < -X else 1.0
    exposure_t = base_exposure_t × mult_t
  - drawdown 用**实际（止损后）组合 NAV** 的峰谷计算（不是未止损路径），
    因此按日序递归：先算与 exposure 无关的原始 cohort 收益 raw[u]，再递推
    e[u] → r[u] → NAV[u] → dd[u] → mult[u+1]（严格因果）。
  - 恢复：dd 回到 0（创新高）即 mult 回 1.0。
  - 暴露变动按 harness 同口径收费 COST_RATE × |Δe|（只在有持仓日），首日不收费。
  - 等价性校验：dd_stop = inf（永不触发）必须与 r29_candidates.simulate 逐位相等。

评估流程：
1. 三窗口 IC 门槛（score 未改 → 与 C00 同分，同一 IC 结果，记录）
2. harness 口径（5 offset、IS/OOS）
3. 多重比较：vs C00 基线日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
4. holdout 锁定：不读 2026 做选参
5. 日复利：(1+cagr)^(1/242)-1 与 1%/日 差距

用法: ../backend/.venv/bin/python scripts/b3_m2_ddstop10.py --dd-stop 0.10 --n 115
产物: out/b3_m2_ddstop_10.json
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
    COST_RATE,
    HOLD,
    IS_RANGE,
    M_POS,
    OFFSETS,
    OOS_RANGE,
    causal_ladder,
    load,
    metrics_from_daily,
    run_candidate,
    simulate,
    tstat,
    vol_matrix,
    window_mask,
)

OUT = HERE / "out"
DAILY_TARGET = 0.01
BREADTH_BASE = (0.65, 0.20)
MOM_BASE = (0.00, -0.10)


def _cohort_raw(ret, score, vol, offset, hold, m_pos, mode):
    """复刻 simulate(exposure=1) 的 cohort 循环 → (raw, cnt)，raw 与 exposure 无关。"""
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    ent = np.zeros(ny)          # 入场成本计数（harness 口径：每期入场收 COST_RATE，**不乘暴露**）
    x = np.nan_to_num(ret, nan=0.0)
    held: list[int] = []
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        order = ok[np.argsort(-row[ok])]
        keep_pool = set(order[: min(int(m_pos * 1.0), order.size)].tolist())
        keep = [s for s in held if s in keep_pool]
        for s in order[: min(m_pos, order.size)]:
            if len(keep) >= m_pos:
                break
            if s not in keep:
                keep.append(s)
        top = np.array(keep[:m_pos], dtype="int64")
        held = top.tolist()
        if top.size == 0:
            continue

        if mode == "equal":
            w = np.ones(top.size)
        elif mode == "invvol":
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        elif mode == "riskscore":
            v = vol[t][top]
            w = np.where(np.isfinite(v) & (v > 0), np.maximum(row[top], 1e-6) / v, np.nan)
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        else:
            raise ValueError(mode)
        s = w.sum()
        if not np.isfinite(s) or s <= 0:
            continue
        w = w / s
        end = min(t + 1 + hold, ny)
        acc[t + 1:end] += (x[t + 1:end][:, top] @ w)
        cnt[t + 1:end] += 1
        ent[t + 1] += 1.0
    gross = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    # 入场成本：harness 口径下按「入场日有 cohort」计 COST_RATE，不随暴露缩放
    # （r29_candidates.simulate 里 `acc[t+1] -= COST_RATE` 在乘 exposure 之前）
    cost_ent = np.where(cnt > 0, ent / np.maximum(cnt, 1) * COST_RATE, 0.0)
    return {"gross": gross, "cost_ent": cost_ent, "cnt": cnt}


def simulate_ddstop(ret, score, vol, offset, hold, m_pos, mode, base_exp, dd_stop,
                    reduce_to=0.5):
    """M2：组合回撤 > dd_stop（滞后 1 日）→ 暴露 × reduce_to。严格因果。"""
    ny = ret.shape[0]
    cb = _cohort_raw(ret, score, vol, offset, hold, m_pos, mode)
    gross, cost_ent, cnt = cb["gross"], cb["cost_ent"], cb["cnt"]

    mult = np.ones(ny)
    out = np.zeros(ny)
    e_arr = np.zeros(ny)
    nav = 1.0
    peak = 1.0
    prev_e = float(base_exp[0])          # 与 simulate 的 prepend=exposure[0] 一致
    for u in range(ny):
        eu = float(base_exp[u]) * mult[u]
        r = gross[u] * eu - cost_ent[u] - COST_RATE * abs(eu - prev_e) * float(cnt[u] > 0)
        out[u] = r
        e_arr[u] = eu
        prev_e = eu
        nav *= 1.0 + r
        peak = max(peak, nav)
        dd = nav / peak - 1.0
        if u + 1 < ny:
            mult[u + 1] = reduce_to if dd < -dd_stop else 1.0
    return {"daily": out, "mult": mult, "exposure": e_arr, "active": cnt > 0}


def eval_stop(ret, score, vol, base_exp, dates, dd_stop, reduce_to=0.5):
    """5 offset × (IS, OOS)，口径与 run_candidate 一致。"""
    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    is_runs, oos_runs, is_daily, oos_daily, per_offset = [], [], [], [], []
    stop_days_is = stop_days_oos = 0
    for off in OFFSETS:
        s = simulate_ddstop(ret, score, vol, off, HOLD, M_POS, "invvol",
                            base_exp, dd_stop, reduce_to)
        d = s["daily"]
        di, do = d[is_m], d[oos_m]
        is_runs.append(metrics_from_daily(di))
        oos_runs.append(metrics_from_daily(do))
        is_daily.append(di)
        oos_daily.append(do)
        trig = s["mult"] < 1.0
        sd_i, sd_o = int((trig & is_m).sum()), int((trig & oos_m).sum())
        stop_days_is += sd_i
        stop_days_oos += sd_o
        per_offset.append({"offset": off, "is": is_runs[-1], "oos": oos_runs[-1],
                           "stop_days_is": sd_i, "stop_days_oos": sd_o,
                           "exposure_mean": float(np.mean(s["exposure"]))})

    def avg(runs, key):
        vals = [r[key] for r in runs if np.isfinite(r[key])]
        return float(np.mean(vals)) if vals else float("nan")

    return {
        "is": {k: avg(is_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos": {k: avg(oos_runs, k) for k in ("cagr", "mdd", "sharpe", "calmar")},
        "oos_calmar_min": float(min(r["calmar"] for r in oos_runs)),
        "is_daily_mean": np.mean(np.vstack(is_daily), axis=0),
        "oos_daily_mean": np.mean(np.vstack(oos_daily), axis=0),
        "exposure_mean": float(np.mean([p["exposure_mean"] for p in per_offset])),
        "stop_days_is": stop_days_is,
        "stop_days_oos": stop_days_oos,
        "per_offset": per_offset,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dd-stop", type=float, default=0.10)
    ap.add_argument("--reduce-to", type=float, default=0.5)
    ap.add_argument("--n", type=int, default=115,
                    help="累计生成数（BH-FDR 的 m；batch2 111 + batch3 4 卡）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]
    base_exp = np.minimum(causal_ladder(data["breadth"], *BREADTH_BASE),
                          causal_ladder(data["mom60"], *MOM_BASE))

    # 等价性校验：dd_stop=inf 必须与 harness simulate 逐位相等
    chk = simulate_ddstop(ret, score, vol, 0, HOLD, M_POS, "invvol", base_exp, float("inf"))
    ref = simulate(ret, score, vol, 0, HOLD, M_POS, "invvol", base_exp)
    eq = bool(np.allclose(chk["daily"], ref, rtol=0.0, atol=1e-15))
    max_abs = float(np.max(np.abs(chk["daily"] - ref)))

    r = eval_stop(ret, score, vol, base_exp, dates, a.dd_stop, a.reduce_to)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": base_exp}, data, vol)

    fwd = fwd_return(ret, 20)
    ic = ic_gate(score, fwd, dates)

    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    name = f"b3_M2_ddstop_{a.dd_stop * 100:g}"
    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch3", "axis": "M2_dd_stop", "name": name,
        "params": {"dd_stop": a.dd_stop, "reduce_to": a.reduce_to,
                   "breadth_ladder": list(BREADTH_BASE), "mom60_ladder": list(MOM_BASE),
                   "hold": HOLD, "m_pos": M_POS, "mode": "invvol",
                   "cost_roundtrip": COST_RATE, "lag": "因果滞后 1 日（e[u] 由 dd[u-1] 决定）"},
        "n_trials_for_bh": a.n,
        "equiv_check_inf": {"allclose": eq, "max_abs_diff": max_abs},
        "baseline": {k: base[k] for k in ("is", "oos")},
        "candidate": {k: v for k, v in r.items()
                      if k not in ("is_daily_mean", "oos_daily_mean", "per_offset")},
        "per_offset": r["per_offset"],
        "ic_gate": ic,
        "vs_base_oos_p": float(p),
        "sig_bh_q0.10": sig_bh,
        "daily_compound_oos": daily,
        "daily_target_gap_x": float(DAILY_TARGET / daily) if daily and daily > 0 else None,
        "pass_a_10x": pass_a,
        "pass_b_daily1pct": pass_b,
        "passed": passed,
    }
    p_out = OUT / f"b3_m2_ddstop_{a.dd_stop * 100:g}.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{name}] equiv(inf)==harness: {eq} (max|Δ|={max_abs:.2e})")
    print("  IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in ic if w not in ("pass", "rule"))
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline IS  {fmt(base['is'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  exposure_mean {r['exposure_mean']:.3f}  stop_days IS {r['stop_days_is']} / "
          f"OOS {r['stop_days_oos']}")
    for po in r["per_offset"]:
        print(f"    o{po['offset']}: IS {po['is']['cagr'] * 100:6.2f}% / "
              f"{po['is']['mdd'] * 100:6.2f}% | OOS {po['oos']['cagr'] * 100:6.2f}% / "
              f"{po['oos']['mdd'] * 100:6.2f}% / Calmar {po['oos']['calmar']:6.3f} | "
              f"stop OOS {po['stop_days_oos']}")
    print(f"  daily compound {daily * 100:.4f}%  (target 1%, gap "
          f"{out['daily_target_gap_x']:.2f}x)")
    print(f"  vs base p={p:.4f}  BH(q=0.10,n={a.n}) sig={sig_bh}")
    print(f"  A(10x)={pass_a}  B(daily1%)={pass_b}  passed={passed}")
    print(f"  written {p_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
