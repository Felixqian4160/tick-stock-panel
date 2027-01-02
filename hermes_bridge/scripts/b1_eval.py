#!/usr/bin/env python
"""批次 1 候选策略统一评估（gen_strategy batch1）。

单变量候选：只改一个轴（hold / m_pos / exposure 阶梯 / mode），其余固定为
C00 基线口径：
- 打分 out/_score_icw_w20.npy（248 uf_ 因子，ICW K25 L120 lag21，ST 掩码）
- 暴露 min(breadth 阶梯 0.65/0.20, mom60 阶梯 0.00/−0.10)（因果滞后 1 日）
- 成本 0.0014 往返，5 offset 取均值，IS 2020-2024 / OOS 2025-2026-12-11

评估流程（任务书要求）：
1. 三窗口 IC 门槛：score 的 fwd20 横截面 rank IC，train 2020-2024 /
   oos 2025-2026 / holdout 2026，三段同号为正且 holdout |IC| ≥ 0.02
2. harness 回测 run_candidate（5 offset）
3. 多重比较：vs C00 基线日收益差 t 检验 → BH-FDR q=0.10（n=累计生成数）
4. holdout 锁定：脚本不读 2026 做任何选参，只报 IC 是否过门槛
5. 日复利：(1+cagr)^(1/242)-1 与 1%/日（12.03x）差距

用法:
  ../backend/.venv/bin/python scripts/b1_eval.py --axis m_pos --value 100
产物: out/b1_<axis>_<value>.json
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

from r29_candidates import (  # noqa: E402
    causal_ladder,
    load,
    run_candidate,
    tstat,
    vol_matrix,
)

OUT = HERE / "out"
IC_WINDOWS = {
    "train_2020_2024": ("2020-01-01", "2024-12-31"),
    "oos_2025_2026": ("2025-01-01", "2026-12-11"),
    "holdout_2026": ("2026-01-01", "2026-12-11"),
}
IC_MIN_NAMES = 30
IC_HOLDOUT_MIN = 0.02
FWD = 20
DAILY_TARGET = 0.01


def fwd_return(ret: np.ndarray, h: int = FWD) -> np.ndarray:
    """未来 h 日复利收益；任一天缺收益则该格为 NaN（严格，不补 0）。"""
    ny = ret.shape[0]
    out = np.full_like(ret, np.nan, dtype="float64")
    if ny <= h:
        return out
    block = ret[1:]  # block[k, i] = ret[i + 1 + k]
    ok = np.isfinite(block)
    # 缺失收益按 1.0（即 0 收益）参与连乘，但计数不足 → 该格整格置 NaN。
    # 注意必须写 1.0 + block 而不是 1.0：写 1.0 会让缺值格乘进因子 1，
    # 只有「整列全缺」才显式 NaN，混合缺值列会被污染成常数 −1.0
    # （实测 fwd[500] 全为 −1.0，rank IC 退化成常数 → ic_gate 假通过）。
    x = np.where(ok, 1.0 + block, 1.0)
    n_rows = ny - h
    prod = np.ones((n_rows, ret.shape[1]), dtype="float64")
    cnt = np.zeros((n_rows, ret.shape[1]), dtype="float64")
    for k in range(h):
        prod *= x[k:k + n_rows]
        cnt += ok[k:k + n_rows]
    out[:n_rows] = np.where(cnt == h, prod - 1.0, np.nan)
    return out


def rank_ic_series(score: np.ndarray, fwd: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """逐日横截面 Spearman IC（≥IC_MIN_NAMES 只才计入），返回 IC 序列。"""
    ics: list[float] = []
    for t in np.flatnonzero(mask):
        s = score[t]
        f = fwd[t]
        ok = np.isfinite(s) & np.isfinite(f)
        if ok.sum() < IC_MIN_NAMES:
            continue
        a = s[ok]
        b = f[ok]
        ra = np.argsort(np.argsort(a)).astype("float64")
        rb = np.argsort(np.argsort(b)).astype("float64")
        ra -= ra.mean()
        rb -= rb.mean()
        den = np.sqrt((ra ** 2).sum() * (rb ** 2).sum())
        if den > 0:
            ics.append(float((ra * rb).sum() / den))
    return np.asarray(ics, dtype="float64")


def ic_gate(score: np.ndarray, fwd: np.ndarray, dates: np.ndarray) -> dict:
    res: dict = {}
    for wname, (a, b) in IC_WINDOWS.items():
        mask = (dates >= a) & (dates <= b)
        ics = rank_ic_series(score, fwd, mask)
        res[wname] = {
            "ic_mean": float(ics.mean()) if ics.size else float("nan"),
            "n_dates": int(ics.size),
            "ic_pos_frac": float((ics > 0).mean()) if ics.size else float("nan"),
        }
    means = [res[w]["ic_mean"] for w in IC_WINDOWS]
    all_pos = bool(all(np.isfinite(m) and m > 0 for m in means))
    hold_ok = bool(np.isfinite(res["holdout_2026"]["ic_mean"])
                   and abs(res["holdout_2026"]["ic_mean"]) >= IC_HOLDOUT_MIN)
    res["pass"] = bool(all_pos and hold_ok)
    res["rule"] = "三段同号为正 且 |holdout IC| ≥ 0.02"
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--axis", required=True,
                    choices=["hold", "m_pos", "gate", "mode"])
    ap.add_argument("--value", required=True)
    ap.add_argument("--n", type=int, default=4,
                    help="累计生成数（BH-FDR 的 m）")
    a = ap.parse_args()

    data = load()
    ret, dates = data["ret"], data["dates"]
    vol = vol_matrix(ret, 60)
    score = data["score"]
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))

    cand: dict = {"name": f"b1_{a.axis}_{a.value}",
                  "desc": f"批次1 单变量：{a.axis}={a.value}",
                  "score": score, "exposure": exp_dual}
    if a.axis == "hold":
        cand["hold"] = int(a.value)
    elif a.axis == "m_pos":
        cand["m_pos"] = int(a.value)
    elif a.axis == "mode":
        cand["mode"] = a.value
    elif a.axis == "gate":
        hi, mid = (float(x) for x in a.value.split(","))
        cand["exposure"] = np.minimum(causal_ladder(data["breadth"], hi, mid),
                                      causal_ladder(data["mom60"], 0.00, -0.10))

    r = run_candidate(cand, data, vol)
    base = run_candidate({"name": "C00_baseline", "desc": "双闸门原基线",
                          "score": score, "exposure": exp_dual}, data, vol)

    # 三窗口 IC 门槛（打分不变，与基线同）
    fwd = fwd_return(ret, FWD)
    ic = ic_gate(score, fwd, dates)

    # 多重比较：候选 vs 基线 的 OOS 日收益差
    _, p = tstat(r["oos_daily_mean"] - base["oos_daily_mean"])
    # BH-FDR q=0.10，m = 累计生成数（批次 1 共 4 个候选）→ 门槛 q/m
    sig_bh = bool(p <= 0.10 / max(a.n, 1))

    oos_cagr = r["oos"]["cagr"]
    daily = float((1.0 + oos_cagr) ** (1.0 / 242.0) - 1.0) if oos_cagr > -1 else float("nan")
    # 判据
    pass_a = bool(r["oos"]["calmar"] > 1.33 and r["oos"]["mdd"] >= -0.0602)
    pass_b = bool(daily >= DAILY_TARGET)
    passed = bool(pass_a or pass_b)

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "batch": "batch1",
        "axis": a.axis,
        "value": a.value,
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
    p_out = OUT / f"b1_{a.axis}_{a.value.replace(',', '_')}.json"
    p_out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")

    def fmt(m: dict) -> str:
        return (f"CAGR {m['cagr'] * 100:7.2f}% / MDD {m['mdd'] * 100:7.2f}% / "
                f"Sharpe {m['sharpe']:6.3f} / Calmar {m['calmar']:6.3f}")

    print(f"[{cand['name']}] IC gate: "
          + " ".join(f"{w}={ic[w]['ic_mean']:+.4f}" for w in IC_WINDOWS)
          + f" -> pass={ic['pass']}")
    print(f"  IS  {fmt(r['is'])}")
    print(f"  OOS {fmt(r['oos'])}")
    print(f"  baseline OOS {fmt(base['oos'])}")
    print(f"  daily compound {daily * 100:.4f}%  (target 1%, gap "
          f"{out['daily_target_gap_x']:.2f}x)")
    print(f"  vs base p={p:.4f}  BH(q=0.10,n={a.n}) sig={sig_bh}")
    print(f"  A(10x)={pass_a}  B(daily1%)={pass_b}  passed={passed}")
    print(f"  written {p_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
