#!/usr/bin/env python3
"""R20 / O-2：拆 D 段归因（宇宙差 / 数据代际差）。

A) 逐格对比：旧 panel_w20 vs 重建 ref_panel_rebuilt_w20（2020 全年，inner join 116086 行）
   → 每列 corr / 是否 unit 差 / 分类计数。
B) 结果拆解（2019-2026，同轴）：old = 旧数据+静态813；new813 = 新数据+静态813；PIT = 新数据+PIT 全池。
   → 数据代际差 = new813 − old；宇宙差 = PIT − new813。
C) D 段宇宙差：D 段 2010-2018 重建 panel 过滤到静态 813 → 重算 score → 重跑 dseg（vs 原 −2.87%）。
输出 out/r20_d_attribution.json
"""
# ruff: noqa: N812, RUF059
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parents[1]
PROJECT = HERE.parent
sys.path.insert(0, str(HERE / "scripts"))

OUT = HERE / "out"
FV = PROJECT / "data" / "factor_values"
OLD_PANEL = PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20"
REBUILT = OUT / "ref_panel_rebuilt_w20"
D_PANEL = OUT / "d_panel_w20"


def part_a() -> dict:
    o = pl.read_parquet(OLD_PANEL / "2020.parquet")
    r = pl.read_parquet(REBUILT / "2020.parquet")
    j = o.join(r, on=["symbol", "date"], how="inner", suffix="_r")
    cols = [c for c in o.columns if c not in ("symbol", "date")]
    cat = {"equal": 0, "corr>0.99": 0, "corr 0.9-0.99": 0, "corr 0.5-0.9": 0,
           "corr<0.5": 0, "nocmp": 0, "const": 0}
    unit_cols = []
    for c in cols:
        a = j[c].to_numpy().astype(float)
        b = j[f"{c}_r"].to_numpy().astype(float)
        both = np.isfinite(a) & np.isfinite(b)
        if both.sum() < 100:
            cat["nocmp"] += 1
            continue
        aa, bb = a[both], b[both]
        if np.abs(aa - bb).max() <= 1e-6:
            cat["equal"] += 1
            continue
        if aa.std() == 0 or bb.std() == 0:
            cat["const"] += 1
            continue
        cc = float(np.corrcoef(aa, bb)[0, 1])
        ma, mb = float(np.nanmedian(np.abs(aa))), float(np.nanmedian(np.abs(bb)))
        shift = float(np.nanmedian(aa) - np.nanmedian(bb))
        if (mb > 0 and (abs(ma / mb - 100) < 20 or abs(ma / mb - 0.01) < 0.002)) or abs(abs(shift) - 4.605) < 0.5:
            unit_cols.append({"col": c, "corr": round(cc, 4), "median_ratio": round(ma / mb, 4) if mb > 0 else None,
                              "median_shift": round(shift, 3)})
        if cc > 0.99:
            cat["corr>0.99"] += 1
        elif cc > 0.9:
            cat["corr 0.9-0.99"] += 1
        elif cc > 0.5:
            cat["corr 0.5-0.9"] += 1
        else:
            cat["corr<0.5"] += 1
    return {"year": 2020, "inner_join_rows": j.height, "n_cols": len(cols), "categories": cat,
            "unit_shift_cols": unit_cols,
            "note": "旧 panel 与重建 panel 在 2020 全年共同 (symbol,date) 上逐列对比；"
                    "corr>0.99 的 152 列也非逐值相等（max|Δ| 仍大）→ 差异不仅是单位，是整列数值漂移"}


def part_b() -> dict:
    """新数据 + 静态 813 → build_score → eval；与 old、PIT 对比。"""
    import build_score as bs
    import r5_confirm as rc
    import r17_d_backtest as R

    u813 = set(json.loads((PROJECT / "data" / "universe_813.json").read_text()))
    vdir = OUT / "variants_r20_813" / "panel_w20"
    if not vdir.is_dir() or len(list(vdir.glob("*.parquet"))) < 8:
        if vdir.exists():
            shutil.rmtree(vdir)
        vdir.mkdir(parents=True)
        for y in range(2019, 2027):
            d = pl.read_parquet(REBUILT / f"{y}.parquet")
            d.filter(pl.col("symbol").is_in(list(u813))).write_parquet(vdir / f"{y}.parquet")
    sc_path = OUT / "_score_r20_813_k25l120.npy"
    if not sc_path.exists():
        bs.VARIANT_DIR = OUT / "variants_r20_813"
        sys.argv = ["build_score", "--window", "20", "--k", "25", "--l", "120",
                    "--out", "_score_r20_813_k25l120.npy"]
        bs.main()

    od = np.load(OUT / "_cache_dates.npy")
    ret = np.load(OUT / "_cache_ret.npy")
    vol = R.stock_vol(ret, 60)
    rc.VOL = vol
    br, mom = R.load_gate(od)
    w = R.gate_w(br, mom)
    d = rc.eval_cfg(np.load(sc_path), w, ret, od, 50, "invvol", 0.0)
    return {"score": "_score_r20_813_k25l120.npy",
            "panel": "out/ref_panel_rebuilt_w20 过滤到 data/universe_813.json（新数据 + 静态 813）",
            "is_cagr": d["is_cagr"], "is_mdd": d["is_mdd"], "is_calmar": d["is_calmar"],
            "oos_cagr": d["oos_cagr"], "oos_mdd": d["oos_mdd"], "oos_calmar": d["oos_calmar"],
            "oos_sharpe": d["oos_sharpe"]}


