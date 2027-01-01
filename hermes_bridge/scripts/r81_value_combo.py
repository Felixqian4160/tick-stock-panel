#!/usr/bin/env python3
"""R81 —— 4 个价值/红利因子 vs 现有 ICW 复合分：正交性与组合检验。

候选（同一 harness：1927×1337、成本 0.0014、IS 2020-24 / OOS 2025-01~2026-12、5 offset、hold20、m50）：
  C00  基线：ICW 复合分 + 逆波动 + 双闸门
  V1   纯价值分（4 个因子横截面 rank 等权）+ 逆波动 + 双闸门
  V2a  0.8×rank(ICW) + 0.2×rank(价值)
  V2b  0.5×rank(ICW) + 0.5×rank(价值)
  V2c  0.2×rank(ICW) + 0.8×rank(价值)
  V3   ICW top50 里只保留价值 rank ≥ 中位数的（价值做否决闸）
判定：OOS Calmar > 1.33 且 MDD 不劣于 −6.02%，5 offset 均值；BH-FDR(q=0.10) on vs-C00 日收益差 t。

用法：../backend/.venv/bin/python scripts/r81_value_combo.py
产物：out/r81_value_combo.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    COST_RATE,
    IS_RANGE,
    OOS_RANGE,
    bh_fdr,
    causal_ladder,
    load,
    metrics_from_daily,
    vol_matrix,
    window_mask,
)
from r78_structural import simulate2  # noqa: E402

OUT = HERE / "out"
HOLD, M_POS = 20, 50
VAL_COLS = ["uf_val_ep", "uf_val_bp", "uf_val_sp", "uf_val_dy"]


def build_value_matrices(dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    """返回 [T, N] 的价值综合分（4 因子横截面 rank 的等权均值，缺 1 个可用）。"""
    n_rows, n_sym = dates.size, symbols.size
    dmap = {str(d): i for i, d in enumerate(dates)}
    smap = {s: j for j, s in enumerate(symbols.tolist())}
    acc = np.zeros((n_rows, n_sym))
    cnt = np.zeros((n_rows, n_sym))
    for y in range(2019, 2027):
        f = ROOT / "data" / "factor_values" / f"{y}.parquet"
        df = pl.read_parquet(f, columns=["symbol", "date", *VAL_COLS])
        df = df.with_columns(pl.col("date").cast(pl.Utf8))
        for c in VAL_COLS:
            # 逐日横截面 rank（1..n 归一化）
            df = df.with_columns(
                (pl.col(c).rank().over("date") / pl.len().over("date")).alias(f"_r_{c}"))
        df = df.with_columns(
            pl.mean_horizontal([pl.col(f"_r_{c}") for c in VAL_COLS]).alias("vscore"),
            pl.sum_horizontal([pl.col(f"_r_{c}").is_not_null() for c in VAL_COLS]).alias("vcnt"),
        )
        for r in df.select(["symbol", "date", "vscore", "vcnt"]).iter_rows(named=True):
            i = dmap.get(str(r["date"]))
            j = smap.get(r["symbol"])
            if i is None or j is None or r["vscore"] is None or (r["vcnt"] or 0) == 0:
                continue
            acc[i, j] += float(r["vscore"])
            cnt[i, j] += 1
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
    return out


def rank_pct_mask(a: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """只在 mask 内的标的上做逐日横截面百分位（0..1）。"""
    n_rows, n_sym = a.shape
    out = np.full((n_rows, n_sym), np.nan)
    for t in range(n_rows):
        ok = mask[t] & np.isfinite(a[t])
        n = int(ok.sum())
        if n < 2:
            continue
        r = np.empty(n)
        r[np.argsort(a[t][ok])] = np.arange(1, n + 1) / n
        out[t][ok] = r
    return out


def rank_pct(a: np.ndarray) -> np.ndarray:
    """逐行横截面百分位（0..1，NaN 保持 NaN）。"""
    n_rows, n_sym = a.shape
    out = np.full((n_rows, n_sym), np.nan)
    for t in range(n_rows):
        row = a[t]
        ok = np.isfinite(row)
        n = int(ok.sum())
        if n < 2:
            continue
        r = np.empty(n)
        r[np.argsort(row[ok])] = np.arange(1, n + 1) / n
        out[t][ok] = r
    return out


def main() -> int:
    data = load()
    ret, dates, vol = data["ret"], data["dates"], vol_matrix(data["ret"], 60)
    symbols = np.array([str(s) for s in np.load(OUT / "_cache_symbols.npy")])
    icw, breadth, mom60 = data["score"], data["breadth"], data["mom60"]
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20), causal_ladder(mom60, 0.00, -0.10))

    vs = build_value_matrices(dates, symbols)
    cand = np.isfinite(icw)            # ICW 候选池（约 43 只/日，3.94% 覆盖率）
    rv = rank_pct(vs)                  # 价值分：全宇宙（约 800 只/日）
    rv_c = rank_pct_mask(vs, cand)     # 价值分：只在 ICW 候选池内排名 ← blend 必须用这个
    ricw = rank_pct(icw)

    def sel_top(row):
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size == 0:
            return np.array([], dtype="int64")
        return ok[np.argsort(-row[ok])][:M_POS]

    def winv(t, top):
        v = vol[t][top]
        w = np.where(np.isfinite(v) & (v > 0), 1.0 / np.maximum(v, 1e-9), np.nan)
        med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
        return np.where(np.isfinite(w), w, med)

    def blend(a: float):
        # 只在 ICW 候选池内混合：池外（ricw=NaN）不参与，否则 800 只的价值 rank 会把
        # 43 只的 ICW 候选挤出去（第一版就是这个 bug，5 个候选全被稀释成 -1.6%）
        both = np.isfinite(ricw) & np.isfinite(rv_c)
        return np.where(both, a * ricw + (1 - a) * rv_c, np.where(np.isfinite(ricw), ricw, np.nan))

    def veto(row_icw, row_v):
        ok = np.flatnonzero(~np.isnan(row_icw))
        if ok.size == 0:
            return np.array([], dtype="int64")
        top = ok[np.argsort(-row_icw[ok])]
        keep = [j for j in top if not np.isfinite(row_v[j]) or row_v[j] >= 0.5]
        return np.array(keep[:M_POS], dtype="int64")

    cands = [
        ("C00_baseline", icw, None),
        ("V1_value_only", vs, None),
        ("V1b_value_in_cand", np.where(cand, rv_c, np.nan), None),
        ("V2a_blend80", blend(0.8), None),
        ("V2b_blend50", blend(0.5), None),
        ("V2c_blend20", blend(0.2), None),
        ("V3_value_veto", None, "veto"),
    ]

    is_m, oos_m = window_mask(dates, IS_RANGE), window_mask(dates, OOS_RANGE)
    base_daily = None
    out = {"round": "R81", "prereg": "PREREG_R81_VALUE_COMBO.md",
           "candidates": [], "orthogonality": {}}

    # 正交性：ICW 与 价值分 的横截面 rank 相关（逐日中位）
    corr = []
    for t in range(vs.shape[0]):
        a, b = ricw[t], rv[t]
        ok = np.isfinite(a) & np.isfinite(b)
        if ok.sum() > 30:
            corr.append(np.corrcoef(a[ok], b[ok])[0, 1])
    out["orthogonality"] = {"icw_vs_value_rank_corr_median": float(np.median(corr)),
                            "n_dates": len(corr)}

    for name, score, mode in cands:
        is_r, oos_r, oos_daily = [], [], []
        for off in (0, 1, 2, 3, 4):
            if mode == "veto":
                sel = lambda t: veto(icw[t], rv[t])  # noqa: E731
            else:
                sel = lambda t, s=score: sel_top(s[t])  # noqa: E731
            d = simulate2(ret, exp_dual, sel, winv, off)
            is_r.append(metrics_from_daily(d[is_m]))
            oos_r.append(metrics_from_daily(d[oos_m]))
            oos_daily.append(d[oos_m])
        r = {"name": name,
             "is_mean": {k: float(np.mean([x[k] for x in is_r])) for k in is_r[0]},
             "oos_mean": {k: float(np.mean([x[k] for x in oos_r])) for k in oos_r[0]}}
        if name == "C00_baseline":
            base_daily = oos_daily
        else:
            a = np.concatenate(oos_daily)
            b = np.concatenate(base_daily)
            diff = a - b
            sd = diff.std(ddof=1)
            t = float(diff.mean() / (sd / np.sqrt(diff.size))) if sd > 0 else float("nan")
            r["vs_base_oos_t"] = t
            r["p"] = float(math.erfc(abs(t) / math.sqrt(2.0)))
        out["candidates"].append(r)

    pv = [r["p"] for r in out["candidates"][1:]]
    out["bh"] = {"method": "Benjamini-Hochberg FDR", "q": 0.10,
                 "names": [r["name"] for r in out["candidates"][1:]],
                 "p": pv, "rejected": bh_fdr(pv, 0.10)}
    out["cost_rt"] = COST_RATE

    (OUT / "r81_value_combo.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in out["candidates"]:
        o, i = r["oos_mean"], r["is_mean"]
        print(f"{r['name']:16s} OOS cagr {o['cagr']*100:6.2f}% mdd {o['mdd']*100:7.2f}% "
              f"sharpe {o['sharpe']:5.2f} calmar {o['calmar']:5.2f} | IS calmar {i['calmar']:5.2f} "
              f"| t={r.get('vs_base_oos_t', 0):6.2f}")
    print("orthogonality:", json.dumps(out["orthogonality"]))
    print("BH:", json.dumps(out["bh"])[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
