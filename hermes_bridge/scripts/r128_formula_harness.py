#!/usr/bin/env python3
"""R128b —— 公式组合探索的 harness 策略层（PREREG_FORMULA_EXPLORATION.md 第 4 步）。

读取 out/r128_formula_explore.json 的 passed_ic（过 IC 门槛的公式），
复现 AST（同 seed 重新生成 200 条 → render→node 映射），打分 = 该公式的横截面 rank 百分位，
用 C00 harness（5 offset、m=50、hold=20、双闸门、成本 0.0014）评估。
用法：../backend/.venv/bin/python scripts/r128_formula_harness.py
产物：out/r128_formula_harness.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

import r128_formula_explore as fe  # noqa: E402
from r29_candidates import (  # noqa: E402
    apply_st_mask,
    causal_ladder,
    load,
    run_candidate,
    vol_matrix,
)

OUT = HERE / "out"
FV = ROOT / "data" / "factor_values"


def rebuild_nodes(n: int, seed: int) -> dict[str, tuple]:
    rng = random.Random(seed)
    out: dict[str, tuple] = {}
    tried = 0
    while len(out) < n and tried < n * 20:
        tried += 1
        ops = [fe.MAX_OPS]
        fields: set[str] = set()
        node = fe.rand_node(rng, 0, ops, fields)
        if len(fields) > fe.MAX_FIELDS:
            continue
        s = fe.render(node)
        if s in out:
            continue
        out[s] = node
    return out


def score_from_node(node: tuple, dates: np.ndarray, symbols: np.ndarray) -> np.ndarray:
    frames = []
    for y in range(2019, 2027):
        f = FV / f"{y}.parquet"
        if f.is_file():
            frames.append(pl.read_parquet(f, columns=["symbol", "date", *fe.INPUTS])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    df = pl.concat(frames).sort(["symbol", "date"])
    df = df.with_columns(fe.to_expr(node).alias("f"))
    df = df.filter(pl.col("f").is_not_null())
    df = df.with_columns((pl.col("f").rank("average").over("date")
                          / pl.col("f").count().over("date")).alias("sc"))
    m = np.full((dates.size, symbols.size), np.nan)
    di = {d: i for i, d in enumerate(dates)}
    si = {s: i for i, s in enumerate(symbols)}
    d = df["date"].to_numpy()
    s = df["symbol"].to_numpy()
    v = df["sc"].to_numpy().astype(float)
    ti = np.array([di.get(x, -1) for x in d])
    sj = np.array([si.get(x, -1) for x in s])
    ok = (ti >= 0) & (sj >= 0) & np.isfinite(v)
    m[ti[ok], sj[ok]] = v[ok]
    return apply_st_mask(m)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="r128_formula_explore.json")
    ap.add_argument("--out", default="r128_formula_harness.json")
    a = ap.parse_args()
    res = json.loads((OUT / a.inp).read_text(encoding="utf-8"))
    passed = res.get("passed_ic") or []
    nodes = rebuild_nodes(res["n_generated"], res.get("seed", fe.SEED))

    data = load()
    ret, dates = data["ret"], data["dates"]
    symbols = np.load(OUT / "_cache_symbols.npy")
    vol = vol_matrix(ret, 60)
    exp_dual = np.minimum(causal_ladder(data["breadth"], 0.65, 0.20),
                          causal_ladder(data["mom60"], 0.00, -0.10))

    out = {"round": "R128b", "prereg": "PREREG_FORMULA_EXPLORATION.md", "candidates": []}
    for i, p in enumerate(passed, start=1):
        node = nodes.get(p["ast"])
        if node is None:
            out["candidates"].append({"ast": p["ast"], "error": "ast_not_rebuilt"})
            continue
        sc = score_from_node(node, dates, symbols)
        r = run_candidate({"name": f"f{i:02d}", "desc": p["ast"], "score": sc,
                           "exposure": exp_dual}, data, vol)
        r.pop("is_daily_mean", None)
        r.pop("oos_daily_mean", None)
        r["ast"] = p["ast"]
        out["candidates"].append(r)
        print(f"f{i:02d} OOS {r['oos']['cagr']:7.2%} {r['oos']['calmar']:6.2f} "
              f"mdd {r['oos']['mdd']:7.2%} | {p['ast'][:70]}")

    (OUT / a.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
