#!/usr/bin/env python3
"""R78 —— 结构性新假设（预注册 PREREG_R78_STRUCTURAL.md）。

四条候选都**不改因子、不改 K/L/M**，只改结构：
  H1 最小方差组合（收缩协方差求权重）
  H2 随机化选股（top-200 内随机抽 50）—— 诊断「排序精度」是否存在
  H3 排名跳变信号（Δ 百分位排名，抓新进入者）
  H4 日历时钟暴露（月末 3 日满仓，其余半仓）

用法：../backend/.venv/bin/python scripts/r78_structural.py
产物：out/r78_structural.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    COST_RATE,
    IS_RANGE,
    OOS_RANGE,
    causal_ladder,
    load,
    metrics_from_daily,
    vol_matrix,
    window_mask,
)

OUT = HERE / "out"
HOLD, M_POS, SEED = 20, 50, 20261230


def _top(row: np.ndarray, k: int) -> np.ndarray:
    ok = np.flatnonzero(~np.isnan(row))
    if ok.size == 0:
        return np.array([], dtype="int64")
    return ok[np.argsort(-row[ok])][:k]


def simulate2(ret, exposure, select_fn, weight_fn, offset, hold=HOLD, m_pos=M_POS):
    """cohort 模拟：select_fn(t, row) → top；weight_fn(t, top, row) → w（已归一）。"""
    ny = ret.shape[0]
    acc = np.zeros(ny)
    cnt = np.zeros(ny)
    x = np.nan_to_num(ret, nan=0.0)
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        top = select_fn(t)
        if top.size == 0:
            continue
        w = weight_fn(t, top)
        s = w.sum()
        if not np.isfinite(s) or s <= 0:
            continue
        w = w / s
        end = min(t + 1 + hold, ny)
        acc[t + 1:end] += (x[t + 1:end][:, top] @ w) * exposure[t + 1:end]
        cnt[t + 1:end] += 1
        acc[t + 1] -= COST_RATE
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    de = np.abs(np.diff(np.nan_to_num(exposure, nan=0.0),
                        prepend=np.nan_to_num(exposure, nan=0.0)[0]))
    return out - COST_RATE * de * (cnt > 0)


def _w_equal(top):
    return np.ones(top.size)


def _w_invvol(vol, t, top):
    v = vol[t][top]
    w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
    med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
    return np.where(np.isfinite(w), w, med)


def _w_minvar(ret, t, top, lam=0.3, lookback=60):
    """收缩协方差最小方差权重（长仓、无杠杆、因果）。"""
    a = ret[max(0, t - lookback + 1):t + 1][:, top]
    a = np.nan_to_num(a, nan=0.0)
    if a.shape[0] < 20 or top.size < 2:
        return np.ones(top.size)
    cov = np.cov(a, rowvar=False)
    d = np.diag(np.diag(cov))
    cov = (1 - lam) * cov + lam * d + 1e-10 * np.eye(top.size)
    try:
        inv = np.linalg.solve(cov, np.ones(top.size))
    except np.linalg.LinAlgError:
        return np.ones(top.size)
    w = np.maximum(inv, 0.0)
    return w if w.sum() > 0 else np.ones(top.size)


def rank_change(score: np.ndarray, lag: int = 20) -> np.ndarray:
    """Δ 百分位排名（当日排名 − lag 日前排名），只对两日都有值的标的定义。"""
    n_rows = score.shape[0]
    out = np.full_like(score, np.nan)
    for t in range(lag, n_rows):
        a, b = score[t], score[t - lag]
        ok = ~np.isnan(a) & ~np.isnan(b)
        n = int(ok.sum())
        if n < 20:
            continue
        ra = np.empty(n)
        rb = np.empty(n)
        ra[np.argsort(a[ok])] = np.arange(1, n + 1)
        rb[np.argsort(b[ok])] = np.arange(1, n + 1)
        out[t][ok] = (ra - rb) / n
    return out


def calendar_exposure(dates: np.ndarray) -> np.ndarray:
    """月末 3 个交易日内满仓，其余 0.5（纯日历，无行情）。"""
    import pandas as pd

    d = pd.to_datetime(dates)
    df = pd.DataFrame({"d": d})
    df["ym"] = df["d"].dt.to_period("M")
    df["rk"] = df.groupby("ym")["d"].rank(method="first", ascending=False)
    last3 = (df["rk"] <= 3).to_numpy()
    return np.where(last3, 1.0, 0.5)


def run_cand(name, desc, score, exposure, select_fn, weight_fn, dates, ret):
    res = {"name": name, "desc": desc, "is": [], "oos": []}
    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    for off in (0, 1, 2, 3, 4):
        d = simulate2(ret, exposure, select_fn, weight_fn, off)
        res["is"].append(metrics_from_daily(d[is_m]))
        res["oos"].append(metrics_from_daily(d[oos_m]))
        res.setdefault("daily_oos", []).append(d[oos_m])
    for k in ("is", "oos"):
        res[k + "_mean"] = {m: float(np.mean([x[m] for x in res[k]])) for m in res[k][0]}
    return res


def main() -> int:
    data = load()
    ret, dates, vol = data["ret"], data["dates"], vol_matrix(data["ret"], 60)
    breadth, mom60, base_score = data["breadth"], data["mom60"], data["score"]
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))

    def sel_score(row):
        return _top(row, M_POS)

    rng = np.random.default_rng(SEED)

    def sel_random(t):
        """H2：top-200 内随机抽 50（每期独立、固定种子）。"""
        pool = _top(base_score[t], 200)
        if pool.size <= M_POS:
            return pool
        return rng.choice(pool, size=M_POS, replace=False)

    rc = rank_change(base_score, 20)

    cands = [
        ("C00_baseline", "基线：ICW 分 + 逆波动 + 双闸门", base_score, exp_dual,
         lambda t: sel_score(base_score[t]), lambda t, top: _w_invvol(vol, t, top)),
        ("H1_minvar", "最小方差组合（收缩协方差权重）", base_score, exp_dual,
         lambda t: sel_score(base_score[t]), lambda t, top: _w_minvar(ret, t, top)),
        ("H2_random_from_top200", "随机化选股：top-200 内随机抽 50（诊断排序精度）", base_score,
         exp_dual, sel_random, lambda t, top: _w_invvol(vol, t, top)),
        ("H3_rank_change", "排名跳变信号（Δ20 日百分位排名）", rc, exp_dual,
         lambda t: sel_score(rc[t]), lambda t, top: _w_invvol(vol, t, top)),
        ("H4_calendar_exposure", "日历时钟暴露（月末 3 日满仓，其余 0.5）", base_score,
         calendar_exposure(dates), lambda t: sel_score(base_score[t]),
         lambda t, top: _w_invvol(vol, t, top)),
    ]

    out = {"round": "R78", "prereg": "PREREG_R78_STRUCTURAL.md", "hold": HOLD,
           "m_pos": M_POS, "cost_rt": COST_RATE, "candidates": []}
    base_oos_daily = None
    for name, desc, sc, ex, sel, wf in cands:
        r = run_cand(name, desc, sc, ex, sel, wf, dates, ret)
        if name == "C00_baseline":
            base_oos_daily = r.pop("daily_oos")
        else:
            cand_daily = r.pop("daily_oos")
            # 与基线的日收益差 t 检验（5 offset 拼接）
            a = np.concatenate(cand_daily)
            b = np.concatenate(base_oos_daily)
            diff = a - b
            sd = diff.std(ddof=1)
            t = diff.mean() / (sd / np.sqrt(diff.size)) if sd > 0 else float("nan")
            r["vs_base_oos_t"] = float(t)
            r["vs_base_oos_diff"] = float(diff.mean())
        out["candidates"].append(r)

    # BH-FDR over 4 new hypotheses
    import math

    from r29_candidates import bh_fdr

    names, pv = [], []
    for r in out["candidates"][1:]:
        names.append(r["name"])
        tt = abs(float(r["vs_base_oos_t"]))
        pv.append(float(math.erfc(tt / math.sqrt(2.0))))  # 正态近似双侧 p
    rej = bh_fdr(pv, 0.10)
    out["bh"] = {"method": "Benjamini-Hochberg FDR", "q": 0.10, "n": len(pv),
                 "names": names, "p": pv, "rejected": rej,
                 "n_reject": int(sum(rej))}

    (OUT / "r78_structural.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in out["candidates"]:
        o = r["oos_mean"]
        i = r["is_mean"]
        print(f"{r['name']:24s} OOS cagr {o['cagr']*100:6.2f}% mdd {o['mdd']*100:7.2f}% "
              f"calmar {o['calmar']:5.2f} | IS calmar {i['calmar']:5.2f} | t={r.get('vs_base_oos_t', 0):6.2f}")
    print("BH:", json.dumps(out.get("bh"), ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
