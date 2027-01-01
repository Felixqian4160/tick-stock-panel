#!/usr/bin/env python3
"""R20 / O-3：用 PIT 口径（PIT panel 的 9 个 (K,L) score + PIT gate）统一重跑 1350 网格。

- 数据轴：1927 日（2019-01-02~2026-12-11），1337 symbols（_cache_*）。
- score：out/_score_r20_pit_k{K}l{L}.npy（build_score on PIT panel out/unified_variants/panel_w20）。
- gate：R.load_gate(od) 从当前 factor_values（PIT 过滤）现算 breadth / mom60（不再用 R5 缓存的旧 gate）。
输出 out/r20_grid_rerun.json。
"""
# ruff: noqa: N806, N812
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

import audit_r7 as a  # noqa: E402
import r5_confirm as rc  # noqa: E402
import r14_expanded_backtest as r14  # noqa: E402
import r17_d_backtest as R  # noqa: E402

OUT = HERE / "out"
COMBOS = [(k, ll) for k in (15, 25, 35) for ll in (60, 120, 250)]


def cal(r, w):
    v = r[w].get("calmar")
    return v if v is not None else -9.0


def main() -> int:
    t0 = time.time()
    od = np.load(OUT / "_cache_dates.npy")
    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    ret = np.load(OUT / "_cache_ret.npy")
    assert ret.shape == (od.size, len(syms)), ret.shape
    vol = R.stock_vol(ret, 60)
    rc.VOL = vol
    x = a.prepare_ret(ret)
    # PIT gate（因子值现算）
    br, mom = R.load_gate(od)
    w_pit = R.gate_w(br, mom)
    # 旧 gate（R5 缓存）对比
    raw_old = np.load(OUT / "_r5_breadth_raw.npy")
    b20o, momo = rc.build_ctx(od, raw_old)
    w_old = rc.gate_dual(b20o, momo)
    gate_diff = int((np.abs(w_pit - w_old) > 1e-12).sum())

    scores = {kl: np.load(OUT / f"_score_r20_pit_k{kl[0]}l{kl[1]}.npy") for kl in COMBOS}
    for kl, sc in scores.items():
        assert sc.shape == ret.shape, (kl, sc.shape)

    rows: list[dict] = []
    for (K, L) in COMBOS:
        rows += r14._grid_one(scores[(K, L)], x, vol, od, br, mom, (f"K{K}", f"L{L}"), None)
        print(f"  grid K{K} L{L} -> {len(rows)} rows {round(time.time()-t0,1)}s", flush=True)

    def _key(r):
        return {"K": r["K"], "L": r["L"], "M": r["M"], "hold": r["hold"],
                "l1": r["l1"], "vt": r["vol_target"]}

    best_is = max(rows, key=lambda r: cal(r, "is"))
    best_oos = max(rows, key=lambda r: cal(r, "oos"))
    sub225 = [r for r in rows if abs(r["l1"] - 0.30) < 1e-9 and r["vol_target"] is None]
    best_is_225 = max(sub225, key=lambda r: cal(r, "is"))
    base = next(r for r in rows if r["K"] == "K25" and r["L"] == "L120" and r["M"] == 50
                and r["hold"] == 20 and abs(r["l1"] - 0.30) < 1e-9 and r["vol_target"] is None)

    rows_sorted = sorted(rows, key=lambda r: -cal(r, "is"))
    rank_base = 1 + sum(1 for r in rows if cal(r, "is") > cal(base, "is"))
    top5 = [{"config": _key(r), "is_calmar": cal(r, "is"), "is_cagr": r["is"]["cagr"],
             "oos_cagr": r["oos"]["cagr"], "oos_calmar": cal(r, "oos")} for r in rows_sorted[:5]]

    out = {
        "round": "R20",
        "item": "O-3 用 PIT 口径统一重跑 1350 网格（9 个 PIT score + PIT gate）",
        "caliber": {
            "axis": "1927 日 2019-01-02~2026-12-11，1337 symbols（_cache_*）",
            "is": list(r14.IS), "oos": list(r14.OOS),
            "scores": "out/_score_r20_pit_k{K}l{L}.npy（PIT panel out/unified_variants/panel_w20，build_score lag=21, universe=150）",
            "gate": "R.load_gate(od) 从当前 factor_values（PIT）现算 breadth/mom60（替代 R5 缓存旧 gate）",
            "grid": "1350 组 = K{15,25,35} × L{60,120,250} × M{20,30,40,50,60} × hold{10,15,20,25,30} × l1{0.15,0.30,0.50} × vt{None,0.20}",
            "gate_diff_days_vs_old": gate_diff,
        },
        "baseline_pit": {"config": _key(base), "is": base["is"], "oos": base["oos"]},
        "baseline_is_rank_of_1350": rank_base,
        "baseline_is_percentile": 1.0 - (rank_base - 1) / len(rows),
        "top5_by_is_1350": top5,
        "best_by_is_1350": {"config": _key(best_is), "is": best_is["is"], "oos": best_is["oos"]},
        "best_by_is_225_l1_030_vt_None": {"config": _key(best_is_225), "is": best_is_225["is"],
                                         "oos": best_is_225["oos"]},
        "best_by_oos_1350": {"config": _key(best_oos), "is": best_oos["is"], "oos": best_oos["oos"]},
        "old_reference": {
            "r14_best_by_is_old_caliber": {"K": "K35", "L": "L60", "M": 30, "hold": 20,
                                           "l1": 0.15, "vt": 0.2,
                                           "is_calmar": 1.0533748831001732,
                                           "note": "旧口径（静态 813 panel + 旧 score + 旧 gate）"},
            "r18_best_by_is_full_axis": "K35 L120 M40 hold30 l1 0.5 vt None (is_calmar 0.862)",
            "r18_baseline_rank_full_axis": 584,
        },
        "n_rows": len(rows),
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "r20_grid_rerun.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("baseline_pit", "baseline_is_rank_of_1350",
                                          "best_by_is_1350")}, ensure_ascii=False)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
