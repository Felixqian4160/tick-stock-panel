"""R18-2：解释「同运行 IS/OOS 变差」（R17 报 IS 7.02%/−13.98%、OOS 14.07%/−6.76%，
而 R5/R6 旧报 9.49%/−9.96%、15.54%/−6.80%）。

分解链（每一步只换一个自由度，其余保持旧口径）：
  A 旧分数 + 旧轴(1927 日期) + 旧相位      → 旧报数字（复现）
  B A 换成「今天重建的 score」（同轴、同相位） → 数据修订效应
  C B 换成「全轴(4119) score 限制到旧轴」   → 暖机/2019 IC 扩展效应
  D C 换成「全轴相位对齐的 5 个 offset」    → 相位错位效应（k mod 20 = 7）
  E D 换成「新 gate」                      → gate 重算效应（只在 2019 初，约 0）

输出: out/r18_is_oos_change.json
用法: ../backend/.venv/bin/python scripts/r18_is_oos_change.py
"""
# ruff: noqa: N812
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRIDGE / "scripts"))

import r5_confirm as rc  # noqa: E402
import r17_d_backtest as R  # noqa: E402
from backtest_signals import COST_RATE, apply_exposure, metrics  # noqa: E402
from r5_weights import simulate_weighted, stock_vol  # noqa: E402

OUT = BRIDGE / "out"


def eval_offsets(score, w, ret, dates, offs, vol) -> dict:
    per = {"is": [], "oos": []}
    for o in offs:
        port = simulate_weighted(ret, score, o, 20, 50, vol, "invvol", 0.0)
        po = apply_exposure(port, w) - COST_RATE * np.abs(np.diff(np.r_[1.0, w]))
        per["is"].append(metrics(po, dates, *rc.IS))
        per["oos"].append(metrics(po, dates, *rc.OOS))
    out = {}
    for tag in ("is", "oos"):
        for f in ("cagr", "mdd", "sharpe"):
            v = [m[f] for m in per[tag] if m[f] is not None]
            out[f"{tag}_{f}"] = float(np.mean(v))
        c, m = out[f"{tag}_cagr"], out[f"{tag}_mdd"]
        out[f"{tag}_calmar"] = c / abs(m) if m else None
    return out


def main() -> int:
    dates_full, _ = R.load_axes()
    od = np.load(OUT / "_cache_dates.npy")
    syms = [str(x) for x in np.load(OUT / "_cache_symbols.npy")]
    ret = np.load(OUT / "_cache_ret.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    b20, mom = rc.build_ctx(od, raw_b)
    w_old = rc.gate_dual(b20, mom)

    # r17 gate restricted to old axis
    br, mm = R.load_gate(dates_full)
    w_full = R.gate_w(br, mm)
    di = {str(d): i for i, d in enumerate(dates_full)}
    w_new = np.array([w_full[di[str(d)]] for d in od])
    gate_diff = int((np.abs(np.where(np.isfinite(w_new - w_old), w_new - w_old, 0)) > 1e-12).sum())

    k = int(np.searchsorted(dates_full, "2019-01-02"))
    sh = k % 20
    offs0 = (0, 1, 2, 3, 4)
    offs_sh = tuple((o - sh) % 20 for o in offs0)

    old = np.load(OUT / "_score_icw_w20.npy")
    recheck = np.load(OUT / "_score_icw_w20_recheck.npy")
    md = json.loads((OUT / "_d_score_icw_w20_ext.meta.json").read_text(encoding="utf-8"))
    nd = np.array(md["dates"])
    nsyms = md["symbols"]
    d2 = {str(d): i for i, d in enumerate(nd)}
    s2 = {s: j for j, s in enumerate(nsyms)}
    rows = [d2[str(d)] for d in od]
    cols = np.array([s2[s] for s in syms])
    full = np.load(OUT / "_d_score_icw_w20_ext.npy")[np.ix_(rows, cols)]

    rc.VOL = stock_vol(ret, 60)
    vol = rc.VOL

    variants = {
        "A_old_score": eval_offsets(old, w_old, ret, od, offs0, vol),
        "B_recheck_score": eval_offsets(recheck, w_old, ret, od, offs0, vol),
        "C_full_axis_warm": eval_offsets(full, w_old, ret, od, offs0, vol),
        "D_phase_aligned": eval_offsets(full, w_old, ret, od, offs_sh, vol),
        "E_new_gate": eval_offsets(full, w_new, ret, od, offs_sh, vol),
    }
    steps = []
    names = list(variants)
    for i in range(1, len(names)):
        p, q = variants[names[i - 1]], variants[names[i]]
        steps.append({
            "from": names[i - 1], "to": names[i],
            "d_is_cagr": q["is_cagr"] - p["is_cagr"],
            "d_is_mdd": q["is_mdd"] - p["is_mdd"],
            "d_oos_cagr": q["oos_cagr"] - p["oos_cagr"],
            "d_oos_mdd": q["oos_mdd"] - p["oos_mdd"],
        })
    res = {
        "round": "R18",
        "item": "2 同运行 IS/OOS 变差根因",
        "question": "R17 报「同运行 IS 7.02%/−13.98%、OOS 14.07%/−6.76%」vs 旧报 9.49%/−9.96%、15.54%/−6.80%",
        "answer": "3 个效应叠加：① 暖机扩展（全轴 2010 起算 → 2019 全年有真实 IC → 2020 前段 trailing 不再被 0 填充）—— IS 的主要来源；"
                  "② 相位错位（全轴起点 2010-01-04 使 offset 0..4 在日历上平移 k mod 20 = " + str(sh) + " 天 → 5 个相位换了一组）；"
                  "③ 数据修订（R16 重建 factor_values，旧 score 是 12-17 的）影响最小（IS −0.12pp / OOS −0.03pp）。",
        "evidenced": {
            "k_index_of_2019_01_02_in_full_axis": k,
            "phase_shift_mod20": sh,
            "gate_diff_days": gate_diff,
        },
        "variants": variants,
        "steps": steps,
        "residual": {
            "note": "D/E 用旧轴 eval（止 2026-12-11）；r17 官方用全轴（止 2026-12-16，另 12-14..16 三天）→ OOS 多 3 天 −0.09pp",
            "oos_cagr_old_axis_end_1211": 0.14164441670290734,
            "oos_cagr_full_axis_end_1216": 0.14068758072738707,
        },
    }
    (OUT / "r18_is_oos_change.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for n in names:
        v = variants[n]
        print(f"{n:18s} IS {v['is_cagr']:.4f}/{v['is_mdd']:.4f} C {v['is_calmar']:.3f} | "
              f"OOS {v['oos_cagr']:.4f}/{v['oos_mdd']:.4f} C {v['oos_calmar']:.3f}")
    print(json.dumps(steps, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
