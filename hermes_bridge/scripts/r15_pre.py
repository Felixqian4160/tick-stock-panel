#!/usr/bin/env python3
"""R15 前置四项遗留的裁定：
  1) IS↔OOS 相关 −0.345 的根因诊断（参数维度选错 vs IS/OOS 分布差异）+ IS 选参纪律是否成立
  2) 254 个 ≥3/5 相位配置的 OOS 分布 + 相位一致性与收益/回撤 trade-off
  3) 定稿配置是否在 beats_b 82 组里 + 统一「最优」口径
  4) ④ 代码砍半判据（本脚本只出数据；裁定文字写 ASSUMPTIONS.md）

⚠ 需要重算 R14 的 1350 组网格 rows（R14 json 未存 rows）。
产物：out/r15_pre.json、out/r15_grid_rows.json
用法：../backend/.venv/bin/python scripts/r15_pre.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
import r14_expanded_backtest as r14  # noqa: E402

OUT = HERE / "out"


def _rank(x):
    return np.argsort(np.argsort(x))


def _spearman(a, b):
    return float(np.corrcoef(_rank(a), _rank(b))[0, 1])


def main() -> int:
    dates, x, vol, br, mom = r14.load_core()
    bench = json.loads((OUT / "benchmark.json").read_text(encoding="utf-8"))
    b_oos = dict(bench["oos_mean"])
    b_oos["calmar"] = b_oos["cagr"] / abs(b_oos["mdd"])

    grid = r14.item_grid(x, vol, dates, br, mom, b_oos)
    rows = grid["rows"]

    slim = [{"K": r["K"], "L": r["L"], "M": r["M"], "hold": r["hold"], "l1": r["l1"],
             "vol_target": r["vol_target"], "is": r["is"], "oos": r["oos"],
             "n_phase_pass": r["n_phase_pass"], "beats_a": r.get("beats_a"),
             "beats_b": r.get("beats_b"), "dual_superior": r.get("dual_superior")}
            for r in rows]
    (OUT / "r15_grid_rows.json").write_text(json.dumps(slim, ensure_ascii=False),
                                            encoding="utf-8")

    isc = np.array([r["is"]["calmar"] if r["is"]["calmar"] is not None else np.nan for r in rows])
    oosc = np.array([r["oos"]["calmar"] if r["oos"]["calmar"] is not None else np.nan for r in rows])
    ok = np.isfinite(isc) & np.isfinite(oosc)

    # ── 1) IS↔OOS 相关诊断 ──
    pear = float(np.corrcoef(isc[ok], oosc[ok])[0, 1])
    spear = _spearman(isc[ok], oosc[ok])
    # 截尾后再看（是否为离群点驱动）
    lo, hi = np.percentile(isc[ok], [1, 99])
    m2 = ok & (isc >= lo) & (isc <= hi)
    pear_trim = float(np.corrcoef(isc[m2], oosc[m2])[0, 1])
    # 分维度：在固定 (K,L) 内、固定 (M,hold) 内的相关
    within = {}
    for kcol in ("K", "L", "M", "hold", "l1", "vol_target"):
        vals = sorted({str(r[kcol]) for r in rows})
        sub = []
        for v in vals:
            idx = np.array([str(r[kcol]) == v for r in rows])
            mm = ok & idx
            if mm.sum() >= 20:
                c = np.corrcoef(isc[mm], oosc[mm])[0, 1]
                sub.append(float(c))
        within[kcol] = {"median_within_group_corr": float(np.median(sub)) if sub else None,
                        "min": float(np.min(sub)) if sub else None,
                        "max": float(np.max(sub)) if sub else None,
                        "n_groups": len(sub)}
    # 分布差异：IS vs OOS 的均值/离散
    dist = {"is_mean_calmar": float(np.nanmean(isc)), "oos_mean_calmar": float(np.nanmean(oosc)),
            "is_std": float(np.nanstd(isc)), "oos_std": float(np.nanstd(oosc)),
            "is_median": float(np.nanmedian(isc)), "oos_median": float(np.nanmedian(oosc))}
    # 用「按 IS 排名分组」看 OOS：top-10 / 中位 / 末 10
    order = np.argsort(-np.where(ok, isc, -9))
    top_is = order[:10]
    bot_is = order[-10:]
    grp = {"top10_is_mean_oos_calmar": float(np.mean(oosc[top_is])),
           "bot10_is_mean_oos_calmar": float(np.mean(oosc[bot_is])),
           "top10_is_mean_is_calmar": float(np.mean(isc[top_is])),
           "random_expect_oos_calmar": float(np.mean(oosc[ok]))}
    # 极端配置画像对比
    b_is = grid["best_by_is"]
    b_oos_ = grid["best_by_oos"]
    prof = {"best_is": {k: b_is[k] for k in ("K", "L", "M", "hold", "l1", "vol_target")},
            "best_is_is": b_is["is"], "best_is_oos": b_is["oos"],
            "best_oos": {k: b_oos_[k] for k in ("K", "L", "M", "hold", "l1", "vol_target")},
            "best_oos_is": b_oos_["is"], "best_oos_oos": b_oos_["oos"]}
    # OOS 横截面均值 vs IS：各维度条件均值差（哪一维在 IS/OOS 间翻转）
    dim_shift = {}
    for kcol in ("K", "L", "M", "hold", "l1", "vol_target"):
        vals = sorted({str(r[kcol]) for r in rows})
        mv = {}
        for v in vals:
            idx = np.array([str(r[kcol]) == v for r in rows])
            mv[v] = {"is": float(np.nanmean(isc[idx])), "oos": float(np.nanmean(oosc[idx]))}
        dim_shift[kcol] = mv

    pre1 = {
        "pearson": pear, "spearman": spear, "pearson_trim_1_99": pear_trim,
        "within_group_corr": within, "dist": dist, "top_bottom_is_groups": grp,
        "profiles": prof, "dim_shift": dim_shift,
    }

    # ── 2) 254 个 ≥3/5 相位配置 ──
    ge3 = [r for r in rows if r["n_phase_pass"] >= 3]
    oos_c = np.array([r["oos"]["calmar"] or -9 for r in ge3])
    oos_g = np.array([r["oos"]["cagr"] for r in ge3])
    oos_m = np.array([r["oos"]["mdd"] for r in ge3])
    all_oos_c = oosc[ok]
    all_oos_g = np.array([r["oos"]["cagr"] for r in rows])
    base_row = next(r for r in rows if r["K"] == "K25" and r["L"] == "L120" and r["M"] == 50
                    and r["hold"] == 20 and r["l1"] == 0.30 and r["vol_target"] is None)
    pre2 = {
        "n_ge3": len(ge3),
        "ge3_oos_calmar": {"median": float(np.median(oos_c)), "p25": float(np.percentile(oos_c, 25)),
                           "p75": float(np.percentile(oos_c, 75)), "max": float(oos_c.max()),
                           "min": float(oos_c.min())},
        "ge3_oos_cagr": {"median": float(np.median(oos_g)), "max": float(oos_g.max()),
                         "min": float(oos_g.min())},
        "ge3_oos_mdd_worst": float(oos_m.min()),
        "all_grid_oos_calmar_median": float(np.median(all_oos_c)),
        "all_grid_oos_cagr_median": float(np.median(all_oos_g)),
        "baseline_row": {"K": base_row["K"], "L": base_row["L"], "M": base_row["M"],
                         "hold": base_row["hold"], "l1": base_row["l1"],
                         "n_phase_pass": base_row["n_phase_pass"],
                         "is": base_row["is"], "oos": base_row["oos"]},
        "ge3_with_oos_calmar_ge_baseline": int(sum(1 for r in ge3
                                                   if (r["oos"]["calmar"] or 0) >= 2.2806)),
        "ge3_with_oos_cagr_ge_baseline": int(sum(1 for r in ge3
                                                 if (r["oos"]["cagr"] or 0) >= 0.1551)),
        "ge3_with_oos_calmar_ge_baseline_detail": [
            {"K": r["K"], "L": r["L"], "M": r["M"], "hold": r["hold"], "l1": r["l1"],
             "vol_target": r["vol_target"], "n_phase_pass": r["n_phase_pass"],
             "is": r["is"], "oos": r["oos"]}
            for r in ge3 if (r["oos"]["calmar"] or 0) >= 2.2806][:20],
        "max_n_phase_pass_configs": [
            {"K": r["K"], "L": r["L"], "M": r["M"], "hold": r["hold"], "l1": r["l1"],
             "vol_target": r["vol_target"], "n_phase_pass": r["n_phase_pass"],
             "is": r["is"], "oos": r["oos"]}
            for r in rows if r["n_phase_pass"] == 5][:10],
    }

    # ── 3) 定稿 vs beats_b 82 组 ──
    n_b = sum(1 for r in rows if r.get("beats_b"))
    base_rank_oos = int(np.sum(oosc > (base_row["oos"]["calmar"] or -9))) + 1
    base_rank_is = int(np.sum(isc > (base_row["is"]["calmar"] or -9))) + 1
    pre3 = {
        "n_beats_a": sum(1 for r in rows if r.get("beats_a")),
        "n_beats_b": n_b,
        "n_dual_superior": sum(1 for r in rows if r.get("dual_superior")),
        "baseline_row_flags": {"beats_a": base_row.get("beats_a"),
                               "beats_b": base_row.get("beats_b"),
                               "dual_superior": base_row.get("dual_superior")},
        "baseline_in_beats_b": bool(base_row.get("beats_b")),
        "baseline_rank_by_oos_calmar_in_grid": base_rank_oos,
        "baseline_rank_by_is_calmar_in_grid": base_rank_is,
        "n_rows_oos_calmar_gt_baseline": base_rank_oos - 1,
        "beats_b_but_not_baseline": sum(1 for r in rows if r.get("beats_b")
                                        and not (r["K"] == base_row["K"] and r["L"] == base_row["L"]
                                                 and r["M"] == base_row["M"]
                                                 and r["hold"] == base_row["hold"]
                                                 and r["l1"] == base_row["l1"]
                                                 and r["vol_target"] == base_row["vol_target"])),
        "baseline_oos": base_row["oos"], "baseline_is": base_row["is"],
    }

    # ── 4) 代码行数（供 ④ 裁定）──
    def _lines(d):
        return sum(sum(1 for _ in p.open("rb")) for p in (HERE / d).rglob("*.py")
                   if "__pycache__" not in str(p))
    pre4 = {"bridge": _lines("bridge"), "scripts": _lines("scripts"), "tests": _lines("tests"),
            "total": _lines("bridge") + _lines("scripts") + _lines("tests"),
            "baseline_total": 12484, "target": 6242}

    res = {"pre1_is_oos_corr": pre1, "pre2_phase_ge3": pre2,
           "pre3_baseline_beats_b": pre3, "pre4_code_lines": pre4}
    (OUT / "r15_pre.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=float),
                                      encoding="utf-8")
    print("corr pearson", round(pear, 3), "spearman", round(spear, 3), "trim", round(pear_trim, 3))
    print("within medians", {k: round(v["median_within_group_corr"], 3) if v["median_within_group_corr"]
                             else None for k, v in within.items()})
    print("pre2 ge3", len(ge3), "median oos calmar", round(float(np.median(oos_c)), 3),
          ">=baseline", pre2["ge3_with_oos_calmar_ge_baseline"])
    print("pre3 baseline beats_b", pre3["baseline_in_beats_b"],
          "rank oos", base_rank_oos, "rank is", base_rank_is)
    print("pre4", pre4)
    print("WROTE out/r15_pre.json + out/r15_grid_rows.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
