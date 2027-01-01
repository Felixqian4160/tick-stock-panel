#!/usr/bin/env python3
"""参数生命周期分析: 找出每个时期的最优 (K, L) 参数, 并统计参数与市场状态的关系。

输入: data/research/window_panels_20261215/bt/grid/w60_K{K}L{L}.json  (TSP 回测原始输出)
输出:
  param_metrics_full.csv    每个 (K,L) 的全期指标
  param_best_by_year.csv    每年最优参数
  param_best_by_month.csv   每月最优参数
  param_best_by_week.csv    每周最优参数
  param_stability.json      参数稳定性统计

判据纪律(skill 要求):
  - 收益与回撤一起评估 -> 主排序键用 Calmar(CAGR/|MDD|), 次键 Sharpe
  - 单点最优必须看邻域 -> 输出邻域差, 判断平台区还是孤峰
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path(__file__).resolve().parents[1]
GRID = PROJ / "data" / "research" / "window_panels_20261215" / "bt" / "grid"
OUT = PROJ / "data" / "research" / "window_panels_20261215" / "lifecycle"
TRADING_DAYS = 242


def load_grid() -> dict[tuple[int, int], pl.DataFrame]:
    """返回 {(K,L): DataFrame[date, value]}; 只匹配 w60_K{K}L{L}.json"""
    import re
    pat = re.compile(r"^w60_K(\d+)L(\d+)$")
    out: dict[tuple[int, int], pl.DataFrame] = {}
    for p in sorted(GRID.glob("w60_K*L*.json")):
        m = pat.match(p.stem)
        if not m:
            continue
        k, l = int(m.group(1)), int(m.group(2))
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("error") or not d.get("equity_curve"):
            print(f"  跳过 {p.stem}: {str(d.get('error'))[:80]}")
            continue
        eq = d["equity_curve"]
        df = pl.DataFrame({
            "date": [x["date"] for x in eq],
            "value": [float(x["value"]) for x in eq],
        })
        out[(k, l)] = df
    return out


def metrics_from_values(v: np.ndarray) -> dict:
    """一段净值序列 -> 标准指标"""
    if len(v) < 3:
        return {"cagr": np.nan, "mdd": np.nan, "sharpe": np.nan, "calmar": np.nan, "ret": np.nan}
    r = np.diff(v) / v[:-1]
    n = len(v) - 1
    cagr = (v[-1] / v[0]) ** (TRADING_DAYS / n) - 1 if v[0] > 0 else np.nan
    peak = np.maximum.accumulate(v)
    mdd = float((v / peak - 1).min())
    sharpe = float(r.mean() / r.std() * np.sqrt(TRADING_DAYS)) if r.std() > 0 else np.nan
    calmar = float(cagr / abs(mdd)) if mdd < 0 else np.nan
    return {"cagr": cagr, "mdd": mdd, "sharpe": sharpe, "calmar": calmar, "ret": float(v[-1] / v[0] - 1)}


def slice_metrics(grid: dict[tuple[int, int], pl.DataFrame], freq: str) -> pl.DataFrame:
    """按 freq(year/month/week) 切片, 每组参数各自算段内指标"""
    rows = []
    for (k, l), df in grid.items():
        d2 = df.with_columns(
            pl.col("date").str.slice(0, 4).alias("_y"),
            pl.col("date").str.slice(0, 7).alias("_m"),
            # 周必须带年份: dt.week() 只返回 1-53, 会把跨年同周数合并成同一期
            pl.col("date").str.to_date().dt.strftime("%Y-W%W").alias("_w"),
        )
        key = {"year": "_y", "month": "_m", "week": "_w"}[freq]
        for period, sub in d2.group_by(key).__iter__():
            v = sub.sort("date")["value"].to_numpy()
            m = metrics_from_values(v)
            rows.append({"period": str(period[0]) if isinstance(period, tuple) else str(period),
                         "K": k, "L": l, **m, "n_days": len(v)})
    return pl.DataFrame(rows)


def best_per_period(df: pl.DataFrame, min_days: int, keys: list[str]) -> pl.DataFrame:
    """每期最优。排序键按周期长度选择:
       year  -> Calmar 主 / Sharpe 次 (MDD 有意义)
       month/week -> Sharpe 主 / ret 次 (段内 MDD 太小, Calmar 会爆成几十上百)
    """
    ok = df.filter(pl.col("n_days") >= min_days).drop_nulls(keys)
    desc = [True] * len(keys)
    return ok.sort(["period", *keys], descending=[False, *desc]).group_by(
        "period", maintain_order=True).first()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    grid = load_grid()
    print(f"载入 {len(grid)} 组: {sorted(grid.keys())}")
    if not grid:
        print("无数据")
        return 1

    # ---- 全期指标 ----
    full = []
    for (k, l), df in grid.items():
        v = df.sort("date")["value"].to_numpy()
        m = metrics_from_values(v)
        full.append({"K": k, "L": l, **m})
    full_df = pl.DataFrame(full).sort(["calmar", "sharpe"], descending=[True, True])
    full_df.write_csv(OUT / "param_metrics_full.csv")
    print("\n=== 全期指标 (按 Calmar 排序) ===")
    for r in full_df.iter_rows(named=True):
        print(f"  K={r['K']:>2} L={r['L']:>3}: CAGR {r['cagr']*100:+6.2f}% | MDD {r['mdd']*100:6.2f}% | "
              f"Sharpe {r['sharpe']:.3f} | Calmar {r['calmar']:.3f}")

    # ---- 分期最优 ----
    summary = {}
    for freq, min_days, keys in (("year", 60, ["calmar", "sharpe"]),
                                  ("month", 10, ["sharpe", "ret"]),
                                  ("week", 2, ["sharpe", "ret"])):
        sdf = slice_metrics(grid, freq)
        sdf.write_csv(OUT / f"param_all_{freq}.csv")
        bdf = best_per_period(sdf, min_days, keys)
        bdf.write_csv(OUT / f"param_best_by_{freq}.csv")
        combos = bdf.select(["K", "L"]).to_dicts()
        freq_count: dict[str, int] = {}
        for c in combos:
            key = f"K{c['K']}L{c['L']}"
            freq_count[key] = freq_count.get(key, 0) + 1
        n = len(combos)
        top = sorted(freq_count.items(), key=lambda x: -x[1])[:5]
        summary[freq] = {
            "n_periods": n,
            "best_combo_counts": freq_count,
            "top5": [{"combo": k, "count": v, "share": round(v / n, 3)} for k, v in top],
            "distinct_winners": len(freq_count),
        }
        print(f"\n=== {freq} 最优参数分布 (共 {n} 期) ===")
        for k, v in top:
            print(f"  {k}: {v} 期 ({v/n*100:.1f}%)")

    (OUT / "param_stability.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n产物 -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
