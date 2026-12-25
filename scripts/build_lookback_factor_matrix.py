#!/usr/bin/env python3
"""构建 3/6/9/12 月回看的因子值矩阵 — data/research/factor_matrix/

对每个决策月 t, 对每个因子 f:
  ic_mean_{N}m = mean( 已结算月度 IC [t-N, t) , N∈{3,6,9,12} )
即"过去 N 个月该因子平均强度"(方向敏感)。固定落盘, 供多周期研究复用。

用法: python3 scripts/build_lookback_factor_matrix.py [--out DIR]
产物: data/research/factor_matrix/{lookback_matrix.parquet, manifest.json}
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
DEFAULT_IC = PROJ / "data/research/monthly_ic/monthly_ic_2015_2026.parquet"
DEFAULT_OUT = PROJ / "data/research/factor_matrix"
LOOKBACKS = [3, 6, 9, 12]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ic", default=str(DEFAULT_IC))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    icf = Path(args.ic)
    if not icf.exists():
        print(f"缺 IC 表: {icf}")
        return 1
    t0 = time.time()
    ic = pl.read_parquet(icf)
    print(f"IC 表: {ic.height} 行, {ic['factor'].n_unique()} 因子", flush=True)

    # 月度 pivot: month x factor -> ic
    icc = (ic.group_by(["factor", "month"])
             .agg(pl.col("ic").mean().alias("ic"))
             .sort(["month", "factor"]))
    months = icc["month"].unique().sort().to_list()
    wide = (icc.pivot(on="factor", index="month", values="ic",
                      aggregate_function="first", sort_columns=True)
              .sort("month"))
    F = [c for c in wide.columns if c != "month"]
    M = wide.select(F).to_numpy().astype(float)
    MON = np.array(months)
    midx = {m: i for i, m in enumerate(MON)}
    print(f"月份: {len(MON)} ({MON[0]} ~ {MON[-1]}), 因子: {len(F)}", flush=True)

    # 逐决策月计算 N 月回看均值
    rows = []
    for ti, m in enumerate(MON):
        rec = {"month": m}
        for N in LOOKBACKS:
            lo = max(0, ti - N)
            win = M[lo:ti]
            out = np.nanmean(win, axis=0) if len(win) > 0 else np.full(len(F), np.nan)
            rec[f"ic_mean_{N}m"] = out.tolist()
        rows.append(rec)

    # 转长表: (month, factor, ic_mean_3m, ic_mean_6m, ic_mean_9m, ic_mean_12m)
    parts = []
    for rec in rows:
        n = len(F)
        m = rec["month"]
        frame = pl.DataFrame({
            "month": [m] * n,
            "factor": F,
            **{f"ic_mean_{N}m": rec[f"ic_mean_{N}m"] for N in LOOKBACKS},
        })
        parts.append(frame)
    out_df = pl.concat(parts)
    print(f"长表: {out_df.shape}", flush=True)

    # 落盘
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "lookback_matrix.parquet"
    out_df = out_df.sort(["month", "factor"])
    out_df.write_parquet(out)
    manifest = {
        "source_ic": str(icf),
        "lookbacks": LOOKBACKS,
        "months": [str(m) for m in MON],
        "n_factors": len(F),
        "n_rows": out_df.height,
        "columns": ["month", "factor"] + [f"ic_mean_{N}m" for N in LOOKBACKS],
        "meaning": "ic_mean_Nm = 过去 N 个月已结算月度 IC 的均值(方向敏感)",
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"已写 {out} ({out.stat().st_size/1e6:.0f}MB), 耗时 {time.time()-t0:.1f}s", flush=True)
    print(f"manifest: {out_dir / 'manifest.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())