def part_c() -> dict:
    """D 段：重建 panel 过滤到 813 → 重算 score → 重跑 dseg。"""
    import r17_d_backtest as R

    u813 = set(json.loads((PROJECT / "data" / "universe_813.json").read_text()))
    ddir = OUT / "d_panel_w20_813"
    if not ddir.is_dir() or len(list(ddir.glob("*.parquet"))) < 9:
        if ddir.exists():
            shutil.rmtree(ddir)
        ddir.mkdir(parents=True)
        for y in range(2010, 2019):
            df = pl.read_parquet(D_PANEL / f"{y}.parquet")
            df.filter(pl.col("symbol").is_in(list(u813))).write_parquet(ddir / f"{y}.parquet")

    dates, symbols = R.load_axes()
    close, mv = R.load_matrices(dates, symbols)
    orig = R.panel_files
    R.panel_files = lambda: sorted(ddir.glob("*.parquet")) + sorted(
        (PROJECT / "data" / "research" / "window_variants_20261212" / "panel_w20").glob("*.parquet"))
    try:
        score, factors, n_ic = R.compute_ic_score(dates, symbols, close, mv)
    finally:
        R.panel_files = orig
    br, mom = R.load_gate(dates)
    w = R.gate_w(br, mom)
    ret = np.full_like(close, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    vol = R.stock_vol(ret, 60)
    xret = np.where(np.isnan(ret), 0.0, ret)
    per = []
    for k in R.OFFSETS:
        wmat, cd = R.build_weight(score, k, R.M_POS, vol)
        port = (wmat * xret).sum(axis=1)
        port[cd] -= R.COST
        out = np.zeros_like(port)
        out[1:] = port[1:] * w[:-1]
        out = out - R.COST * np.abs(np.diff(np.r_[1.0, w]))
        per.append(R.metrics(out, dates, *R.DSEG))
    return {"panel": "out/d_panel_w20 过滤到 data/universe_813.json（重建 D 段 + 静态 813 宇宙）",
            "dseg": R.agg(per), "per_offset": per}


def main() -> int:
    t0 = time.time()
    out = {"round": "R20", "item": "O-2 拆 D 段归因（宇宙差 / 数据代际差）"}
    out["A_percell"] = part_a()
    print("[A] done", round(time.time() - t0, 1), flush=True)
    out["B_2019_2026_decomp"] = part_b()
    print("[B] done", round(time.time() - t0, 1), flush=True)
    out["C_d_universe"] = part_c()
    print("[C] done", round(time.time() - t0, 1), flush=True)

    old = {"is_cagr": 0.0949, "oos_cagr": 0.1554, "oos_mdd": -0.068, "oos_calmar": 2.2848}
    pit = {"is_cagr": 0.0128, "oos_cagr": 0.1227, "oos_mdd": -0.0667, "oos_calmar": 1.8388}
    b = out["B_2019_2026_decomp"]
    out["decomposition_2019_2026"] = {
        "A_old_static813": old, "B_new813": {k: b[k] for k in ("is_cagr", "oos_cagr", "oos_mdd", "oos_calmar")},
        "C_pit": pit,
        "data_generation_effect_oos_cagr": b["oos_cagr"] - old["oos_cagr"],
        "universe_effect_oos_cagr": pit["oos_cagr"] - b["oos_cagr"],
        "data_generation_effect_is_cagr": b["is_cagr"] - old["is_cagr"],
        "universe_effect_is_cagr": pit["is_cagr"] - b["is_cagr"],
    }
    out["verdict"] = (
        "数据不能「已排除」：2019-2026 旧→新（同静态 813）的 OOS CAGR 变化即「数据代际差」"
        f"{out['decomposition_2019_2026']['data_generation_effect_oos_cagr']*100:.2f}pp；"
        "再换成 PIT 全池是「宇宙差」"
        f"{out['decomposition_2019_2026']['universe_effect_oos_cagr']*100:.2f}pp。"
        "D 段 −2.87% 是在「新数据代际 + PIT 全池」口径下跑的，与旧 2019-2026 定稿不同口径 → "
        "D 段负值同时含 策略（选股腿）+ 市场（回撤）+ 数据代际/宇宙（口径）三类因素；"
        "用 813 过滤后的 D 段（C）给出宇宙差的影响。"
    )
    out["seconds"] = round(time.time() - t0, 1)
    (OUT / "r20_d_attribution.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    print(json.dumps({"B": out["B_2019_2026_decomp"]["oos_cagr"], "C_dseg": out["C_d_universe"]["dseg"],
                      "decomp": out["decomposition_2019_2026"]}, ensure_ascii=False)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
