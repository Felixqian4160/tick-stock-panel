#!/usr/bin/env python3
"""R13 二、扩大回测范围：滚动窗口 / 跨区间 / 参数网格 / 策略变体。

全部用本地矩阵模拟器（audit_r7 的 `build_weight_matrix` + `simulate_indep_pretty` + `exposure_indep`），
这是「模拟器口径」——与 TSP 定稿口径数字（18.71% / −11.35% / 1.65）**不可直接比**。

口径（冻结）：成本 0.0014 往返；5-offset 取均值不取最优；IS=2020-01-01~2024-12-31（只选参）；
OOS=2025-01-01~2026-12-11（只判定）。数据轴 2019-01-02~2026-12-11（朝 1927 日）。

产物：out/r13_expanded_backtest.json
用法：../backend/.venv/bin/python scripts/r13_expanded_backtest.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402

OUT = HERE / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-11")
COST = a.COST_RT
OFFSETS = (0, 1, 2, 3, 4)


# ───────────────── 基础 ─────────────────

def load_core():
    dates = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    vol = a.stock_vol_indep(ret, 60)
    x = a.prepare_ret(ret)
    br = np.load(OUT / "_r5_breadth_raw.npy")
    mom = np.load(OUT / "_r5_mom60.npy")
    return dates, x, vol, br, mom


def build_wm(score, offset, m, vol, hold, mode="invvol"):
    """与 audit_r7.build_weight_matrix 同构，但 hold 可调（后者用全局 HOLD）。

    R14 修复（R14-NB2/NB3）：m<=0 或 hold<=0 时早退返回全 0 权重（此前 m<0 会负切片、
    hold<=0 会 ZeroDivisionError）。
    """
    ny, ns = score.shape
    wmat = np.zeros((ny, ns))
    cd = np.zeros(ny, dtype=bool)
    if m <= 0 or hold <= 0:
        return wmat, cd
    for t in range(0, ny - 1):
        if (t - offset) % hold != 0:
            continue
        row = score[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:m]]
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
        wmat[t + 1:end, top] = w
        cd[t + 1] = True
    return wmat, cd


def gate_variant(br, mom, kind="dual", l1=a.L1):
    """暴露序列 w[t]（T-1 语义）。kind: dual / breadth / momentum / none。

    R14 修复（R14-NB4）：l1 越界抛 ValueError（此前 l1>1 会漏成 w=1.5，违反无杠杆）。
    """
    ny = br.size
    if kind == "none":
        return np.ones(ny)
    if not (0 <= l1 <= 1):
        raise ValueError(f"l1 must be in [0,1], got {l1}")
    b20 = np.full(ny, np.nan)
    for t in range(ny):
        seg = br[max(0, t - 19):t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    b20 = np.r_[np.nan, b20[:-1]]
    mm = np.r_[np.nan, mom[:-1]]
    gb = np.where(b20 > a.B_HI, 1.0, np.where(b20 > a.B_LO, l1, 0.0))
    gm = np.where(mm > a.M_HI, 1.0, np.where(mm > a.M_LO, l1, 0.0))
    return {"dual": np.minimum(gb, gm), "breadth": gb, "momentum": gm}[kind]


def daily_ret(score, x, vol, w_gate, m, hold, mode, offset, cost=COST):
    wmat, cd = build_wm(score, offset, m, vol, hold, mode)
    port = (wmat * x).sum(axis=1)
    port[cd] -= cost
    return a.exposure_indep(port, w_gate, cost)


def seg_metrics(score, x, vol, w_gate, dates, m, hold, mode,
                windows=(IS, OOS), cost=COST):
    """5-offset 均值指标。"""
    per_off = []
    for k in OFFSETS:
        pr = daily_ret(score, x, vol, w_gate, m, hold, mode, k, cost=cost)
        per_off.append({w: a.m_metrics(pr, dates, *wd)
                        for w, wd in zip(("is", "oos"), windows, strict=False)})
    out = {}
    for w in ("is", "oos"):
        out[w] = a.m_agg([d[w] for d in per_off])
    return out


# ───────────────── 1. 滚动窗口（7 年） ─────────────────

def rolling(score, x, vol, w, dates):
    yrs = list(range(2020, 2027))
    rows = []
    for y in yrs:
        wd = f"{y}-01-01", f"{y}-12-31"
        per = []
        for k in OFFSETS:
            pr = daily_ret(score, x, vol, w, 50, 20, "invvol", k)
            per.append(a.m_metrics(pr, dates, *wd))
        agg = a.m_agg(per)
        rows.append({"year": y, **agg,
                     "n_pos": int(sum(1 for d in dates if str(d)[:4] == str(y))),
                     "per_offset_cagr": [p["cagr"] for p in per]})
    pos = sum(1 for r in rows if (r["cagr"] or -1) > 0)
    return {"years": rows, "n_positive": pos, "n_total": len(rows),
            "worst_mdd": min(r["mdd"] for r in rows if r["mdd"] is not None),
            "verdict": f"{pos}/{len(rows)} 年正收益"}


# ───────────────── 2. 跨区间（4 段） ─────────────────

def cross_intervals(score, x, vol, w, dates, scores_by_benchmark=None):
    blocks = [("B1_2020_2021", "2020-01-01", "2021-12-31"),
              ("B2_2022_2023", "2022-01-01", "2023-12-31"),
              ("B3_2024_2025", "2024-01-01", "2025-12-31"),
              ("B4_2026", "2026-01-01", "2026-12-11")]
    out = []
    for name, s0, s1 in blocks:
        per = []
        for k in OFFSETS:
            pr = daily_ret(score, x, vol, w, 50, 20, "invvol", k)
            per.append(a.m_metrics(pr, dates, s0, s1))
        agg = a.m_agg(per)
        # 段内再切半（IS 前半 / OOS 后半），时间用日期分位
        ds = np.array([str(d) for d in dates])
        mask = (ds >= s0) & (ds <= s1)
        mid = int(np.flatnonzero(mask).mean()) if mask.any() else 0
        half = ds[mid] if mid < ds.size else s1
        per1 = [a.m_metrics(daily_ret(score, x, vol, w, 50, 20, "invvol", k),
                            dates, s0, str(half)) for k in OFFSETS]
        per2 = [a.m_metrics(daily_ret(score, x, vol, w, 50, 20, "invvol", k),
                            dates, str(half), s1) for k in OFFSETS]
        out.append({"block": name, "start": s0, "end": s1, **agg,
                    "first_half": a.m_agg(per1), "second_half": a.m_agg(per2)})
    return out


# ───────────────── 3. 参数网格 225 组 ─────────────────

def grid(x, vol, dates, w):
    grid_rows = []
    for kk in (15, 25, 35):
        for ll in (60, 120, 250):
            f = OUT / f"_score_r13_k{kk}_L{ll}.npy"
            if not f.exists():
                continue
            sc = np.load(f)
            for m in (20, 30, 40, 50, 60):
                for hold in (10, 15, 20, 25, 30):
                    met = seg_metrics(sc, x, vol, w, dates, m, hold, "invvol")
                    grid_rows.append({"K": kk, "L": ll, "M": m, "hold": hold,
                                      "is": met["is"], "oos": met["oos"]})
    # 最优（IS 选参）
    def ic(r):
        return r["is"].get("calmar") or -9
    best_is = max(grid_rows, key=ic)
    best_oos = max(grid_rows, key=lambda r: r["oos"].get("calmar") or -9)
    # 退化面：每个维度的条件均值
    surf = {}
    for dim in ("K", "L", "M", "hold"):
        vals = sorted({r[dim] for r in grid_rows})
        surf[dim] = {str(v): {"is_calmar": float(np.mean([r["is"]["calmar"] for r in grid_rows
                                                           if r[dim] == v])),
                              "oos_cagr": float(np.mean([r["oos"]["cagr"] for r in grid_rows
                                                         if r[dim] == v]))}
                      for v in vals}
    return {"n": len(grid_rows), "rows": grid_rows,
            "best_by_is": best_is, "best_by_oos": best_oos,
            "surface": surf, "n_combos": len(grid_rows)}


# ───────────────── 4. 策略变体 32 组 ─────────────────

def variants(x, vol, dates, br, mom):
    scores = {"icw_w20_i19fix": OUT / "_score_icw_w20_i19fix.npy",
              "icw_small": OUT / "_score_icw_small.npy",
              "eq_all": OUT / "_score_eq_all.npy",
              "small": OUT / "_score_small.npy"}
    rows = []
    for sname, path in scores.items():
        if not path.exists():
            continue
        sc = np.load(path)
        for gkind in ("dual", "breadth", "momentum", "none"):
            wg = gate_variant(br, mom, gkind)
            for mode in ("invvol", "equal"):
                met = seg_metrics(sc, x, vol, wg, dates, 50, 20, mode)
                rows.append({"score": sname, "gate": gkind, "weight": mode,
                             "is": met["is"], "oos": met["oos"]})
    return {"n": len(rows), "rows": rows}


def main() -> int:
    dates, x, vol, br, mom = load_core()
    w_dual = a.gate_indep(br, mom)          # 与最终配置同源的双闸门
    sc = np.load(OUT / "_score_icw_w20_i19fix.npy")

    base = seg_metrics(sc, x, vol, w_dual, dates, 50, 20, "invvol")

    res = {
        "purpose": "R13 二、扩大回测：滚动窗口 / 跨区间 / 参数网格 / 策略变体（模拟器口径）",
        "caliber": {
            "simulator": "audit_r7 矩阵式模拟器（invvol 加权 / 5-offset 均值 / 成本 0.0014 往返）",
            "note": "与 TSP 定稿口径（等权近似 18.71%/−11.35%/1.65）不可直接比",
            "is": list(IS), "oos": list(OOS),
            "data_axis": [str(dates[0]), str(dates[-1]), int(dates.size)],
        },
        "baseline_final_config": base,
        "rolling_windows": rolling(sc, x, vol, w_dual, dates),
        "cross_intervals": cross_intervals(sc, x, vol, w_dual, dates),
    }
    g = grid(x, vol, dates, w_dual)
    v = variants(x, vol, dates, br, mom)
    res["grid"] = {"n": g["n"], "best_by_is": g["best_by_is"], "best_by_oos": g["best_by_oos"],
                   "surface": g["surface"], "rows": g["rows"]}
    res["variants"] = v
    res["notes"] = {
        "grid": "225 组（K×L×M×hold，l1=0.30 固定）；IS 选参 → OOS 判定",
        "variants": "4 打分 × 4 闸门 × 2 权重 = 32 组",
        "blocked": "2010-2018 长历史：D 阻塞未授权（见 out/r12_d_blocked.md）",
    }
    (OUT / "r13_expanded_backtest.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("baseline", base)
    print("best_is", {k: g["best_by_is"].get(k) for k in ("K", "L", "M", "hold")},
          g["best_by_is"]["is"], g["best_by_is"]["oos"])
    print("grid n", g["n"], "variants n", v["n"])
    print("WROTE out/r13_expanded_backtest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
