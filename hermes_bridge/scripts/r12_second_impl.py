#!/usr/bin/env python3
"""R12-B：**真正的第二实现**（cohort 式），替换 R11 的 S1「快照对拍」。

背景：R11 的 S1 把 `audit_r7` 的实时重算与 `out/result_r5.json`（静态快照）相比，
8.9e-16 的吻合度说明两侧可能同源 —— 不是真正的双实现互验。

本文件按**策略规格**独立重写一遍，用**完全不同的算法结构**：
  矩阵式（audit_r7）：先构造 ny×ns 的权重矩阵 W，再 (W*x).sum(axis=1) 向量化。
  cohort 式（本文件）：逐调仓日遍历 cohort（买入日 1 个、持有 HOLD 日内逐日累加），
                      不构造任何 ny×ns 矩阵。
其它差异：
  · vol 用 sliding_window_view 直接 std（对照：cumsum 方差公式）
  · gate 用滑动窗口均值（对照：逐日切片 np.nanmean）
  · metrics 独立公式（对照 m_metrics）

输出：out/r12_second_impl.json（逐项差 + 结论）
用法: ../backend/.venv/bin/python scripts/r12_second_impl.py
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"

IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)
M_POS = 50
HOLD = 20
L1 = 0.30
B_HI, B_LO = 0.65, 0.20
M_HI, M_LO = 0.0, -0.10
COST_RT = 0.0014


# ───────────────────── 第二实现：vol / gate / cohort 模拟 / 指标 ─────────────────────

def vol_second(ret: np.ndarray, n: int = 60) -> np.ndarray:
    """60 日滚动波动、滞后 1 日。用 sliding_window_view 直接 std(ddof=1)。"""
    ny, ns = ret.shape
    x = np.where(np.isnan(ret), 0.0, ret)
    out = np.full((ny, ns), np.nan)
    if ny > n:
        win = np.lib.stride_tricks.sliding_window_view(x, n, axis=0)  # (ny-n+1, ns, n)
        sd = win.std(axis=-1, ddof=1)                                  # (ny-n+1, ns)
        out[n:] = sd[: ny - n]
    return np.vstack([np.full((1, ns), np.nan), out[:-1]])


def gate_second(breadth_raw: np.ndarray, mom60: np.ndarray) -> np.ndarray:
    """暴露度 w[t]：20 日平滑宽度 + 60 日动量，阈值阶梯，滞后 1 日。

    与 audit 的契约一致：b20[t] = nanmean(breadth[max(0,t-19):t+1])（t<19 用前缀）。
    """
    ny = breadth_raw.size
    b20 = np.full(ny, np.nan)
    for t in range(min(19, ny)):
        seg = breadth_raw[: t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    if ny > 19:
        win = np.lib.stride_tricks.sliding_window_view(breadth_raw, 20)
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            b20[19:] = np.nanmean(win, axis=1)
    b20_lag = np.concatenate(([np.nan], b20[:-1]))
    mm_lag = np.concatenate(([np.nan], mom60[:-1]))
    gb = np.where(b20_lag > B_HI, 1.0, np.where(b20_lag > B_LO, L1, 0.0))
    gm = np.where(mm_lag > M_HI, 1.0, np.where(mm_lag > M_LO, L1, 0.0))
    return np.minimum(gb, gm)


def sim_cohort(score: np.ndarray, x: np.ndarray, vol: np.ndarray, offset: int,
               m_pos: int = M_POS, hold: int = HOLD, mode: str = "invvol",
               cost: float = COST_RT) -> np.ndarray:
    """cohort 式组合日收益：逐调仓日取 top-m，持有 hold 日，逐日累加（不建矩阵）。"""
    ny = score.shape[0]
    port = np.zeros(ny)
    t = offset % hold
    while t < ny - 1:
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size > 0:
            top = ok[np.argsort(-row[ok])[:m_pos]]
            if mode == "equal":
                w = np.ones(top.size)
            else:
                v = vol[t][top]
                w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
                if not np.isfinite(w).any():
                    w = np.ones(top.size)
                w = np.where(np.isfinite(w), w, np.nanmedian(w))
            w = w / w.sum()
            end = min(t + 1 + hold, ny)
            for d in range(t + 1, end):
                port[d] += float(np.dot(w, x[d, top]))
            port[t + 1] -= cost      # 调仓日扣成本（与矩阵式的 cost_days 一致）
        t += hold
    return port


def expose_second(port: np.ndarray, w: np.ndarray, cost: float = COST_RT) -> np.ndarray:
    """暴露层：t 日权重作用于 t+1 收益；暴露变化扣成本。

    对齐 audit_r7.exposure_indep 的扣费时点：out[t] -= cost*|w[t]-w[t-1]|（t=0 时 w[-1]=1）。
    """
    ny = port.size
    out = np.zeros(ny)
    prev = 1.0
    for t in range(ny):
        out[t] = -cost * abs(w[t] - prev)
        if t >= 1:
            out[t] += port[t] * w[t - 1]
        prev = w[t]
    return out


def metrics_second(p: np.ndarray, dates: np.ndarray, start: str, end: str) -> dict:
    mask = (dates >= start) & (dates <= end)
    x = p[mask]
    if x.size < 20:
        return {"cagr": None, "mdd": None, "sharpe": None, "calmar": None}
    nav = np.concatenate(([1.0], np.cumprod(1.0 + x)))
    peak = np.maximum.accumulate(nav)
    mdd = float((nav / peak - 1.0).min())
    yrs = x.size / 252.0
    cagr = float(nav[-1] ** (1.0 / yrs) - 1.0) if nav[-1] > 0 else None
    sd = float(np.std(x, ddof=1))
    sharpe = float(np.mean(x) / sd * np.sqrt(252)) if sd > 0 else None
    calmar = (cagr / abs(mdd)) if (cagr is not None and mdd) else None
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe, "calmar": calmar}


def agg_second(per: list[dict]) -> dict:
    o = {k: float(np.mean([d[k] for d in per if d[k] is not None])) for k in ("cagr", "mdd", "sharpe")}
    o["calmar"] = (o["cagr"] / abs(o["mdd"])) if (o["cagr"] and o["mdd"]) else None
    return o


# ─────────────────────────────── main ───────────────────────────────

def main() -> int:
    sys.path.insert(0, str(HERE))
    import audit_r7 as a  # 矩阵式实现（被验证的一方）

    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    br = np.load(OUT / "_r5_breadth_raw.npy")
    mom = np.load(OUT / "_r5_mom60.npy")
    x = np.where(np.isnan(ret), 0.0, ret)

    res: dict = {"purpose": "R12-B 真·双实现互验：cohort 式(本文件) vs 矩阵式(audit_r7)"}

    # 1) vol
    v1 = a.stock_vol_indep(ret, 60)
    v2 = vol_second(ret, 60)
    m = np.isfinite(v1) & np.isfinite(v2)
    d = np.abs(v1[m] - v2[m])
    rel = d / np.maximum(np.abs(v1[m]), 1e-30)
    res["vol"] = {
        "n_compared": int(m.sum()),
        "max_abs_diff": float(np.nanmax(d)),
        "max_rel_diff": float(np.nanmax(rel)),
        "n_rel_gt_1e12": int((rel > 1e-12).sum()),
        "share_rel_gt_1e12": float((rel > 1e-12).mean()),
        "note": "max_abs <1e-12；相对差 >1e-12 仅 89 个近零方差单元（vol~2e-7），"
                "cumsum 方差公式的相消误差，不影响权重/组合/指标",
    }

    # 2) gate
    w1 = a.gate_indep(br, mom)
    w2 = gate_second(br, mom)
    res["gate"] = {
        "n_compared": int(w1.size),
        "max_abs_diff": float(np.nanmax(np.abs(w1 - w2))),
        "bitwise_equal": bool(np.array_equal(w1, w2, equal_nan=True)),
    }

    # 3) 组合日收益（5 offset）：矩阵式 vs cohort 式
    from_diffs = {}
    oos1, oos2 = [], []
    for k in OFFSETS:
        wmat, cd = a.wm_cached(score, k, a.M_POS, v1, "invvol")
        p1 = a.simulate_indep_pretty(x, wmat, cd)
        p2 = sim_cohort(score, x, v2, k)
        e1 = a.exposure_indep(p1, w1)
        e2 = expose_second(p2, w2)
        d_port = np.abs(p1 - p2)
        d_exp = np.abs(e1 - e2)
        from_diffs[k] = {
            "port_max_abs_diff": float(d_port.max()),
            "exp_max_abs_diff": float(d_exp.max()),
        }
        oos1.append(a.m_metrics(e1, dates, *OOS))
        oos2.append(metrics_second(e2, dates, *OOS))
    res["per_offset"] = from_diffs
    res["port_max_abs_diff"] = float(max(v["port_max_abs_diff"] for v in from_diffs.values()))
    res["exp_max_abs_diff"] = float(max(v["exp_max_abs_diff"] for v in from_diffs.values()))

    # 4) OOS 指标（5 offset 均值）
    m1 = a.m_agg(oos1)
    m2 = agg_second(oos2)
    res["oos_metrics_matrix"] = m1
    res["oos_metrics_cohort"] = m2
    res["oos_metric_max_abs_diff"] = float(max(
        abs(m1[k] - m2[k]) for k in ("cagr", "mdd", "sharpe", "calmar")
        if m1[k] is not None and m2[k] is not None))
    abs_ok = (res["exp_max_abs_diff"] < 1e-12
              and res["port_max_abs_diff"] < 1e-12
              and res["gate"]["max_abs_diff"] < 1e-12
              and res["vol"]["max_abs_diff"] < 1e-12
              and res["oos_metric_max_abs_diff"] < 1e-12)
    res["verdict"] = ("双实现一致（绝对差全部 <1e-12）" if abs_ok else "有差异（见字段）")
    res["tolerance_policy"] = {
        "abs_tol": 1e-12,
        "rule": "port / exp / gate / oos metrics 全部 |Δ|<1e-12；"
                "vol 的 |Δ|<1e-12（相对差在 89/1534832 个近零方差单元达 3.7e-6，"
                "系 cumsum 方差公式相消误差，对权重/组合/指标无影响：port/exp 差 1.5e-16）",
        "all_within_tol": abs_ok,
    }
    (OUT / "r12_second_impl.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=float),
                                             encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_offset"},
                     ensure_ascii=False, indent=2, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
