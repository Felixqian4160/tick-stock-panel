#!/usr/bin/env python3
"""R132 —— 63 条过 IC 门槛公式的「上尾超额」扫描（R131 待验证项）。

对每条公式在 OOS（2025-01-01~2026-12-11）：
  - 每日按公式分取 top-50，用 harness 的 ret 矩阵算 20 日前瞻平均收益
  - 与全池（公式分非空的全部标的）20 日前瞻平均收益比较 → excess = top50 − all
输出：excess 分布、excess>0 的条数、与 IC 的关系。

产物：out/r132_top_excess_scan.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import r128_formula_explore as fe  # noqa: E402
import r128_formula_harness as fh  # noqa: E402
from r29_candidates import load  # noqa: E402

OUT = HERE / "out"
BATCHES = ["r128_formula_explore.json", "r129_formula_explore.json", "r130_formula_explore.json"]


def excess_scan(sc: np.ndarray, ret: np.ndarray, dates: np.ndarray, k: int = 50) -> dict:
    x = np.nan_to_num(ret, nan=0.0)
    lo, hi = "2025-01-01", "2026-12-11"
    tops, alls = [], []
    n = len(dates)
    for t in range(n - 21):
        if not (lo <= dates[t] <= hi):
            continue
        row = sc[t]
        ok = np.flatnonzero(~np.isnan(row))
        if ok.size < k + 10:
            continue
        o = ok[np.argsort(-row[ok])][:k]
        fwd = np.prod(1.0 + x[t + 1:t + 21], axis=0) - 1.0
        tops.append(float(fwd[o].mean()))
        alls.append(float(fwd[ok].mean()))
    if not tops:
        return {"n_days": 0}
    tops_a, alls_a = np.array(tops), np.array(alls)
    return {"n_days": len(tops), "top_mean": float(tops_a.mean()),
            "all_mean": float(alls_a.mean()),
            "excess": float(tops_a.mean() - alls_a.mean()),
            "excess_t": float((tops_a - alls_a).mean() / ((tops_a - alls_a).std(ddof=1) / np.sqrt(len(tops)))
                              if len(tops) > 2 and (tops_a - alls_a).std(ddof=1) > 0 else float("nan"))}


def main() -> int:
    data = load()
    dates, ret = data["dates"], data["ret"]
    symbols = np.load(OUT / "_cache_symbols.npy")

    rows = []
    for fn in BATCHES:
        res = json.loads((OUT / fn).read_text(encoding="utf-8"))
        nodes = fh.rebuild_nodes(res["n_generated"], res.get("seed", fe.SEED))
        for p in res.get("passed_ic") or []:
            node = nodes.get(p["ast"])
            if node is None:
                continue
            sc = fh.score_from_node(node, dates, symbols)
            e = excess_scan(sc, ret, dates)
            rows.append({"ast": p["ast"], "batch": fn.split("_")[0],
                         "ic_holdout": p.get("ic_holdout"), **e})

    exc = [r["excess"] for r in rows if r.get("excess") == r.get("excess")]
    out = {"round": "R132", "n_formulas": len(rows),
           "n_excess_pos": sum(1 for x in exc if x > 0),
           "n_excess_neg": sum(1 for x in exc if x < 0),
           "excess_median": float(np.median(exc)) if exc else None,
           "excess_mean": float(np.mean(exc)) if exc else None,
           "rows": rows}
    (OUT / "r132_top_excess_scan.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False)[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
