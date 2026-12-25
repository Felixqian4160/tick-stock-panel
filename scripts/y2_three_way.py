"""Y2: 窗口 × 阶段 × 分位段 三维表。

交叉：因子在某个调仓月所处的阶段（Y0 标签）× 其所在窗口池（L3/L12）× 分位段收益（Y1 方法）

验证 H3：爆发期因子 30-60 优于 top10；蓄势期因子 top10 可能更优。
"""
import json
import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
FD = PROJ / "data/research/multiperiod_funnel_20261121"
FWD = 20
COST = 0.005
MIN_STOCKS = 50

POOLS = {
    "L3": FD / "L3_multi_period_pools_20261123/lb3_k12_pools.json",
    "L12": FD / "L3_multi_period_pools_20261123/lb12_k12_pools.json",
}


def load_stage_map():
    """Y0 输出 → {(factor, 'YYYY-MM'): stage}"""
    d = json.loads((FD / "Y0_factor_stage.json").read_text())
    m = {}
    for f in d["factors"]:
        for t in f.get("timeline", []):
            m[(f["factor"], t["month"])] = t["stage"]
    return m


def load_pool(p):
    d = json.loads(p.read_text())
    # {(factor, year): direction}
    out = {}
    for y, pool in d.items():
        for fac, direction in pool.items():
            out[(fac, int(y))] = direction
    return out


def panel_quantile(panel_path, factor, direction, datecol="date", symcol="symbol"):
    """单因子单年 → {date: (top10, mid3060, bottom)}，direction 决定 high 是否等于高分位。"""
    try:
        cols = pl.scan_parquet(panel_path).collect_schema().names()
    except Exception:
        return {}
    if factor not in cols:
        return {}
    need = [c for c in [datecol, symcol, factor, "close"] if c in cols]
    df = pl.read_parquet(panel_path, columns=need)
    if df.height < 1000:
        return {}
    df = df.sort([symcol, datecol]).with_columns(
        (pl.col("close").shift(-FWD).over(symcol) / pl.col("close").shift(-1).over(symcol) - 1 - COST).alias("fwd")
    ).drop_nulls(["fwd", factor])

    res = {}
    for key, g in df.group_by(datecol):
        dt = key[0] if isinstance(key, tuple) else key
        if g.height < MIN_STOCKS:
            continue
        v = g[factor].to_numpy().astype(float)
        f = g["fwd"].to_numpy().astype(float)
        ok = np.isfinite(v) & np.isfinite(f)
        if ok.sum() < MIN_STOCKS:
            continue
        v, f = v[ok], f[ok]
        if direction == "low":
            v = -v          # 反转：低值 = 高信号
        order = np.argsort(v, kind="stable")
        pr = np.empty(len(v)); pr[order] = np.arange(len(v)) / (len(v) - 1)
        t10 = f[pr >= 0.90]; mid = f[(pr >= 0.30) & (pr <= 0.60)]; bot = f[pr <= 0.10]
        if len(t10) < 3 or len(mid) < 3:
            continue
        res[str(dt)] = (float(t10.mean()), float(mid.mean()), float(bot.mean()))
    return res


def main():
    stage_map = load_stage_map()
    print(f"阶段标签数: {len(stage_map)}")

    # 汇总桶: (window, stage) -> list of (top, mid, bot)
    buckets = {}
    for L, pfile in POOLS.items():
        if not pfile.exists():
            continue
        pool = load_pool(pfile)
        print(f"{L}: {len(pool)} (factor,year) 条目")
        for (fac, yr), direction in pool.items():
            pp = PROJ / f"data/factor_values/{yr}.parquet"
            if not pp.exists():
                continue
            q = panel_quantile(pp, fac, direction)
            if not q:
                continue
            for dt, (t, m, b) in q.items():
                # date 可能是 'YYYY-MM-DD' 字符串，也由 str() 保证
                mon = str(dt)[:7]
                st = stage_map.get((fac, mon))
                if not st or st not in ("buildup", "burst", "decay", "burst_rev"):
                    continue
                buckets.setdefault((L, st), []).append((t, m, b))
            print(f"  {L} {fac} {yr}: {len(q)} 天", flush=True)

    print("\n" + "=" * 88)
    print("Y2 三维表：窗口 × 阶段 × 分位段（未来20日净收益均值）")
    print("=" * 88)
    print(f"{'窗口':6s} {'阶段':10s} {'n天':>8s} {'top10':>9s} {'30-60':>9s} {'bottom':>9s} "
          f"{'top-mid':>9s} {'t(top-mid)':>11s}")
    table = {}
    for (L, st), vals in sorted(buckets.items()):
        a = np.array(vals)
        n = len(a)
        if n < 30:
            continue
        t, m, b = a[:, 0], a[:, 1], a[:, 2]
        d = t - m
        tstat = d.mean() / (d.std(ddof=1) / np.sqrt(n)) if n > 1 and d.std(ddof=1) > 0 else 0
        table[f"{L}_{st}"] = {"n": n, "top10": float(t.mean()), "mid3060": float(m.mean()),
                              "bottom": float(b.mean()), "top_minus_mid": float(d.mean()),
                              "t": round(float(tstat), 2)}
        print(f"{L:6s} {st:10s} {n:8d} {t.mean()*100:+8.2f}% {m.mean()*100:+8.2f}% "
              f"{b.mean()*100:+8.2f}% {d.mean()*100:+8.2f}% {tstat:+10.2f}")

    # H3 检验
    print("\n" + "=" * 88)
    print("H3: 爆发期 30-60 优于 top10；蓄势期 top10 可能更优")
    print("=" * 88)
    h3 = {}
    for L in POOLS:
        for st in ("burst", "buildup", "decay"):
            k = f"{L}_{st}"
            if k not in table:
                continue
            r = table[k]
            verdict = ""
            if st == "burst":
                verdict = "✅ 30-60 优于 top10" if r["top_minus_mid"] < 0 and r["t"] < -1.64 else "❌ 不成立"
            elif st == "buildup":
                verdict = "✅ top10 优于 30-60" if r["top_minus_mid"] > 0 and r["t"] > 1.64 else "❌ 不成立"
            else:
                verdict = f"Δ={r['top_minus_mid']*100:+.2f}pp t={r['t']:+.2f}"
            h3[k] = verdict
            print(f"{k:14s} top-mid={r['top_minus_mid']*100:+7.2f}pp  t={r['t']:+6.2f}  {verdict}")

    outp = FD / "Y2_window_stage_quantile.json"
    outp.write_text(json.dumps({"table": table, "h3": h3}, ensure_ascii=False))
    print(f"\n已写 {outp}")


if __name__ == "__main__":
    main()
