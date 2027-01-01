#!/usr/bin/env python3
"""R106 —— 低换手因子（−turnover_rate_f）在 C00 harness 的策略层验证。

口径同 r29_candidates（C00）：score=逐日横截面 rank 百分位、invvol、m_pos=50、hold=20、
5 offset、双闸门（breadth/mom60 因果阶梯）、成本 0.0014。
候选：C00 基线 / F1 −turnover_f 单因子 / F2 基线 0.5 + F1 0.5。
用法：../backend/.venv/bin/python scripts/r106_turnover_f_inv.py
产物：out/r106_turnover_f_inv.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

from r29_candidates import (  # noqa: E402
    apply_st_mask,
    causal_ladder,
    load,
    run_candidate,
    vol_matrix,
)

OUT = HERE / "out"
DB = ROOT / "data" / "research" / "r35_daily_basic"


def build_scores(dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    sym_idx = {s: i for i, s in enumerate(symbols)}
    date_idx = {d: i for i, d in enumerate(dates)}
    frames = []
    for f in sorted(DB.glob("year=*.parquet")):
        frames.append(pl.read_parquet(f, columns=["symbol", "date", "turnover_rate_f"]))
    df = pl.concat(frames)
    m = np.full((dates.size, symbols.size), np.nan)
    d = df["date"].to_numpy()
    s = df["symbol"].to_numpy()
    v = df["turnover_rate_f"].to_numpy().astype(float)
    ti = np.array([date_idx.get(x, -1) for x in d])
    si = np.array([sym_idx.get(x, -1) for x in s])
    ok = (ti >= 0) & (si >= 0) & np.isfinite(v)
    m[ti[ok], si[ok]] = v[ok]
    # 取反（低换手更好）后做逐日横截面 rank 百分位
    m = -m
    r = np.full_like(m, np.nan)
    for t in range(m.shape[0]):
        row = m[t]
        ok = np.isfinite(row)
        if ok.sum() < 2:
            continue
        order = np.argsort(row[ok])
        pct = np.empty(ok.sum())
        pct[order] = np.arange(1, ok.sum() + 1) / ok.sum()
        r[t, ok] = pct
    return apply_st_mask(r)


def main() -> int:
    data = load()
    ret, dates = data["ret"], data["dates"]
    symbols = np.load(OUT / "_cache_symbols.npy")
    vol = vol_matrix(ret, 60)
    score = build_scores(dates, symbols)

    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))
    base = data["score"]

    def blend(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.nan_to_num(a, nan=0.0) * 0.5 + np.nan_to_num(b, nan=0.0) * 0.5

    cands = [
        {"name": "C00_baseline", "desc": "基线 ICW + invvol + 双闸门", "score": base,
         "exposure": exp_dual},
        {"name": "F1_turnover_inv", "desc": "−turnover_rate_f 单因子 rank",
         "score": score, "exposure": exp_dual},
        {"name": "F2_blend", "desc": "基线 0.5 + F1 0.5",
         "score": blend(base, score), "exposure": exp_dual},
    ]
    res = {"round": "R106", "prereg": "PREREG_R106_TURNOVER_INV.md",
           "harness": "r29_candidates 同口径（5 offset、IS 2020-24 / OOS 2025-26）",
           "candidates": []}
    for c in cands:
        r = run_candidate(c, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)
    base_c = res["candidates"][0]
    for c in res["candidates"][1:]:
        c["d_oos_calmar"] = c["oos"]["calmar"] - base_c["oos"]["calmar"]
        c["d_oos_cagr"] = c["oos"]["cagr"] - base_c["oos"]["cagr"]
        c["d_oos_mdd"] = c["oos"]["mdd"] - base_c["oos"]["mdd"]

    (OUT / "r106_turnover_f_inv.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for c in res["candidates"]:
        print(f"{c['name']:20s} IS {c['is']['cagr']:7.2%} {c['is']['calmar']:6.2f} | "
              f"OOS {c['oos']['cagr']:7.2%} {c['oos']['calmar']:6.2f} mdd {c['oos']['mdd']:7.2%} "
              f"exp {c['exposure_mean']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())