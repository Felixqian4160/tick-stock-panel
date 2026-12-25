#!/usr/bin/env python3
"""R16 前置 2：IS 选参的正面作用——在 IS↔OOS 相关 −0.345 下的可复核论证。

基于 out/r15_grid_rows.json（1350 组 6 维网格）。
检验三个候选机制：
  A. 过筛排除 IS 极差（IS 极差 / IS<0 / 最差 10%）
  B. IS 回撤约束（|IS MDD| 阈值）
  C. 排除断崖参数（IS 尖峰：邻域均值远低于自身 → 邻域不稳）
产物：out/r16_is_discipline.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def main() -> int:
    rows = json.loads((OUT / "r15_grid_rows.json").read_text(encoding="utf-8"))
    n = len(rows)
    isc = np.array([r["is"]["calmar"] if r["is"]["calmar"] is not None else np.nan for r in rows])
    oosc = np.array([r["oos"]["calmar"] if r["oos"]["calmar"] is not None else np.nan for r in rows])
    ism = np.array([r["is"]["mdd"] if r["is"]["mdd"] is not None else np.nan for r in rows])
    oosm = np.array([r["oos"]["mdd"] if r["oos"]["mdd"] is not None else np.nan for r in rows])
    ok = np.isfinite(isc) & np.isfinite(oosc)

    def stat(mask, name):
        m = ok & mask
        if m.sum() == 0:
            return {"name": name, "n": 0}
        return {"name": name, "n": int(m.sum()), "oos_calmar_mean": float(np.nanmean(oosc[m])),
                "oos_calmar_median": float(np.nanmedian(oosc[m])),
                "oos_calmar_neg_frac": float(np.mean(oosc[m] < 0)),
                "oos_mdd_worst": float(np.nanmin(oosm[m])),
                "oos_mdd_mean": float(np.nanmean(oosm[m]))}

    q10 = np.nanpercentile(isc[ok], 10)
    q90 = np.nanpercentile(isc[ok], 90)

    out = {"n_grid": n, "n_ok": int(ok.sum()),
           "corr_is_oos": float(np.corrcoef(isc[ok], oosc[ok])[0, 1]),
           "overall": stat(np.ones(n, bool), "all"),
           "A_filter": {
               "is_bottom10pct": stat(isc <= q10, "IS 最差 10%"),
               "is_top10pct": stat(isc >= q90, "IS 最好 10%"),
               "exclude_is_bottom10pct": stat(isc > q10, "排除 IS 最差 10%"),
               "is_calmar_neg": stat(isc < 0, "IS Calmar<0"),
               "is_calmar_pos": stat(isc >= 0, "IS Calmar>=0"),
               "q10": float(q10), "q90": float(q90),
           },
           "B_mdd": {
               "is_mdd_le15": stat(np.abs(ism) <= 0.15, "|IS MDD|<=15%"),
               "is_mdd_gt15": stat(np.abs(ism) > 0.15, "|IS MDD|>15%"),
               "corr_is_oos_mdd": float(np.corrcoef(ism[ok], oosm[ok])[0, 1]),
           }}

    # C. 断崖 / 尖峰：同维邻域（单步相邻）
    dims = ["K", "L", "M", "hold", "l1", "vol_target"]
    vals = {d: sorted({str(r[d]) for r in rows}) for d in dims}
    idx = {}
    for i, r in enumerate(rows):
        idx[tuple(str(r[d]) for d in dims)] = i
    neigh_mean = np.full(n, np.nan)
    for i, r in enumerate(rows):
        base = [str(r[d]) for d in dims]
        nn = []
        for j, d in enumerate(dims):
            vv = vals[d]
            k = vv.index(base[j])
            for kk in (k - 1, k + 1):
                if 0 <= kk < len(vv):
                    key = tuple(base[:j] + [vv[kk]] + base[j + 1:])  # noqa: RUF005
                    if key in idx and idx[key] != i:
                        nn.append(isc[idx[key]])
        if nn:
            neigh_mean[i] = float(np.nanmean(nn))
    excess = isc - neigh_mean
    spike = ok & (excess > 0.2)
    out["C_cliff"] = {
        "n_with_neighbors": int(np.isfinite(neigh_mean).sum()),
        "corr_excess_vs_oos": float(np.corrcoef(excess[ok & np.isfinite(excess)],
                                                 oosc[ok & np.isfinite(excess)])[0, 1]),
        "is_spike_vs_oos": stat(spike, "IS 尖峰（超出邻域均值>0.2）"),
        "non_spike": stat(ok & ~spike, "非尖峰"),
        "mean_excess": float(np.nanmean(excess)),
    }

    # D. 选择策略对照
    def _top(mask, k):
        m = np.where(mask, isc, -9)
        ii = np.argsort(-m)[:k]
        return float(np.mean(oosc[ii]))

    out["D_selection"] = {
        "random_expect": float(np.nanmean(oosc[ok])),
        "is_top1_oos": float(oosc[int(np.nanargmax(np.where(ok, isc, -9)))]),
        "is_top5_oos_mean": _top(ok, 5),
        "is_top10_oos_mean": _top(ok, 10),
        "is_bottom10_oos_mean": float(np.mean(oosc[np.argsort(np.where(ok, isc, 9))[:10]])),
    }
    (OUT / "r16_is_discipline.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print("corr", round(out["corr_is_oos"], 3))
    print("A bottom10", round(out["A_filter"]["is_bottom10pct"]["oos_calmar_mean"], 3),
          "exclude bottom10", round(out["A_filter"]["exclude_is_bottom10pct"]["oos_calmar_mean"], 3),
          "overall", round(out["overall"]["oos_calmar_mean"], 3))
    print("B mdd corr", round(out["B_mdd"]["corr_is_oos_mdd"], 3),
          "le15", round(out["B_mdd"]["is_mdd_le15"]["oos_calmar_mean"], 3),
          "gt15", round(out["B_mdd"]["is_mdd_gt15"]["oos_calmar_mean"], 3))
    print("C spike", out["C_cliff"]["is_spike_vs_oos"].get("n"), round(out["C_cliff"]["is_spike_vs_oos"].get("oos_calmar_mean", 0), 3),
          "non", round(out["C_cliff"]["non_spike"]["oos_calmar_mean"], 3),
          "corr excess", round(out["C_cliff"]["corr_excess_vs_oos"], 3))
    print("D", out["D_selection"])
    print("WROTE out/r16_is_discipline.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
