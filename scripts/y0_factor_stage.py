"""Y0: 因子阶段识别 — 用滚动 IC 序列识别蓄势/爆发/颓废阶段，验证延后确认。"""
import json
import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
FD = PROJ / "data/research/multiperiod_funnel_20261121"
ICT = PROJ / "data/research/monthly_ic/monthly_ic_panel_495_2014_2026_full_data.parquet"
K12 = FD / "l3_opt_thr07_k12_pools_2014_2026_full_data.json"

# 阶段定义（用已发生的 IC，不预测）
# 蓄势 buildup: 滚动 6 月 IC 均值弱但在改善（近3月 > 前3月）
# 爆发 burst:   滚动 6 月 IC 均值强（>= 该因子历史 IC 的 70 分位）且近 3 月仍强
# 颓废 decay:   滚动 6 月 IC 均值弱且在恶化
WIN = 6          # 滚动窗口（月）
TREND_WIN = 3    # 改善判定窗口

def classify(series: np.ndarray) -> np.ndarray:
    """返回每个月的阶段标签（用 t 及之前的数据，即延后确认）。"""
    n = len(series)
    labels = np.array(["na"] * n, dtype=object)
    for i in range(n):
        if i < WIN - 1:
            continue
        win = series[i - WIN + 1: i + 1]
        win = win[np.isfinite(win)]
        if len(win) < 4:
            continue
        mu = float(np.mean(win))
        # 该因子截至当前的历史 |IC| p70
        seen = np.abs(series[: i + 1])
        seen = seen[np.isfinite(seen)]
        p70 = float(np.percentile(seen, 70)) if len(seen) > 5 else np.inf
        # 近 3 月 vs 前 3 月（改善判定）
        recent = series[max(0, i - TREND_WIN + 1): i + 1]
        prior = series[max(0, i - 2 * TREND_WIN + 1): max(0, i - TREND_WIN + 1)]
        r = np.nanmean(recent) if len(recent) else np.nan
        p = np.nanmean(prior) if len(prior) else np.nan
        improving = bool(np.isfinite(r) and np.isfinite(p) and (r > p))
        strong = abs(mu) >= p70
        # 四个分支覆盖全部有效月（不再留 na）
        if strong and mu > 0:
            labels[i] = "burst"       # 爆发：强且仍正
        elif strong and mu < 0:
            labels[i] = "burst_rev"   # 强但方向已反（因子失效）
        elif improving:
            labels[i] = "buildup"     # 蓄势：弱但在改善
        else:
            labels[i] = "decay"       # 颓废：弱且在恶化
    return labels

def main():
    ic = pl.read_parquet(ICT)
    pools = json.loads(K12.read_text())
    all_factors = set()
    for y, pool in pools.items():
        all_factors |= set(pool.keys())
    print(f"K12 池因子并集: {len(all_factors)}")

    months = sorted(ic["month"].unique().to_list())
    midx = {m: i for i, m in enumerate(months)}
    print(f"月份: {months[0]} ~ {months[-1]} ({len(months)})")

    # 每个因子的 IC 序列
    out_rows = []
    stage_counts = {"buildup": 0, "burst": 0, "burst_rev": 0, "decay": 0, "na": 0}
    # 延后确认检验：阶段首次出现后，未来 3 个月 IC 是否仍符合该阶段方向
    confirm_stats = {"buildup": [], "burst": [], "decay": []}

    for fac in sorted(all_factors):
        sub = ic.filter(pl.col("factor") == fac).sort("month")
        if sub.height < WIN + 3:
            continue
        ser = sub["ic"].to_numpy().astype(float)
        ms = sub["month"].to_list()
        labs = classify(ser)
        for lab in labs:
            if lab in stage_counts:
                stage_counts[lab] += 1
        # 阶段时间线（只记录非 na）
        timeline = [{"month": m, "stage": l, "ic": round(float(v), 4)}
                    for m, l, v in zip(ms, labs, ser) if l != "na"]

        # 延后确认：burst 后未来3月 IC 均值是否仍 > 0
        for i, lab in enumerate(labs):
            if lab in ("buildup", "burst", "decay") and i + 3 < len(ser):
                fut = ser[i + 1: i + 4]
                if np.isfinite(fut).sum() >= 2:
                    confirm_stats[lab].append(float(np.nanmean(fut)))

        out_rows.append({
            "factor": fac,
            "n_months": len(ser),
            "ic_mean": round(float(np.nanmean(ser)), 4),
            "ic_std": round(float(np.nanstd(ser)), 4),
            "stage_counts": {k: int((labs == k).sum()) for k in
                             ["buildup", "burst", "burst_rev", "decay", "na"]},
            "last_stage": next((l for l in reversed(labs) if l != "na"), "na"),
            "timeline": timeline,
        })

    print(f"\n识别因子数: {len(out_rows)}")
    print(f"\n阶段分布总计: {stage_counts}")
    total = sum(v for k, v in stage_counts.items() if k != "na")
    if total:
        for k, v in stage_counts.items():
            if k != "na":
                print(f"  {k:10s} {v:6d} ({v/total*100:5.1f}%)")

    print("\n=== 延后确认检验（阶段出现后未来3月 IC 均值）===")
    for stage, vals in confirm_stats.items():
        if not vals:
            continue
        a = np.array(vals)
        exp_sign = 1 if stage in ("buildup", "burst") else -1
        same_dir = (a * exp_sign > 0).mean() * 100
        print(f"{stage:10s} n={len(a):6d}  未来3月IC均值={a.mean():+.4f}  "
              f"与阶段方向一致比例={same_dir:5.1f}%  t={a.mean()/(a.std()/np.sqrt(len(a))):+.2f}")

    outp = FD / "Y0_factor_stage.json"
    outp.write_text(json.dumps({
        "window_months": WIN, "trend_window": TREND_WIN,
        "months_range": [months[0], months[-1]],
        "n_factors": len(out_rows),
        "stage_totals": stage_counts,
        "confirm_check": {k: {"n": len(v), "mean": round(float(np.mean(v)), 4),
                              "same_dir_pct": round(float((np.array(v) * (1 if k in ("buildup","burst") else -1) > 0).mean() * 100), 1)}
                          for k, v in confirm_stats.items() if v},
        "factors": out_rows,
    }, ensure_ascii=False), )
    print(f"\n已写 {outp}")

if __name__ == "__main__":
    main()
