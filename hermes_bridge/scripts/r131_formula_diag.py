#!/usr/bin/env python3
"""R131 —— 公式组合探索诊断：63 条过 IC 门槛的公式 vs C00 基线分。

问题：三批 600 生成 → 63 过 IC 门槛 → 0 过 harness（最高 Calmar 0.83）。
诊断：这些公式的横截面分位与 C00 基线分有多相似？若高度相关 → 只是基线变体 → 解释了
「IC 过但 harness 不过」（同一信号，harness 选 top-50 的结果几乎相同，收益被基线主导）。

产物：out/r131_formula_diag.json
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r128_formula_explore as fe  # noqa: E402
import r128_formula_harness as fh  # noqa: E402
from r29_candidates import load  # noqa: E402

OUT = HERE / "out"
BATCHES = [("r128_formula_explore.json", 200), ("r129_formula_explore.json", 200),
           ("r130_formula_explore.json", 200)]


def daily_spearman(a: np.ndarray, b: np.ndarray) -> float:
    """逐日横截面 Spearman 的均值（两矩阵共同非空）。"""
    vals = []
    for t in range(a.shape[0]):
        m = np.isfinite(a[t]) & np.isfinite(b[t])
        if m.sum() < 30:
            continue
        ra = a[t][m].argsort().argsort().astype(float)
        rb = b[t][m].argsort().argsort().astype(float)
        if ra.std() == 0 or rb.std() == 0:
            continue
        vals.append(float(np.corrcoef(ra, rb)[0, 1]))
    return float(np.mean(vals)) if vals else float("nan")


def jaccard_top(a: np.ndarray, b: np.ndarray, k: int = 50) -> float:
    """每日 top-k 的 Jaccard 均值。"""
    vals = []
    for t in range(a.shape[0]):
        m = np.isfinite(a[t]) & np.isfinite(b[t])
        if m.sum() < k:
            continue
        ia = np.argsort(-a[t][m])[:k]
        ib = np.argsort(-b[t][m])[:k]
        inter = len(set(ia.tolist()) & set(ib.tolist()))
        vals.append(inter / (2 * k - inter))
    return float(np.mean(vals)) if vals else float("nan")


def main() -> int:
    data = load()
    dates, base = data["dates"], data["score"]
    symbols = np.load(OUT / "_cache_symbols.npy")

    rows = []
    for fn, _n in BATCHES:
        res = json.loads((OUT / fn).read_text(encoding="utf-8"))
        nodes = fh.rebuild_nodes(res["n_generated"], res.get("seed", fe.SEED))
        for p in res.get("passed_ic") or []:
            node = nodes.get(p["ast"])
            if node is None:
                continue
            sc = fh.score_from_node(node, dates, symbols)
            rho = daily_spearman(sc, base)
            jac = jaccard_top(sc, base)
            rows.append({"ast": p["ast"], "batch": fn.split("_")[0],
                         "ic_holdout": p.get("ic_holdout"), "rho_base": rho, "jaccard": jac})

    rhos = [r["rho_base"] for r in rows if r["rho_base"] == r["rho_base"]]
    jacs = [r["jaccard"] for r in rows if r["jaccard"] == r["jaccard"]]
    out = {"round": "R131", "n_formulas": len(rows),
           "rho_base_median": statistics.median(rhos) if rhos else None,
           "rho_base_mean": float(np.mean(rhos)) if rhos else None,
           "n_rho_gt_0.5": sum(1 for x in rhos if x > 0.5),
           "jaccard_median": statistics.median(jacs) if jacs else None,
           "rows": rows}
    (OUT / "r131_formula_diag.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False)[:500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
