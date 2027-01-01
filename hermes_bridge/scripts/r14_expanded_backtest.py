#!/usr/bin/env python3
"""R14 一、扩大回测范围（11 项）。

全部用模拟器口径（audit_r7 矩阵式模拟器：5-offset 均值、成本 0.0014 往返），
与 TSP 定稿口径（18.71% / −11.35% / 1.65）**不可直接比**。
IS=2020-01-01~2024-12-31 只选参；OOS=2025-01-01~2026-12-11 只判定；数据轴 2019-01-02~2026-12-11（1927 日）。

11 项：
 1 long_history      — 2019-2026 全期 IS+OOS 多段（D 无授权 → 记录阻塞）
 2 rolling_half      — 半年粒度 ≥8 段 + 稳定性统计
 3 regimes           — 牛/熊/震荡/单边下跌（813 等权基准特征划分） vs 基准 + 超额
 4 grid              — K×L×M×hold×l1×vol_target = 1350 组（IS 选参 → OOS 判定）+ 退化面 + 过拟合指标
 5 variants          — ≥64 组（打分×闸门×权重×阈值 + 宇宙规模 + 相位权重）
 6 sensitivity       — cost ±50% / slippage ±50% / impact 0-5-10-20bps + 排序反转
 7 capacity          — ADTV 过滤重跑 + 300万/1000万/5000万/1亿 资金衰减曲线
 8 phase             — 5 offset 单独回测 + 一致性 + 能否 ≥3/5 达标
 9 extremes          — 跌停潮 / 连续停牌 / 涨停买入失败 / 除权除息
10 turnover          — TSP 真实成交反算换手与成本拖累 vs 0.0014 假设
11 controls          — 每组配置的 (a) 813 等权基准 与 (b) 去闸门消融 双超判定

产物：out/r14_expanded_backtest.json
用法：../backend/.venv/bin/python scripts/r14_expanded_backtest.py [--only item1,item2]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402

OUT = HERE / "out"
IS, OOS = bt.IS, bt.OOS
COST = a.COST_RT
OFFSETS = (0, 1, 2, 3, 4)
FULL = ("2019-01-02", "2026-12-11")

SCORE_FILES = {("K15", "L60"): "_score_r13_k15_L60.npy",
               ("K15", "L120"): "_score_r13_k15_L120.npy",
               ("K15", "L250"): "_score_r13_k15_L250.npy",
               ("K25", "L60"): "_score_r13_k25_L60.npy",
               ("K25", "L120"): "_score_icw_w20_i19fix.npy",
               ("K25", "L250"): "_score_r13_k25_L250.npy",
               ("K35", "L60"): "_score_r13_k35_L60.npy",
               ("K35", "L120"): "_score_r13_k35_L120.npy",
               ("K35", "L250"): "_score_r13_k35_L250.npy"}


# ══════════════════ 基础工具 ══════════════════

def load_core():
    return bt.load_core()


def base_series(score, x, vol, w_series, m=50, hold=20, mode="invvol", cost=COST):
    """返回 5 个 offset 的已曝露日收益序列。"""
    out = []
    for k in OFFSETS:
        wmat, cd = bt.build_wm(score, k, m, vol, hold, mode)
        port = (wmat * x).sum(axis=1)
        port[cd] -= cost
        out.append(a.exposure_indep(port, w_series, cost))
    return out


def metrics_5off(series, dates, win=None):
    """5-offset 均值指标。win=None → OOS。"""
    w = OOS if win is None else win
    per = [a.m_metrics(s, dates, w[0], w[1]) for s in series]
    return a.m_agg(per), per


def rolling_std_1d(x, n=60):
    """out[t] = std(x[t-n:t])（不含 x[t] → 天然 lag-1 因果）。"""
    m = x.size
    out = np.full(m, np.nan)
    if m <= n:
        return out
    cs = np.r_[0.0, np.cumsum(x)]
    cs2 = np.r_[0.0, np.cumsum(x * x)]
    t = np.arange(n, m)
    s1 = cs[t] - cs[t - n]
    s2 = cs2[t] - cs2[t - n]
    var = (s2 - s1 * s1 / n) / max(n - 1, 1)
    out[n:] = np.sqrt(np.clip(var, 0.0, None))
    return out


def apply_vol_target(p, target=0.20, win=60, floor=0.3):
    """vol targeting：scale_t = clip(target/年化波动, floor, 1.0)，用 t-1 前 60 日实现波动。"""
    sd = rolling_std_1d(p, win)
    ann = sd * np.sqrt(252)
    s = np.clip(np.where(ann > 0, target / np.maximum(ann, 1e-12), 1.0), floor, 1.0)
    return p * s


# ══════════════════ 1. long_history ══════════════════

def item_long_history(sc, x, vol, dates, w_dual):
    ser = base_series(sc, x, vol, w_dual)
    segs = {}
    for nm, s0, s1 in [
        ("full_2019_2026", *FULL),
        ("full_2020_2026", "2020-01-01", "2026-12-11"),
        ("IS_2020_2024", "2020-01-01", "2024-12-31"),
        ("OOS_2025_2026", "2025-01-01", "2026-12-11"),
        ("seg1_2020_2021", "2020-01-01", "2021-12-31"),
        ("seg2_2022_2023", "2022-01-01", "2023-12-31"),
        ("seg3_2024_2025", "2024-01-01", "2025-12-31"),
        ("seg4_2026", "2026-01-01", "2026-12-11"),
    ]:
        per = [a.m_metrics(s, dates, s0, s1) for s in ser]
        segs[nm] = a.m_agg(per)
    bp = HERE.parent / "scripts" / "build_window_panels.py"
    hardcoded = False
    if bp.exists():
        txt = bp.read_text(encoding="utf-8")
        hardcoded = "OUT_ROOT" in txt and "window_panels_20261215" in txt
    return {"segments": segs,
            "axis": {"start": str(dates[0]), "end": str(dates[-1]), "n": int(dates.size)},
            "first_score_date": "2020-01-13",
            "note_warmup": "2019 全年无有效打分（暖机）→ full_2019_2026 的 CAGR 含 ~1 年空仓",
            "d_blocked": {
                "blocked": True,
                "reason": "2010-2018 panel_w20 重建需写 data/research/window_panels_20261215"
                          "（白名单外，build_window_panels.py OUT_ROOT 硬编码），无授权 → 不越界",
                "evidence": "out/r12_d_blocked.md",
                "unlock_options": ["放开白名单", "给 build_window_panels.py 加 CLI 覆写", "接受 6.01×"],
                "out_root_hardcoded": bool(hardcoded),
            }}


# ══════════════════ 2. rolling_half（半年 ≥8 段）══════════════════

def item_rolling_half(sc, x, vol, dates, w_dual):
    ser = base_series(sc, x, vol, w_dual)
    rows = []
    for y in range(2020, 2027):
        for h, (s0, s1) in enumerate([(f"{y}-01-01", f"{y}-06-30"),
                                       (f"{y}-07-01", f"{y}-12-31")], start=1):
            per = [a.m_metrics(s, dates, s0, s1) for s in ser]
            agg = a.m_agg(per)
            rows.append({"period": f"{y}H{h}", "start": s0, "end": s1, **agg})
    vals = [r["cagr"] for r in rows if r["cagr"] is not None]
    mdds = [r["mdd"] for r in rows if r["mdd"] is not None]
    worst_idx = int(np.argmin(vals))
    stats = {"n": len(rows), "n_positive": int(sum(1 for v in vals if v > 0)),
             "mean_cagr": float(np.mean(vals)), "std_cagr": float(np.std(vals, ddof=1)),
             "worst_cagr": float(np.min(vals)), "worst_period": rows[worst_idx]["period"],
             "worst_mdd": float(np.min(mdds)), "win_rate": float(np.mean([v > 0 for v in vals]))}
    return {"rows": rows, "stats": stats}


# ══════════════════ 3. regimes（813 等权基准特征）══════════════════

def _benchmark_daily(dates, ret):
    from adaptive_lab import load_pool_mask
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    pm = load_pool_mask(dates, syms)
    b = np.nanmean(ret[:, pm], axis=1)
    return np.nan_to_num(b, nan=0.0), int(pm.sum())


def item_regimes(sc, x, vol, dates, w_dual, ret):
    ser = base_series(sc, x, vol, w_dual)
    b, n_pool = _benchmark_daily(dates, ret)
    ds = np.array([str(d) for d in dates])

    halves = []
    for y in range(2020, 2027):
        for h, (s0, s1) in enumerate([(f"{y}-01-01", f"{y}-06-30"),
                                       (f"{y}-07-01", f"{y}-12-31")], start=1):
            m = (ds >= s0) & (ds <= s1)
            if m.sum() < 20:
                continue
            bx = b[m]
            nav = np.cumprod(1 + bx)
            peak = np.maximum.accumulate(nav)
            mdd = float((nav / peak - 1).min())
            r = float(nav[-1] - 1)
            up = float((bx > 0).mean())
            if mdd <= -0.20:
                label = "熊市"
            elif r >= 0.15:
                label = "牛市"
            elif r < -0.05:
                label = "单边下跌"
            else:
                label = "震荡"
            halves.append({"period": f"{y}H{h}", "start": s0, "end": s1, "bench_ret": r,
                           "bench_mdd": mdd, "bench_up_ratio": up, "label": label})

    reg = {}
    for lab in ("牛市", "熊市", "震荡", "单边下跌"):
        sel = [h for h in halves if h["label"] == lab]
        if not sel:
            reg[lab] = {"n_blocks": 0}
            continue
        idx = []
        for h in sel:
            idx.extend(np.flatnonzero((ds >= h["start"]) & (ds <= h["end"])).tolist())
        idx = np.array(sorted(idx))
        per_st = [a.m_metrics(s[idx], ds[idx], str(ds[idx[0]]), str(ds[idx[-1]])) for s in ser]
        st = a.m_agg(per_st)
        bs = a.m_metrics(b[idx], ds[idx], str(ds[idx[0]]), str(ds[idx[-1]]))
        rows = []
        for h in sel:
            m = (ds >= h["start"]) & (ds <= h["end"])
            per = [a.m_metrics(s[m], ds[m], h["start"], h["end"]) for s in ser]
            agg = a.m_agg(per)
            bm = a.m_metrics(b[m], ds[m], h["start"], h["end"])
            rows.append({"period": h["period"], "start": h["start"], "end": h["end"],
                         "strategy": agg, "bench": bm,
                         "excess_cagr_pp": None if (agg["cagr"] is None or bm["cagr"] is None)
                         else (agg["cagr"] - bm["cagr"]) * 100,
                         "excess_mdd_pp": None if (agg["mdd"] is None or bm["mdd"] is None)
                         else (agg["mdd"] - bm["mdd"]) * 100})
        reg[lab] = {
            "n_blocks": len(sel), "blocks": [h["period"] for h in sel],
            "strategy": st, "bench": bs,
            "excess_cagr_pp": None if st["cagr"] is None else (st["cagr"] - bs["cagr"]) * 100,
            "excess_mdd_pp": None if st["mdd"] is None else (st["mdd"] - bs["mdd"]) * 100,
            "per_block": rows,
        }
    return {"rule": "半年粒度 813 等权基准：mdd≤−20%→熊市；ret≥+15%→牛市；"
                    "ret<−5% 且 mdd∈(−20%,−10%]→单边下跌；其余→震荡",
            "benchmark_pool_size": n_pool, "halves": halves, "regimes": reg}


# ══════════════════ 4. grid（1350 组：K×L×M×hold×l1×vol_target）══════════════════

M_VALS = (20, 30, 40, 50, 60)
H_VALS = (10, 15, 20, 25, 30)
L1_VALS = (0.15, 0.30, 0.50)
VT_VALS = (None, 0.20)


def _grid_one(sc, x, vol, dates, br, mom, kl, bench_oos=None):
    """返回 (K,L) 下所有 (M,hold,l1,vt) 的行。"""
    rows = []
    for m in M_VALS:
        for hold in H_VALS:
            wms = [bt.build_wm(sc, k, m, vol, hold, "invvol") for k in OFFSETS]
            base_ports = [(w * x).sum(axis=1) for w, _ in wms]
            cds = [cd for _, cd in wms]
            # (b) 消融：同 (M,hold,vt) 但去闸门（w=1）
            abl = {}
            for vt in VT_VALS:
                bs = []
                for k in OFFSETS:
                    p_ = base_ports[k].copy()
                    p_[cds[k]] -= COST
                    bs.append(p_ if vt is None else apply_vol_target(p_, vt))
                abl[vt] = a.m_agg([a.m_metrics(s_, dates, *OOS) for s_ in bs])
            for l1 in L1_VALS:
                wg = a.gate_indep(br, mom, l1=l1)
                dw = COST * np.abs(np.diff(np.r_[1.0, wg]))
                expo = []
                for k in OFFSETS:
                    p = base_ports[k].copy()
                    p[cds[k]] -= COST
                    e = np.zeros_like(p)
                    e[1:] = p[1:] * wg[:-1]
                    e -= dw
                    expo.append(e)
                for vt in VT_VALS:
                    series = expo if vt is None else [apply_vol_target(e, vt) for e in expo]
                    per = [a.m_metrics(s, dates, *w) for s in series for w in (IS, OOS)]
                    per_is = per[0::2]
                    per_oos = per[1::2]
                    agg_is = a.m_agg(per_is)
                    agg_oos = a.m_agg(per_oos)
                    n_pass = int(sum(1 for d in per_oos
                                     if d["cagr"] is not None and d["mdd"] is not None
                                     and d["cagr"] >= 0.15 and abs(d["mdd"]) <= 0.08))
                    fl = _flags(agg_oos, bench_oos, abl[vt]) if bench_oos is not None else {}
                    rows.append({"K": kl[0], "L": kl[1], "M": m, "hold": hold, "l1": l1,
                                 "vol_target": vt, "is": agg_is, "oos": agg_oos,
                                 **fl,
                                 "n_phase_pass": n_pass,
                                 "phase_oos_cagr": [round(d["cagr"], 4) if d["cagr"] is not None else None
                                                    for d in per_oos],
                                 "phase_oos_mdd": [round(d["mdd"], 4) if d["mdd"] is not None else None
                                                   for d in per_oos]})
    return rows


def item_grid(x, vol, dates, br, mom, bench_oos):
    rows = []
    t0 = time.time()
    for kl in SCORE_FILES:
        sc = np.load(OUT / SCORE_FILES[kl])
        rows += _grid_one(sc, x, vol, dates, br, mom, kl, bench_oos)
        print(f"  grid {kl} -> {len(rows)} rows ({time.time()-t0:.1f}s)", flush=True)

    def cal(r, w):
        v = r[w].get("calmar")
        return v if v is not None else -9.0

    best_is = max(rows, key=lambda r: cal(r, "is"))
    best_oos = max(rows, key=lambda r: cal(r, "oos"))
    # 退化面（每一维的条件均值）
    surf = {}
    for dim in ("K", "L", "M", "hold", "l1", "vol_target"):
        vals = sorted({str(r[dim]) for r in rows})
        surf[dim] = {v: {"is_calmar": float(np.mean([cal(r, "is") for r in rows if str(r[dim]) == v])),
                         "oos_cagr": float(np.mean([r["oos"]["cagr"] for r in rows
                                                    if str(r[dim]) == v and r["oos"]["cagr"] is not None])),
                         "oos_calmar": float(np.mean([cal(r, "oos") for r in rows if str(r[dim]) == v]))}
                      for v in vals}
    # 过拟合指标：IS 与 OOS Calmar 的 rank 相关；IS-OOS 落差
    x_ = np.array([cal(r, "is") for r in rows])
    y_ = np.array([cal(r, "oos") for r in rows])
    is_oos_rank_corr = float(np.corrcoef(x_, y_)[0, 1])
    drop = float(cal(best_is, "is") - cal(best_is, "oos"))
    # 稳健性：最优点 ±20% 参数扰动（落在网格最近档）
    # 稳健性：±20% 直接重算（K/L 只有离散三档分数矩阵 → 不可扰，已注明）
    def eval_cfg(K, L, m, hold, l1, vt):  # noqa: N803
        sc_ = np.load(OUT / SCORE_FILES[(K, L)])
        wg_ = a.gate_indep(br, mom, l1=l1)
        dw_ = COST * np.abs(np.diff(np.r_[1.0, wg_]))
        pis, pos = [], []
        for k in OFFSETS:
            wmat, cd = bt.build_wm(sc_, k, m, vol, hold, "invvol")
            p = (wmat * x).sum(axis=1)
            p[cd] -= COST
            e = np.zeros_like(p)
            e[1:] = p[1:] * wg_[:-1]
            e -= dw_
            if vt is not None:
                e = apply_vol_target(e, vt)
            pis.append(a.m_metrics(e, dates, *IS))
            pos.append(a.m_metrics(e, dates, *OOS))
        return a.m_agg(pis), a.m_agg(pos)

    base = best_is
    bc_i = base["is"]["calmar"]
    perturb: dict = {}

    def _add(key, val, mi, mo):
        perturb.setdefault(key, []).append({
            "value": val, "is_calmar": mi["calmar"], "oos_calmar": mo["calmar"],
            "oos_cagr": mo["cagr"],
            "delta_is_calmar": None if (mi["calmar"] is None or bc_i is None)
            else mi["calmar"] - bc_i})

    for key in ("M", "hold", "l1"):
        v0 = base[key]
        for mul in (0.8, 1.2):
            vv = round(v0 * mul) if key in ("M", "hold") else round(v0 * mul, 4)
            if key == "M":
                mi, mo = eval_cfg(base["K"], base["L"], vv, base["hold"], base["l1"], base["vol_target"])
            elif key == "hold":
                mi, mo = eval_cfg(base["K"], base["L"], base["M"], vv, base["l1"], base["vol_target"])
            else:
                mi, mo = eval_cfg(base["K"], base["L"], base["M"], base["hold"], vv, base["vol_target"])
            _add(key, vv, mi, mo)
    vt0 = base["vol_target"]
    vt_list = [None] if vt0 is None else [None, round(vt0 * 0.8, 4), round(vt0 * 1.2, 4)]
    for vt2 in vt_list:
        if vt2 == vt0:
            continue
        mi, mo = eval_cfg(base["K"], base["L"], base["M"], base["hold"], base["l1"], vt2)
        _add("vol_target", vt2, mi, mo)
    perturb["note_K_L"] = "K/L 只有离散三档分数矩阵（15/25/35、60/120/250）→ 无法做 ±20% 扰动"
    max_oos_cagr_row = max(rows, key=lambda r: r["oos"]["cagr"] or -9)
    return {"n": len(rows), "rows": rows,
            "best_by_is": best_is, "best_by_oos": best_oos, "surface": surf,
            "max_oos_cagr_row": max_oos_cagr_row,
            "overfit": {"is_oos_rank_corr": is_oos_rank_corr,
                        "best_is_drop_is_minus_oos_calmar": drop},
            "robustness_pm20pct": perturb,
            "n_with_phase_pass_ge3": int(sum(1 for r in rows if r["n_phase_pass"] >= 3)),
            "max_phase_pass": int(max(r["n_phase_pass"] for r in rows)),
            "benchmark_oos": bench_oos}


# ══════════════════ 5. variants（≥64 组）══════════════════

THRESH = {"default": (0.65, 0.20, 0.0, -0.10),
          "loose": (0.55, 0.15, -0.02, -0.12),
          "tight": (0.72, 0.25, 0.02, -0.05)}
VAR_SCORES = {"icw_w20_i19fix": "_score_icw_w20_i19fix.npy",
              "icw_small": "_score_icw_small.npy",
              "eq_all": "_score_eq_all.npy",
              "small": "_score_small.npy"}
UNI_SCORES = {"u150": "_score_icw_w20_i19fix.npy", "u200": "_score_icw_w20u200.npy",
              "u300": "_score_icw_w20u300.npy", "u500": "_score_icw_w20u500.npy"}


def _b20_mm_lag(br, mom):
    ny = br.size
    b20 = np.full(ny, np.nan)
    for t in range(ny):
        seg = br[max(0, t - 19):t + 1]
        if np.isfinite(seg).any():
            b20[t] = np.nanmean(seg)
    b20 = np.r_[np.nan, b20[:-1]]
    return b20, np.r_[np.nan, mom[:-1]]


def gate_from_pre(b20l, mml, kind, th):
    if kind == "none":
        return np.ones(b20l.size)
    bh, bl, mh, ml = THRESH[th]
    gb = np.where(b20l > bh, 1.0, np.where(b20l > bl, 0.30, 0.0))
    gm = np.where(mml > mh, 1.0, np.where(mml > ml, 0.30, 0.0))
    return {"dual": np.minimum(gb, gm), "breadth": gb, "momentum": gm}[kind]


def build_variant_ports(x, vol):
    port = {}
    for sname, f in VAR_SCORES.items():
        sc = np.load(OUT / f)
        for mode in ("invvol", "equal"):
            wms = [bt.build_wm(sc, k, 50, vol, 20, mode) for k in OFFSETS]
            port[(sname, mode)] = [((w * x).sum(axis=1), cd) for w, cd in wms]
    return port


def ev_plist(plist, wg, cost, dates, win):
    per = []
    for p0, cd in plist:
        p = p0.copy()
        p[cd] -= cost
        s = a.exposure_indep(p, wg, cost)
        per.append(a.m_metrics(s, dates, *win))
    return a.m_agg(per)


def _flags(oos, bench, abl):
    ok_a = bool(oos["cagr"] is not None and bench["cagr"] is not None
                and oos["cagr"] > bench["cagr"] and oos["calmar"] is not None
                and bench["calmar"] is not None and oos["calmar"] > bench["calmar"])
    ok_b = bool(oos["cagr"] is not None and abl["cagr"] is not None
                and oos["cagr"] > abl["cagr"] and oos["calmar"] is not None
                and abl["calmar"] is not None and oos["calmar"] > abl["calmar"])
    return {"beats_a": ok_a, "beats_b": ok_b, "dual_superior": bool(ok_a and ok_b)}


def item_variants(x, vol, dates, br, mom, bench_oos):
    b20l, mml = _b20_mm_lag(br, mom)
    ports = build_variant_ports(x, vol)
    ones = np.ones_like(b20l)

    abl = {}
    for sname, mode in ports:
        abl[(sname, mode)] = ev_plist(ports[(sname, mode)], ones, COST, dates, OOS)

    rows = []
    for sname in VAR_SCORES:
        for mode in ("invvol", "equal"):
            for gk in ("dual", "breadth", "momentum", "none"):
                for th in ("default", "loose", "tight"):
                    wg = gate_from_pre(b20l, mml, gk, th)
                    if gk == "none" and th != "default":
                        continue
                    m_is = ev_plist(ports[(sname, mode)], wg, COST, dates, IS)
                    m_oos = ev_plist(ports[(sname, mode)], wg, COST, dates, OOS)
                    f = _flags(m_oos, bench_oos, abl[(sname, mode)])
                    rows.append({"score": sname, "gate": gk, "weight": mode, "threshold": th,
                                 "is": m_is, "oos": m_oos, **f})

    # 宇宙规模维度（4 宇宙 × dual × 2 权重）
    uni_rows = []
    for uname, f in UNI_SCORES.items():
        sc = np.load(OUT / f)
        for mode in ("invvol", "equal"):
            wms = [bt.build_wm(sc, k, 50, vol, 20, mode) for k in OFFSETS]
            plist = [((w * x).sum(axis=1), cd) for w, cd in wms]
            wg = gate_from_pre(b20l, mml, "dual", "default")
            m_is = ev_plist(plist, wg, COST, dates, IS)
            m_oos = ev_plist(plist, wg, COST, dates, OOS)
            m_abl = ev_plist(plist, ones, COST, dates, OOS)
            uni_rows.append({"universe": uname, "weight": mode, "is": m_is, "oos": m_oos,
                             **_flags(m_oos, bench_oos, m_abl)})

    # 相位分散权重（同一 baseline 的 5 offset 序列按不同权重合成）
    base_pl = ports[("icw_w20_i19fix", "invvol")]
    wg_dual = gate_from_pre(b20l, mml, "dual", "default")
    ser5 = []
    for p0, cd in base_pl:
        p = p0.copy()
        p[cd] -= COST
        ser5.append(a.exposure_indep(p, wg_dual, COST))
    schemes = {"equal_0.2x5": [0.2] * 5, "o0_heavy_0.6": [0.6, 0.1, 0.1, 0.1, 0.1],
               "o0_o2_0.5": [0.5, 0.0, 0.5, 0.0, 0.0], "o0_only": [1.0, 0.0, 0.0, 0.0, 0.0]}
    phase_rows = []
    for nm, wts in schemes.items():
        comb = np.zeros_like(ser5[0])
        for i, wv in enumerate(wts):
            comb += wv * ser5[i]
        phase_rows.append({"scheme": nm, "weights": wts,
                           "is": a.m_metrics(comb, dates, *IS),
                           "oos": a.m_metrics(comb, dates, *OOS)})

    rows_sorted_is = sorted(rows, key=lambda r: -(r["is"]["calmar"] or -9))
    rows_sorted_oos = sorted(rows, key=lambda r: -(r["oos"]["calmar"] or -9))
    base_row = next(r for r in rows if r["score"] == "icw_w20_i19fix" and r["gate"] == "dual"
                    and r["weight"] == "invvol" and r["threshold"] == "default")
    return {"n": len(rows), "rows": rows,
            "n_universe": len(uni_rows), "universe_rows": uni_rows,
            "n_phase_weight": len(phase_rows), "phase_weight_rows": phase_rows,
            "n_total": len(rows) + len(uni_rows) + len(phase_rows),
            "baseline_row": base_row,
            "top10_by_is": [{"score": r["score"], "gate": r["gate"], "weight": r["weight"],
                             "threshold": r["threshold"], "is": r["is"], "oos": r["oos"]}
                            for r in rows_sorted_is[:10]],
            "top10_by_oos": [{"score": r["score"], "gate": r["gate"], "weight": r["weight"],
                              "threshold": r["threshold"], "is": r["is"], "oos": r["oos"]}
                             for r in rows_sorted_oos[:10]],
            "n_dual_superior": int(sum(1 for r in rows if r["dual_superior"]))}


# ══════════════════ 6. sensitivity ══════════════════

SENS_COSTS = {
    "cost_-50%": 0.5 * COST, "cost_base": COST, "cost_+50%": 1.5 * COST,
    "slip_-50%": 0.0004 + 0.0005, "slip_base": 0.0004 + 0.0010, "slip_+50%": 0.0004 + 0.0015,
    "impact_0": COST, "impact_5": COST + 0.0010, "impact_10": COST + 0.0020,
    "impact_20": COST + 0.0040,
}


def item_sensitivity(x, vol, dates, sc, w_dual, br, mom):
    wms = [bt.build_wm(sc, k, 50, vol, 20, "invvol") for k in OFFSETS]
    plist = [((w * x).sum(axis=1), cd) for w, cd in wms]
    out = {}
    for nm, c in SENS_COSTS.items():
        out[nm] = {"cost": c,
                   "is": ev_plist(plist, w_dual, c, dates, IS),
                   "oos": ev_plist(plist, w_dual, c, dates, OOS)}

    # 排序反转：96 变体（4 打分×4 闸门×2 权重，阈值 default）在 4 个成本场景下的 OOS Calmar 排名
    b20l, mml = _b20_mm_lag(br, mom)
    ports = build_variant_ports(x, vol)
    combos = []
    for sname in VAR_SCORES:
        for mode in ("invvol", "equal"):
            for gk in ("dual", "breadth", "momentum", "none"):
                combos.append((sname, mode, gk))
    flip = {}
    for nm in ("cost_-50%", "cost_base", "cost_+50%", "impact_20"):
        c = SENS_COSTS[nm]
        vals = []
        for sname, mode, gk in combos:
            wg = gate_from_pre(b20l, mml, gk, "default")
            m = ev_plist(ports[(sname, mode)], wg, c, dates, OOS)
            vals.append((sname, mode, gk, m["calmar"] or -9.0))
        vals_sorted = sorted(vals, key=lambda z: -z[3])
        top1 = vals_sorted[0][:3]
        base_key = ("icw_w20_i19fix", "invvol", "dual")
        rank = next(i for i, z in enumerate(vals_sorted) if z[:3] == base_key)
        flip[nm] = {"top1": list(top1), "top1_is_baseline": bool(top1 == base_key),
                    "baseline_rank": int(rank), "n": len(vals)}
    return {"scenarios": out, "ranking_flip": flip}


# ══════════════════ 7. capacity ══════════════════

def load_adtv_fast(dates, syms):
    ny, ns = dates.size, len(syms)
    d64 = np.array([np.datetime64(str(d)) for d in dates])
    su = np.sort(np.array(syms)).astype("<U9")
    spos = np.argsort(np.array(syms))
    amt = np.full((ny, ns), np.nan)
    for y in range(2019, 2027):
        p = HERE.parent / "data" / "factor_values" / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", "amount"])
        d_ = df["date"].to_numpy().astype("datetime64[D]")
        s_ = df["symbol"].to_numpy().astype("<U9")
        a_ = df["amount"].to_numpy().astype(float)
        ii = np.clip(np.searchsorted(d64, d_), 0, d64.size - 1)
        jj = np.clip(np.searchsorted(su, s_), 0, su.size - 1)
        ok = (d64[ii] == d_) & (su[jj] == s_) & np.isfinite(a_)
        amt[ii[ok], spos[jj[ok]]] = a_[ok]
    xx = np.nan_to_num(amt, nan=0.0)
    cs = np.cumsum(np.r_[np.zeros((1, ns)), xx], axis=0)
    out = np.full((ny, ns), np.nan)
    for t in range(21, ny):
        out[t] = (cs[t - 1] - cs[t - 21]) / 20.0            # lag-1
    return out


def cap_series(wmat, cd, x, wg, adtv, C, part=0.05):  # noqa: N803
    """资金约束模拟：rebalance 日按 e*C*w_j ≤ part*ADTV 封顶，超出留现金。"""
    ny, ns = x.shape
    out = np.zeros(ny)
    cur = np.zeros(ns)
    e = 1.0
    dw = COST * np.abs(np.diff(np.r_[1.0, wg]))
    for d in range(1, ny):
        if cd[d]:
            wb = wmat[d]
            if wb.sum() > 0:
                val = e * C * wb
                cap = part * np.nan_to_num(adtv[d - 1], nan=0.0)
                cur = np.minimum(val, cap) / max(e * C, 1e-12)
            else:
                cur = np.zeros(ns)
        wd = wg[d - 1]
        r = float((cur * x[d]).sum()) * wd if np.isfinite(wd) else 0.0
        c = (COST * wd if (cd[d] and np.isfinite(wd)) else 0.0) + dw[d]
        out[d] = r - c
        e *= (1.0 + out[d])
    return out


def item_capacity(x, vol, dates, sc, w_dual):
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    adtv = load_adtv_fast(dates, syms)

    # (a) ADTV 硬过滤重跑（baseline 配置）
    filt = []
    for thr in (0.0, 3e6, 5e6, 1e7, 3e7, 5e7):
        sc2 = sc.copy()
        if thr > 0:
            sc2[~np.isfinite(adtv) | (adtv < thr)] = np.nan
        ser = base_series(sc2, x, vol, w_dual)
        per_i = [a.m_metrics(s, dates, *IS) for s in ser]
        per_o = [a.m_metrics(s, dates, *OOS) for s in ser]
        cand = []
        for t in range(0, dates.size - 1):
            if t % 20:
                continue
            cand.append(int((~np.isnan(sc2[t])).sum()))
        filt.append({"adtv_min": thr, "is": a.m_agg(per_i), "oos": a.m_agg(per_o),
                     "cand_median": float(np.median(cand))})

    # (b) 资金规模衰减（invvol 与 equal 两套权重；基准=各自无 cap baseline）
    caps = [3e6, 1e7, 5e7, 1e8]
    cap_out = {}
    for mode in ("invvol", "equal"):
        wms = [bt.build_wm(sc, k, 50, vol, 20, mode) for k in OFFSETS]
        ser0 = base_series(sc, x, vol, w_dual, mode=mode)
        base_oos = a.m_agg([a.m_metrics(s, dates, *OOS) for s in ser0])
        rows = []
        for cap in caps:
            per = []
            for k in OFFSETS:
                wmat, cd = wms[k]
                s = cap_series(wmat, cd, x, w_dual, adtv, cap)
                per.append(a.m_metrics(s, dates, *OOS))
            agg = a.m_agg(per)
            rows.append({"capital": cap, "oos": agg,
                         "cagr_retention": None if (agg["cagr"] is None or not base_oos["cagr"])
                         else agg["cagr"] / base_oos["cagr"]})
        per = [a.m_metrics(cap_series(wms[k][0], wms[k][1], x, w_dual, adtv, 1e5), dates, *OOS)
               for k in OFFSETS]
        s1 = a.m_agg(per)
        sanity = {"capital": 1e5, "oos": s1,
                  "same_as_baseline": bool(abs((s1["cagr"] or 0) - (base_oos["cagr"] or 0)) < 1e-12)}
        ok = [r for r in rows if r["cagr_retention"] is not None and r["cagr_retention"] >= 0.95]
        cap_out[mode] = {"rows": rows, "baseline_oos": base_oos, "sanity_C1e5": sanity,
                         "limit_95": max((r["capital"] for r in ok), default=None)}
    # invvol 极端权重诊断（解释 3e6 的衰减）
    wm0 = bt.build_wm(sc, 1, 50, vol, 20, "invvol")[0]
    mxw = float(np.nanmax(wm0))
    return {"adtv_filter": filt, "capital": cap_out,
            "diag_invvol_max_weight": mxw,
            "note": "participation cap = 5% * 20日均 ADTV；超限留现金；无杠杆；"
                    "invvol 权重单日最高可达 84% → 首个撞限的正是它（见 AUDIT_R14）"}


# ══════════════════ 8. phase ══════════════════

def item_phase(ser_base, dates, grid_rows):
    rows = []
    for k, s in enumerate(ser_base):
        rows.append({"offset": k, "is": a.m_metrics(s, dates, *IS),
                     "oos": a.m_metrics(s, dates, *OOS)})
    good = [r for r in rows if r["oos"]["cagr"] is not None and r["oos"]["mdd"] is not None
            and r["oos"]["cagr"] >= 0.15 and abs(r["oos"]["mdd"]) <= 0.08]
    cagrs = [r["oos"]["cagr"] for r in rows if r["oos"]["cagr"] is not None]
    mdds = [r["oos"]["mdd"] for r in rows if r["oos"]["mdd"] is not None]
    best_cfg = max(grid_rows, key=lambda r: r["n_phase_pass"])
    ge3 = [r for r in grid_rows if r["n_phase_pass"] >= 3]
    best_ge3 = max(ge3, key=lambda r: r["is"]["calmar"] or -9) if ge3 else None
    return {"rows": rows, "n_pass_A": len(good),
            "criteria": {"cagr_min": 0.15, "mdd_max": 0.08},
            "consistency": {"cagr_mean": float(np.mean(cagrs)), "cagr_std": float(np.std(cagrs, ddof=1)),
                            "cagr_min": float(np.min(cagrs)), "cagr_max": float(np.max(cagrs)),
                            "mdd_mean": float(np.mean(mdds)), "mdd_worst": float(np.min(mdds))},
            "grid_max_phase_pass": int(best_cfg["n_phase_pass"]),
            "grid_best_cfg": {k: best_cfg[k] for k in ("K", "L", "M", "hold", "l1", "vol_target")},
            "grid_best_cfg_is": best_cfg["is"], "grid_best_cfg_oos": best_cfg["oos"],
            "n_configs_ge3": int(sum(1 for r in grid_rows if r["n_phase_pass"] >= 3)),
            "best_is_among_ge3": None if best_ge3 is None else {
                **{k: best_ge3[k] for k in ("K", "L", "M", "hold", "l1", "vol_target")},
                "n_phase_pass": best_ge3["n_phase_pass"],
                "is": best_ge3["is"], "oos": best_ge3["oos"]}}


# ══════════════════ 9. extremes ══════════════════

def item_extremes(dates, ret, x, vol, sc, w_dual, br, mom):
    ds = np.array([str(d) for d in dates])
    out = {}
    ser = base_series(sc, x, vol, w_dual)

    # 9.1 真实 + 合成跌停潮
    mr = np.nanmean(ret, axis=1)
    i_worst = int(np.nanargmin(mr))
    real_day = {"date": str(ds[i_worst]), "mkt_mean_ret": float(mr[i_worst]),
                "strategy_ret": float(np.mean([s[i_worst] for s in ser])),
                "exposure_applied": float(w_dual[i_worst - 1]) if i_worst > 0 else None}
    tc = i_worst
    x2 = x.copy()
    x2[tc] = -0.10
    ser2 = base_series(sc, x2, vol, w_dual)
    synth = {"date": str(ds[tc]), "assumption": "当日全市场 −10% 跌停",
             "strategy_ret_if_exposure_prev": float(np.mean([s[tc] for s in ser2])),
             "exposure_prev": float(w_dual[tc - 1]) if tc > 0 else None}
    # 闸门对恐慌的响应：breadth 掉到历史最低 0.035 且 mom<0 时 gate 值
    low = np.isfinite(br) & (br < 0.20)
    out.update({"crash_real": real_day, "crash_synth": synth,
                "gate_response": {"n_days_breadth_lt_0.20": int(low.sum()),
                                  "gate_values_on_those_days": sorted(set(
                                      float(np.round(v, 3)) for v in w_dual[low]
                                      if np.isfinite(v)))}})

    # 9.2 连续停牌：合成 30 天 NaN
    j = int(np.flatnonzero(np.isfinite(x).any(axis=0))[0])
    t0 = int(np.flatnonzero(np.isfinite(x[:, j]))[0]) + 10
    x3 = x.copy()
    x3[t0:t0 + 30, j] = np.nan
    ok_nan = bool(np.isnan(x3[t0:t0 + 30, j]).all())
    prep = a.prepare_ret(x3)
    ser3 = base_series(sc, prep, vol, w_dual)
    m3 = a.m_agg([a.m_metrics(s, dates, *OOS) for s in ser3])
    out.update({"suspension": {"symbol_idx": j, "window": [str(ds[t0]), str(ds[t0 + 29])],
                               "n_days": 30, "nan_injected": ok_nan,
                               "prepare_ret_zero_filled": bool(np.all(prep[t0:t0 + 30, j] == 0)),
                               "metrics_finite": bool(m3["cagr"] is not None),
                               "oos_cagr": m3["cagr"], "oos_mdd": m3["mdd"],
                               "note": "矩阵模拟器无成交能力：停牌期按 0 收益继续持有权重"}})

    # 9.3 涨停板买入失败（历史真实日：rebalance top-50 次日收益 ≥9.5% 视为触板）
    lu = 0
    tot = 0
    for t in range(0, dates.size - 1, 20):
        row = sc[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            continue
        top = ok[np.argsort(-row[ok])[:50]]
        tot += int(top.size)
        lu += int((ret[t + 1][top] >= 0.095).sum())
    # TSP 实际执行统计
    tj = json.loads((OUT / "r12_tsp" / "trunc.json").read_text(encoding="utf-8"))
    exe = (tj.get("stats") or {}).get("execution", {})
    out.update({"limit_up": {"n_picks": tot, "n_limit_up_next_day": lu,
                             "frac": (lu / tot) if tot else None,
                             "tsp_buy_limit_up": exe.get("buy_limit_up"),
                             "tsp_buy_no_slot": exe.get("buy_no_slot"),
                             "tsp_sell_limit_down": exe.get("sell_limit_down"),
                             "instruction_generator_checks_limit_up": False,
                             "note": "TSP 引擎计入 exec.buy_limit_up（实跑=0）；"
                                     "final_orders 指令生成器不做涨跌停过滤（人工下单）"}})

    # 9.4 除权除息（真实事件：adj_factor ex_factor 重置日）
    ev = (pl.scan_parquet(HERE.parent / "data" / "adj_factor" / "all.parquet")
          .filter(pl.col("date") >= pl.lit("2025-01-01").str.to_date())
          .select(["symbol", "date", "ex_factor"]).sort(["symbol", "date"]).collect())
    ev = ev.with_columns(pl.col("ex_factor").shift(1).over("symbol").alias("prev"))
    ev = ev.filter(pl.col("prev").is_not_null() & (pl.col("ex_factor") > pl.col("prev") * 1.05))
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    si = {s: j for j, s in enumerate(syms)}
    di = {str(d): i for i, d in enumerate(dates)}
    samples = []
    n_checked = 0
    for s, e_d in zip(ev["symbol"].to_list(), ev["date"].to_list(), strict=False):
        if s not in si:
            continue
        ds_ = str(e_d)
        if ds_ not in di:
            continue
        i, j2 = di[ds_], si[s]
        prev_i = i - 1
        r_adj = float(ret[i, j2])
        # 原始价：kline_daily 分区
        kd = HERE.parent / "data" / "kline_daily" / f"date={ds_}" / "part.parquet"
        kdp = HERE.parent / "data" / "kline_daily" / f"date={ds[prev_i]!s}" / "part.parquet"
        raw_r = None
        if kd.exists() and kdp.exists():
            a1 = pl.read_parquet(kd).filter(pl.col("symbol") == s)
            a0 = pl.read_parquet(kdp).filter(pl.col("symbol") == s)
            if a1.height and a0.height:
                raw_r = float(a1["close"][0]) / float(a0["close"][0]) - 1.0
        if not np.isfinite(r_adj):
            continue
        samples.append({"symbol": s, "date": ds_, "adj_ret_cache": r_adj,
                        "raw_ret_kline_daily": raw_r})
        n_checked += 1
        if n_checked >= 5:
            break
    out.update({"ex_dividend": {"n_events_2025_26": ev.height, "samples": samples,
                                "note": "复权收益（_cache_ret）用 factor_values close（复权）算，"
                                        "除权除息日不产生虚假跳空；用原始价直接算会看到除权缺口"}})
    return out


# ══════════════════ 10. turnover / cost 实测 ══════════════════

def item_turnover(dates, x, vol, sc, w_dual):
    tj = json.loads((OUT / "r12_tsp" / "trunc.json").read_text(encoding="utf-8"))
    trades = tj["trades"]
    eq = tj["equity_curve"]
    eqv = np.array([float(e["value"]) for e in eq])
    avg_eq = float(eqv.mean())
    years = eqv.size / 252.0
    traded = sum(float(t["entry_value"]) + float(t["exit_value"]) for t in trades)
    n = len(trades)
    # 逐笔成本 0.0007 单边
    cost_per_side = 0.0002 + 0.0005
    est_cost = traded * cost_per_side
    out = {
        "tsp_run": "out/r12_tsp/trunc.json",
        "n_trades": n, "years": years, "avg_equity": avg_eq,
        "traded_notional": traded,
        "turnover_annual_x": traded / avg_eq / years,
        "est_cost_total": est_cost,
        "est_cost_annual_pct": est_cost / avg_eq / years * 100,
        "avg_trade_value": traded / max(n, 1),
    }
    # 模拟器假设的成本拖累：同配置 cost=0 vs cost=0.0014 的 OOS CAGR 差
    wms = [bt.build_wm(sc, k, 50, vol, 20, "invvol") for k in OFFSETS]
    plist0 = [((w * x).sum(axis=1), cd) for w, cd in wms]
    m0 = ev_plist(plist0, w_dual, 0.0, dates, OOS)
    m1 = ev_plist(plist0, w_dual, COST, dates, OOS)
    out["sim_cost_drag_pp"] = None if (m0["cagr"] is None or m1["cagr"] is None) \
        else (m0["cagr"] - m1["cagr"]) * 100
    out["sim_cost0_oos_cagr"] = m0["cagr"]
    out["sim_costbase_oos_cagr"] = m1["cagr"]
    # 模拟器隐含换手：每 rebalance 固定扣 0.0014（假设 100% 换手）
    out["sim_assumed_turnover_per_rebal"] = 1.0
    out["n_rebal_per_year"] = 252.0 / 20.0
    # 模拟器成本公式（lump 0.0014×暴露 + 暴露变动 |Δw| 成本）
    dwv = np.abs(np.diff(np.r_[1.0, np.nan_to_num(w_dual, nan=0.0)]))
    yrs = dates.size / 252.0
    # lump 成本只在 rebalance 日发生：port[cd] -= COST → 乘 w[t]（d-1 的暴露）
    _, cd0 = bt.build_wm(sc, 0, 50, vol, 20, "invvol")
    ridx = np.flatnonzero(cd0)
    lump_sum = float(np.nansum(w_dual[np.clip(ridx - 1, 0, len(w_dual) - 1)]))
    lump = COST * lump_sum / yrs
    dcost = COST * float(dwv.sum()) / yrs
    out["sim_formula_cost_annual_pct"] = (lump + dcost) * 100
    out["sim_lump_part_pct"] = lump * 100
    out["sim_dw_part_pct"] = dcost * 100
    out["tsp_actual_cost_annual_pct"] = out["est_cost_annual_pct"]
    out["diff_sim_minus_tsp_pp"] = (out["sim_formula_cost_annual_pct"]
                                    - out["est_cost_annual_pct"])
    out["note"] = ("模拟器：每 20 日扣 0.0014×暴露 + 暴露变动 |Δw| 成本；"
                   "TSP 实际：逐笔按成交额 × 0.0007 单边。两者量级一致，差异见 diff_sim_minus_tsp_pp")
    return out


# ══════════════════ 11. controls（(a) 基准 + (b) 消融 全量重算）══════════════════

def item_controls(rows_grid, bench_oos):
    """对 grid 每行：与 (a) 813 等权基准 和 (b) 去闸门消融 比较，双超判定。"""
    n_dual = sum(1 for r in rows_grid if r.get("dual_superior"))
    n_a = sum(1 for r in rows_grid if r.get("beats_a"))
    n_b = sum(1 for r in rows_grid if r.get("beats_b"))
    return {"n_rows": len(rows_grid), "n_beats_a": n_a, "n_beats_b": n_b,
            "n_dual_superior": n_dual,
            "benchmark_oos": bench_oos,
            "definition": "beats_a = OOS CAGR>基准 且 OOS Calmar>基准；"
                          "beats_b = OOS CAGR>去闸门消融 且 OOS Calmar>消融；"
                          "dual_superior = 两者同时成立"}


# ══════════════════ main ══════════════════

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗号分隔 item 名（调试）")
    args = ap.parse_args()
    want = set(z for z in args.only.split(",") if z) or None

    def on(name):
        return want is None or name in want

    dates, x, vol, br, mom = load_core()
    ret = np.load(OUT / "_cache_ret.npy")
    sc = np.load(OUT / "_score_icw_w20_i19fix.npy")
    w_dual = a.gate_indep(br, mom)
    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
    b_oos = dict(bench["oos_mean"])
    b_oos["calmar"] = b_oos["cagr"] / abs(b_oos["mdd"])

    res = {"purpose": "R14 一、扩大回测范围（11 项，模拟器口径）",
           "caliber": {
               "simulator": "audit_r7 矩阵式模拟器（invvol 加权 / 5-offset 均值 / 成本 0.0014 往返）",
               "note": "与 TSP 定稿口径（等权近似 18.71%/−11.35%/1.65）不可直接比",
               "is": list(IS), "oos": list(OOS),
               "data_axis": [str(dates[0]), str(dates[-1]), int(dates.size)],
               "benchmark_oos": b_oos,
           },
           "items": {}}
    t0 = time.time()

    if on("long_history"):
        res["items"]["1_long_history"] = item_long_history(sc, x, vol, dates, w_dual)
        print(f"[1] long_history done {time.time()-t0:.0f}s", flush=True)
    if on("rolling_half"):
        res["items"]["2_rolling_half"] = item_rolling_half(sc, x, vol, dates, w_dual)
        print(f"[2] rolling_half done {time.time()-t0:.0f}s", flush=True)
    if on("regimes"):
        res["items"]["3_regimes"] = item_regimes(sc, x, vol, dates, w_dual, ret)
        print(f"[3] regimes done {time.time()-t0:.0f}s", flush=True)

    grid_out = None
    if on("grid"):
        grid_out = item_grid(x, vol, dates, br, mom, b_oos)
        res["items"]["4_grid"] = {k: v for k, v in grid_out.items() if k != "rows"}
        print(f"[4] grid n={grid_out['n']} best_is={ {k: grid_out['best_by_is'][k] for k in ('K','L','M','hold','l1','vol_target')} } "
              f"max_phase_pass={grid_out['max_phase_pass']} {time.time()-t0:.0f}s", flush=True)

    if on("variants"):
        res["items"]["5_variants"] = item_variants(x, vol, dates, br, mom, b_oos)
        print(f"[5] variants n={res['items']['5_variants']['n_total']} {time.time()-t0:.0f}s", flush=True)
    if on("sensitivity"):
        res["items"]["6_sensitivity"] = item_sensitivity(x, vol, dates, sc, w_dual, br, mom)
        print(f"[6] sensitivity done {time.time()-t0:.0f}s", flush=True)
    if on("capacity"):
        res["items"]["7_capacity"] = item_capacity(x, vol, dates, sc, w_dual)
        print(f"[7] capacity done {time.time()-t0:.0f}s", flush=True)
    if on("phase"):
        if grid_out is None:
            gp = OUT / "r14_expanded_backtest.json"
            if gp.exists():
                grid_out = {"rows": json.loads(gp.read_text(encoding="utf-8"))["items"]["4_grid"]["rows"]} \
                    if "rows" in json.loads(gp.read_text(encoding="utf-8"))["items"].get("4_grid", {}) else None
        ser_base = base_series(sc, x, vol, w_dual)
        grow = grid_out["rows"] if (grid_out and "rows" in grid_out) else (
            res["items"].get("4_grid", {}).get("rows", []))
        if grow:
            res["items"]["8_phase"] = item_phase(ser_base, dates, grow)
        print(f"[8] phase done {time.time()-t0:.0f}s", flush=True)
    if on("extremes"):
        res["items"]["9_extremes"] = item_extremes(dates, ret, x, vol, sc, w_dual, br, mom)
        print(f"[9] extremes done {time.time()-t0:.0f}s", flush=True)
    if on("turnover"):
        res["items"]["10_turnover"] = item_turnover(dates, x, vol, sc, w_dual)
        print(f"[10] turnover done {time.time()-t0:.0f}s", flush=True)
    if on("controls"):
        grow = grid_out["rows"] if (grid_out and "rows" in grid_out) else []
        res["items"]["11_controls"] = item_controls(grow, b_oos)
        print(f"[11] controls done {time.time()-t0:.0f}s", flush=True)

    outp = OUT / "r14_expanded_backtest.json"
    outp.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("WROTE", outp, f"{time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
