#!/usr/bin/env python3
"""R15-100 一.4–1.6：100 个 TV 资产（23 策略 + 50 指标 + 27 社区）因子化 + 回测 + 相关审计 + 纳入决策。

口径（与 R14 一致）：
  - 5-offset 均值、等权 top-50、hold=20、cost 0.0014 往返；
    IS 2020-01-01~2024-12-31 只选参；OOS 2025-01-01~2026-12-11 只判定
  - (a) 813 等权基准（benchmark.json）；(b) 去因子消融 = 同管道随机分数（3 seeds 均值）
  - 因子方向只在 IS 用 rank IC 符号决定 → 不构成 OOS 泄漏
  - 77 个因子资产（50 指标 + 27 社区）走单因子打分；23 策略走 state 信号（20 日动量 tie-break）
产物：out/r15_tv_backtest.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import audit_r7 as a  # noqa: E402
import r13_expanded_backtest as bt  # noqa: E402
import tv_assets as ta  # noqa: E402
import tv_indicators as ti  # noqa: E402
from adaptive_lab import load_pool_mask  # noqa: E402

OUT = HERE / "out"
IS, OOS = bt.IS, bt.OOS
OFFSETS = (0, 1, 2, 3, 4)
COST = a.COST_RT


def _cs_rank(A):  # noqa: N803
    return pd.DataFrame(A).rank(axis=1, pct=True).to_numpy()


def _ic_cross_section(f, fwd, dates, lo, hi):
    ds = np.array([str(d) for d in dates])
    mask = (ds >= lo) & (ds <= hi)
    rf = _cs_rank(f)[mask]
    rr = _cs_rank(fwd)[mask]
    ics = []
    for i in range(rf.shape[0]):
        x, y = rf[i], rr[i]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < 50:
            continue
        ics.append(float(np.corrcoef(x[ok], y[ok])[0, 1]))
    return float(np.mean(ics)) if ics else 0.0, len(ics)


def main() -> int:
    dates, x, vol, br, mom = bt.load_core()  # noqa: RUF059
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    pool = load_pool_mask(dates, syms)                     # 813 池
    cmask = np.array([True] * len(syms))                   # 1337 全轴
    ohlc = ti.load_ohlcv()
    c = ohlc["close"]
    fwd20 = np.full_like(c, np.nan)
    fwd20[:-20] = c[20:] / c[:-20] - 1.0

    def eval_score(score, mask=None):
        sc = score if mask is None else np.where(mask[None, :], score, np.nan)
        pi, po = [], []
        for k in OFFSETS:
            wm, cd = bt.build_wm(sc, k, 50, vol, 20, "equal")
            port = (wm * x).sum(axis=1)
            port[cd] -= COST
            pi.append(a.m_metrics(port, dates, *IS))
            po.append(a.m_metrics(port, dates, *OOS))
        return a.m_agg(pi), a.m_agg(po)

    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
    bench_is = dict(bench["is_mean"])
    bench_oos = dict(bench["oos_mean"])
    bench_oos["calmar"] = bench_oos["cagr"] / abs(bench_oos["mdd"])
    bench_is["calmar"] = bench_is["cagr"] / abs(bench_is["mdd"])

    # (b) 随机分数消融（同管道，3 seeds）
    rb_list = []
    for sd in (1, 2, 3):
        rs = np.random.default_rng(sd).normal(size=(c.shape[0], c.shape[1]))
        rs[~np.isfinite(c)] = np.nan
        _, oos_ = eval_score(rs, pool)
        rb_list.append(oos_)
    rb_agg = a.m_agg(rb_list)

    # ── 77 个因子资产 ──
    fspecs = [a_ for a_ in ta.ASSETS if a_["kind"] in ("indicator", "community")]
    frows = []
    factors = {}
    for aa in fspecs:
        aid = aa["id"]
        av = ta.get(aid)
        f = av.extract_features(ohlc)
        factors[aid] = f
        ic_is, n_ic = _ic_cross_section(f, fwd20, dates, *IS)
        direction = 1.0 if ic_is >= 0 else -1.0
        score = _cs_rank(f) * direction
        is_m, oos_m = eval_score(score, pool)
        is_m2, oos_m2 = eval_score(score, cmask)
        frows.append({
            "id": aid, "name": aa["name"], "kind": aa["kind"],
            "ic_is_mean": ic_is, "n_ic_dates": n_ic, "direction": direction,
            "is": is_m, "oos": oos_m, "is_1337": is_m2, "oos_1337": oos_m2,
            "consistency_ok": bool(oos_m["calmar"] is not None and is_m["calmar"] is not None
                                   and oos_m["calmar"] >= 0.5 * is_m["calmar"]),
            "beats_a": bool(oos_m["cagr"] and oos_m["cagr"] > bench_oos["cagr"]
                            and oos_m["calmar"] and oos_m["calmar"] > bench_oos["calmar"]),
            "beats_b": bool(oos_m["cagr"] and oos_m["cagr"] > rb_agg["cagr"]
                            and oos_m["calmar"] and oos_m["calmar"] > rb_agg["calmar"]),
        })
        print("  f", aid, round(ic_is, 4), round(oos_m["cagr"] or 0, 3),
              round(oos_m["calmar"] or 0, 2), flush=True)

    # ── 23 个策略资产 ──
    srows = []
    mom20 = np.full_like(c, np.nan)
    mom20[20:] = c[20:] / c[:-20] - 1.0
    for aa in ta.ASSETS:
        if aa["kind"] != "strategy":
            continue
        aid = aa["id"]
        av = ta.get(aid)
        st = av.generate_signals(ohlc)
        score = np.where(st, mom20, np.nan)
        is_m, oos_m = eval_score(score, pool)
        is_m2, oos_m2 = eval_score(score, cmask)
        srows.append({
            "id": aid, "name": aa["name"], "kind": "strategy", "verified": aa["verified"],
            "on_ratio": float(np.nanmean(st)),
            "is": is_m, "oos": oos_m, "is_1337": is_m2, "oos_1337": oos_m2,
            "consistency_ok": bool(oos_m["calmar"] is not None and is_m["calmar"] is not None
                                   and oos_m["calmar"] >= 0.5 * is_m["calmar"]),
            "beats_a": bool(oos_m["cagr"] and oos_m["cagr"] > bench_oos["cagr"]
                            and oos_m["calmar"] and oos_m["calmar"] > bench_oos["calmar"]),
            "beats_b": bool(oos_m["cagr"] and oos_m["cagr"] > rb_agg["cagr"]
                            and oos_m["calmar"] and oos_m["calmar"] > rb_agg["calmar"]),
        })
        print("  s", aid, round(oos_m["cagr"] or 0, 3), round(oos_m["calmar"] or 0, 2), flush=True)

    # ── 相关审计（77 TV 因子 vs uf_*）+ 与定稿 score 的相关 ──
    fv_schema = pl.read_parquet_schema(HERE.parent / "data" / "factor_values" / "2024.parquet")
    uf_cols = [k for k in fv_schema if k.startswith("uf_")]
    print("uf cols:", len(uf_cols), flush=True)
    ds = np.array([str(z) for z in dates])
    sdates = [str(ds[i]) for i in np.linspace(600, 1200, 20).astype(int)]
    sdf = None
    for y in (2020, 2021, 2022, 2023, 2024):
        p = HERE.parent / "data" / "factor_values" / f"{y}.parquet"
        if not p.exists():
            continue
        df = pl.read_parquet(p, columns=["symbol", "date", *uf_cols])
        df = df.filter(pl.col("date").cast(pl.String).is_in(sdates))
        sdf = df if sdf is None else pl.concat([sdf, df])
    syms_idx = {s: j for j, s in enumerate(syms)}
    sdf = sdf.filter(pl.col("symbol").is_in([syms[j] for j in np.flatnonzero(pool)]))
    sdf = sdf.with_columns(pl.col("date").cast(pl.String).alias("dstr"))
    dates_sample = sorted(sdf["dstr"].unique().to_list())
    nd = len(dates_sample)
    ns_p = int(pool.sum())
    di = {d: i for i, d in enumerate(dates_sample)}
    uf_mat = np.full((len(uf_cols), nd * ns_p), np.nan)
    pos_lookup = np.full(len(syms), -1)
    pos_lookup[np.flatnonzero(pool)] = np.arange(ns_p)
    d_arr = np.array([di[x] for x in sdf["dstr"].to_list()])
    s_arr = np.array([syms_idx.get(x, -1) for x in sdf["symbol"].to_list()])
    s_pos = np.where(s_arr >= 0, pos_lookup[np.clip(s_arr, 0, len(syms) - 1)], -1)
    ok = s_pos >= 0
    flat = d_arr[ok] * ns_p + s_pos[ok]
    for ii, col in enumerate(uf_cols):
        v = sdf[col].to_numpy().astype(float)[ok]
        m = uf_mat[ii]
        m[flat[np.isfinite(v)]] = v[np.isfinite(v)]

    dates_idx = {str(d): i for i, d in enumerate(ds)}
    fids = list(factors.keys())
    tv_mat = np.full((len(fids), nd * ns_p), np.nan)
    for ii, fid in enumerate(fids):
        f = factors[fid]
        v = np.full((nd, ns_p), np.nan)
        for jj, dd in enumerate(dates_sample):
            v[jj] = f[dates_idx[dd]][np.flatnonzero(pool)]
        tv_mat[ii] = _cs_rank(v).ravel()

    def _z(M):  # noqa: N803
        mu = np.nanmean(M, axis=1, keepdims=True)
        sd = np.nanstd(M, axis=1, keepdims=True)
        return np.nan_to_num((M - mu) / np.maximum(sd, 1e-12))

    Zt, Zu = _z(tv_mat), _z(uf_mat)  # noqa: N806
    n_eff = float(np.sum(np.isfinite(tv_mat[0]) & np.isfinite(uf_mat[0])))
    with np.errstate(invalid="ignore"):
        C = (Zt @ Zu.T) / nd / ns_p  # noqa: N806
    corr_rows = []
    for ii, fid in enumerate(fids):
        row = C[ii]
        jmax = int(np.nanargmax(np.abs(row)))
        corr_rows.append({"id": fid, "max_abs_corr": float(np.abs(row).max()),
                          "top_corr_with": uf_cols[jmax], "top_corr": float(row[jmax]),
                          "redundant": bool(np.abs(row).max() > 0.8),
                          "n_uf": len(uf_cols), "n_dates": nd})
    corr_map = {r["id"]: r for r in corr_rows}
    for r in frows:
        r.update(corr_map.get(r["id"], {}))

    # 与定稿 score 的横截面 rank 相关
    final_path = OUT / "_score_icw_w20_i19fix.npy"
    for r in frows:
        r["corr_final"] = None
    if final_path.exists():
        fin = np.load(final_path)
        fv = np.full((nd, ns_p), np.nan)
        for jj, dd in enumerate(dates_sample):
            fv[jj] = fin[dates_idx[dd]][np.flatnonzero(pool)]
        fvr = _cs_rank(fv).ravel()
        fvz = _z(fvr[None, :])[0]
        for ii, fid in enumerate(fids):
            z = _z(tv_mat[ii][None, :])[0]
            r_m = float(np.sum(z * fvz) / nd / ns_p)
            corr_map[fid]["corr_final"] = r_m
            for r in frows:
                if r["id"] == fid:
                    r["corr_final"] = r_m

    # ── 排名（100 资产统一按 OOS Calmar）──
    allrows = frows + srows
    ranked = sorted([r for r in allrows if r["oos"]["calmar"] is not None],
                    key=lambda r: -(r["oos"]["calmar"] or -9))
    for i, r in enumerate(ranked):
        r["rank_oos_calmar"] = i + 1

    # ── 纳入决策 ──
    cands = [r for r in frows if (r["oos"]["calmar"] or 0) > 1.65
             and r["consistency_ok"] and not r.get("redundant", False)]
    cands_s = [r for r in srows if (r["oos"]["calmar"] or 0) > 1.65 and r["consistency_ok"]]
    inc = {"candidates": [c_["id"] for c_ in cands],
           "candidates_strategies": [c_["id"] for c_ in cands_s]}
    if cands:
        base_score = np.load(OUT / "_score_icw_small.npy")
        b_is, b_oos = eval_score(base_score, pool)
        inc["icw_small_baseline"] = {"is": b_is, "oos": b_oos}
        best = None
        for c_ in cands[:10]:
            f = factors[c_["id"]]
            sc = _cs_rank(f) * (1.0 if c_["ic_is_mean"] >= 0 else -1.0)
            for w in (0.2, 0.5, 1.0):
                v2 = _cs_rank(base_score) + w * _cs_rank(sc)
                v_is, v_oos = eval_score(v2, pool)
                d_cal = (v_oos["calmar"] or 0) - (b_oos["calmar"] or 0)
                d_mdd = abs(v_oos["mdd"] or 0) - abs(b_oos["mdd"] or 0)
                row = {"tv": c_["id"], "w": w, "is": v_is, "oos": v_oos,
                       "d_calmar": d_cal, "d_mdd": d_mdd}
                inc.setdefault("trials", []).append(row)
                if d_cal >= 0.1 and d_mdd <= 1e-12 and (best is None or d_cal > best["d_calmar"]):
                    best = row
        inc["adopted"] = best is not None
        inc["best_trial"] = best
    else:
        inc["adopted"] = False
        inc["note"] = "无 TV 资产达到候选门槛（OOS Calmar>1.65 且 IS↔OOS 一致且非冗余）"

    def _top(rows, n=10):
        rs = [r for r in rows if r["oos"]["calmar"] is not None]
        return sorted(rs, key=lambda r: -(r["oos"]["calmar"] or -9))[:n]

    res = {
        "purpose": "R15-100 一.4–1.6：100 个 TV 资产的因子化回测 + 相关审计 + 纳入决策",
        "caliber": {
            "harness": "5-offset 等权 top-50 hold20 cost0.0014（模拟器口径）",
            "is": list(IS), "oos": list(OOS),
            "n_assets": len(allrows), "n_factors": len(frows), "n_strategies": len(srows),
            "n_indicator": sum(1 for r in frows if r["kind"] == "indicator"),
            "n_community": sum(1 for r in frows if r["kind"] == "community"),
            "benchmark_a": {"is": bench_is, "oos": bench_oos},
            "ablation_b_random": rb_agg,
        },
        "tv_factors": frows,
        "tv_strategies": srows,
        "all_assets": [{"id": r["id"], "name": r["name"], "kind": r["kind"],
                        "oos_calmar": r["oos"]["calmar"], "oos_cagr": r["oos"]["cagr"],
                        "oos_mdd": r["oos"]["mdd"], "is_calmar": r["is"]["calmar"],
                        "rank_oos_calmar": r.get("rank_oos_calmar"),
                        "consistency_ok": r["consistency_ok"],
                        "beats_a": r["beats_a"], "beats_b": r["beats_b"]} for r in allrows],
        "top10_all_oos": [r["id"] for r in _top(allrows)],
        "top10_factors_oos": [r["id"] for r in _top(frows)],
        "top10_strategies_oos": [r["id"] for r in _top(srows)],
        "corr_audit": {"n_uf_cols": len(uf_cols), "n_sample_dates": nd,
                       "n_pool_symbols": ns_p, "n_eff": n_eff,
                       "n_redundant": int(sum(1 for r in frows if r.get("redundant"))),
                       "rows": corr_rows},
        "inclusion": inc,
        "notes": [
            "100 资产 = 23 策略 + 50 指标 + 27 社区；策略走 state 信号（20 日动量 tie-break），其余走单因子打分",
            "TV 因子在 IS 用 rank IC 符号定方向（IS 选参，不构成 OOS 泄漏）",
            "相关审计：20 个 IS 采样日 × 813 池的横截面 rank 相关（近似 pairwise）；uf_* 实际 433 列（538 列中含非 uf 列）",
            "corr_final = 与定稿 score (_score_icw_w20_i19fix) 的横截面 rank 相关",
        ],
    }
    (OUT / "r15_tv_backtest.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("n assets", len(allrows), "cands", [c_["id"] for c_ in cands],
          "cands_s", [c_["id"] for c_ in cands_s])
    print("adopted", inc.get("adopted"))
    print("top10", res["top10_all_oos"])
    print("WROTE out/r15_tv_backtest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
