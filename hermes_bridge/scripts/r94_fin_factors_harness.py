#!/usr/bin/env python3
"""R94 —— 把 R93 新增的 2 个财务因子放到 C00 harness 上做策略层验证。

口径完全同 `r29_candidates.py`（C00 基线）：
  score = 逐日横截面 rank 百分位；mode=invvol；m_pos=50；hold=20；5 offset；
  exposure = 双闸门（breadth/mom60 因果阶梯）；成本 0.0014 往返。
候选（单变量）：
  F1 uf_fin_ocf_ratio 单因子
  F2 uf_fin_accrual_inv 单因子
  F3 基线分 0.5 + F1 rank 0.5
  F4 基线分 0.5 + F2 rank 0.5
  C00 基线（对照，不计入多重比较）

用法：../backend/.venv/bin/python scripts/r94_fin_factors_harness.py
产物：out/r94_fin_factors_harness.json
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
FV = ROOT / "data" / "factor_values"
NEW = ["uf_fin_ocf_ratio", "uf_fin_accrual_inv"]


def build_scores(dates: np.ndarray, symbols: np.ndarray) -> dict[str, np.ndarray]:
    """把因子列读成 (T, N) 的逐日横截面 rank 百分位（0..1，越大越好）。"""
    sym_list = list(symbols)
    sym_idx = {s: i for i, s in enumerate(sym_list)}
    frames = []
    for y in sorted({int(d[:4]) for d in dates}):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", *NEW])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    df = pl.concat(frames)
    date_idx = {d: i for i, d in enumerate(dates)}
    out = {}
    for c in NEW:
        m = np.full((dates.size, symbols.size), np.nan)
        sub = df.filter(pl.col("symbol").is_in(sym_list)).filter(pl.col("date").is_in(list(dates)))
        d = sub["date"].to_numpy()
        s = sub["symbol"].to_numpy()
        v = sub[c].to_numpy().astype(float)
        ti = np.array([date_idx[x] for x in d])
        si = np.array([sym_idx[x] for x in s])
        m[ti, si] = v
        # 逐日横截面 rank 百分位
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
        out[c] = apply_st_mask(r)
    return out


def main() -> int:
    data = load()
    ret, dates = data["ret"], data["dates"]
    symbols = np.load(OUT / "_cache_symbols.npy")
    vol = vol_matrix(ret, 60)
    ranks = build_scores(dates, symbols)

    breadth, mom60 = data["breadth"], data["mom60"]
    exp_dual = np.minimum(causal_ladder(breadth, 0.65, 0.20),
                          causal_ladder(mom60, 0.00, -0.10))
    base = data["score"]

    def blend(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.nan_to_num(a, nan=0.0) * 0.5 + np.nan_to_num(b, nan=0.0) * 0.5

    cands = [
        {"name": "C00_baseline", "desc": "基线 ICW + invvol + 双闸门", "score": base,
         "exposure": exp_dual},
        {"name": "F1_ocf", "desc": "uf_fin_ocf_ratio 单因子 rank",
         "score": ranks["uf_fin_ocf_ratio"], "exposure": exp_dual},
        {"name": "F2_accrual_inv", "desc": "uf_fin_accrual_inv 单因子 rank",
         "score": ranks["uf_fin_accrual_inv"], "exposure": exp_dual},
        {"name": "F3_blend_ocf", "desc": "基线 0.5 + F1 rank 0.5",
         "score": blend(base, ranks["uf_fin_ocf_ratio"]), "exposure": exp_dual},
        {"name": "F4_blend_accrual", "desc": "基线 0.5 + F2 rank 0.5",
         "score": blend(base, ranks["uf_fin_accrual_inv"]), "exposure": exp_dual},
    ]

    res = {"round": "R94", "harness": "r29_candidates 同口径（5 offset、IS 2020-24 / OOS 2025-26）",
           "candidates": []}
    for c in cands:
        r = run_candidate(c, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        res["candidates"].append(r)

    base_c = res["candidates"][0]
    trials = [c for c in res["candidates"] if c["name"] != "C00_baseline"]
    for c in trials:
        c["d_oos_calmar"] = c["oos"]["calmar"] - base_c["oos"]["calmar"]
        c["d_oos_cagr"] = c["oos"]["cagr"] - base_c["oos"]["cagr"]
        c["d_oos_mdd"] = c["oos"]["mdd"] - base_c["oos"]["mdd"]
    res["counts_as_trial"] = len(trials)

    (OUT / "r94_fin_factors_harness.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for c in res["candidates"]:
        print(f"{c['name']:18s} IS {c['is']['cagr']:7.2%} {c['is']['calmar']:6.2f} | "
              f"OOS {c['oos']['cagr']:7.2%} {c['oos']['calmar']:6.2f} mdd {c['oos']['mdd']:7.2%} "
              f"exp {c['exposure_mean']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())