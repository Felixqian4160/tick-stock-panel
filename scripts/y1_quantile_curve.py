"""Y1: 分位段收益曲线 — 每因子×每窗口，算 top10%/30-60%/bottom 的未来20日收益。

验证：
  H1: top10% 是否低于 30-60%（"最强 rank 延后性"）
  H2: L3 top10% 是否比 L12/L24 top10% 更差（短窗口更可能已爆发）
"""
import json
import numpy as np
import polars as pl
from pathlib import Path

PROJ = Path("/media/felix/f/quant/tsp/tick-stock-panel")
FD = PROJ / "data/research/multiperiod_funnel_20261121"
ICD = PROJ / "data/research/monthly_ic"

FWD = 20          # 未来 20 交易日
COST = 0.005      # 往返成本
MIN_STOCKS = 50

# 窗口 → monthly IC 文件里的窗口列（monthly IC 是按月算的，同期）
# 这里改用 factor_values 原始面板直接算分位段收益，按 L 窗口无关（L 只影响选池）
# 但 H2 需要"L3/L12/L24 各自池内因子"的分位表现
POOLS = {
    "L3": FD / "L3_multi_period_pools_20261123/lb3_k12_pools.json",
    "L12": FD / "L3_multi_period_pools_20261123/lb12_k12_pools.json",
}


def load_pool_union(p):
    d = json.loads(p.read_text())
    out = set()
    for y, pool in d.items():
        out |= set(pool.keys())
    return out


def quantile_returns(panel_year_path, factor, datecol="date", symcol="symbol"):
    """单因子单年：按日横截面分位，算 top10%/30-60%/bottom 的未来20日净收益。"""
    try:
        cols = pl.scan_parquet(panel_year_path).collect_schema().names()
    except Exception:
        return None
    need = [c for c in [datecol, symcol, factor, "close", "adj_ret_index"] if c in cols]
    if factor not in cols or len(need) < 3:
        return None
    df = pl.read_parquet(panel_year_path, columns=need)
    if df.height < 1000:
        return None
    # 收益：优先 adj_ret_index（总收益指数），否则 close
    retcol = "adj_ret_index" if "adj_ret_index" in cols else "close"
    df = df.sort([symcol, datecol]).with_columns(
        (pl.col(retcol).shift(-FWD).over(symcol) / pl.col(retcol).shift(-1).over(symcol) - 1 - COST).alias("fwd")
    ).drop_nulls(["fwd", factor])

    res = []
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
        # 横截面百分位（0=最低, 1=最高）
        order = np.argsort(v, kind="stable")
        pr = np.empty(len(v)); pr[order] = np.arange(len(v)) / (len(v) - 1)
        top10 = f[pr >= 0.90]
        mid = f[(pr >= 0.30) & (pr <= 0.60)]
        bot = f[pr <= 0.10]
        if len(top10) < 3 or len(mid) < 3 or len(bot) < 3:
            continue
        res.append((float(top10.mean()), float(mid.mean()), float(bot.mean())))
    if not res:
        return None
    a = np.array(res)
    return {"top10": float(a[:, 0].mean()), "mid3060": float(a[:, 1].mean()),
            "bottom": float(a[:, 2].mean()), "n_days": len(res),
            "top_minus_mid": float(a[:, 0].mean() - a[:, 1].mean())}


def main():
    pools = {L: load_pool_union(p) for L, p in POOLS.items() if p.exists()}
    print("池因子数:", {k: len(v) for k, v in pools.items()})

    years = [y for y in range(2018, 2025)]
    results = {}
    for L, facs in pools.items():
        rows = []
        for fac in sorted(facs):
            agg = []
            for y in years:
                p = PROJ / f"data/factor_values/{y}.parquet"
                if not p.exists():
                    continue
                r = quantile_returns(p, fac)
                if r:
                    agg.append(r)
            if not agg:
                continue
            rows.append({
                "factor": fac,
                "top10": round(float(np.mean([x["top10"] for x in agg])), 5),
                "mid3060": round(float(np.mean([x["mid3060"] for x in agg])), 5),
                "bottom": round(float(np.mean([x["bottom"] for x in agg])), 5),
                "top_minus_mid": round(float(np.mean([x["top_minus_mid"] for x in agg])), 5),
                "n_years": len(agg),
            })
        results[L] = rows
        print(f"\n{L}: 有效因子 {len(rows)}")

    # H1: top10 vs mid3060
    print("\n" + "=" * 72)
    print("H1: top10% 是否低于 30-60%（'最强 rank 延后性'）")
    print("=" * 72)
    h1_summary = {}
    for L, rows in results.items():
        if not rows:
            continue
        t = np.array([r["top10"] for r in rows])
        m = np.array([r["mid3060"] for r in rows])
        d = t - m
        # 配对 t 检验
        n = len(d)
        tstat = d.mean() / (d.std(ddof=1) / np.sqrt(n)) if n > 1 and d.std(ddof=1) > 0 else 0.0
        below = (d < 0).mean() * 100
        h1_summary[L] = {"n": n, "mean_top": float(t.mean()), "mean_mid": float(m.mean()),
                         "mean_diff": float(d.mean()), "pct_top_below_mid": round(below, 1),
                         "t": round(float(tstat), 2)}
        print(f"{L:4s} n={n:3d}  top10={t.mean()*100:+6.2f}%  mid3060={m.mean()*100:+6.2f}%  "
              f"Δ={d.mean()*100:+6.2f}pp  top<mid 占比={below:5.1f}%  t={tstat:+.2f}")

    # H2: L3 top10 vs L12 top10
    print("\n" + "=" * 72)
    print("H2: L3 top10% 是否比 L12 top10% 更差（短窗口更可能已爆发）")
    print("=" * 72)
    h2 = {}
    if "L3" in results and "L12" in results:
        d3 = {r["factor"]: r["top10"] for r in results["L3"]}
        d12 = {r["factor"]: r["top10"] for r in results["L12"]}
        common = set(d3) & set(d12)
        if common:
            a = np.array([d3[f] for f in common])
            b = np.array([d12[f] for f in common])
            diff = a - b
            n = len(diff)
            tstat = diff.mean() / (diff.std(ddof=1) / np.sqrt(n)) if n > 1 and diff.std(ddof=1) > 0 else 0
            h2 = {"n": n, "L3_top10": float(a.mean()), "L12_top10": float(b.mean()),
                  "diff": float(diff.mean()), "t": round(float(tstat), 2),
                  "pct_L3_worse": round(float((diff < 0).mean() * 100), 1)}
            print(f"共同因子 n={n}")
            print(f"L3  top10 均值 = {a.mean()*100:+6.2f}%")
            print(f"L12 top10 均值 = {b.mean()*100:+6.2f}%")
            print(f"Δ(L3-L12) = {diff.mean()*100:+6.2f}pp  L3 更差占比 = {(diff<0).mean()*100:.1f}%  t={tstat:+.2f}")
            print(f"\n→ H2 {'成立' if diff.mean() < 0 and tstat < -1.64 else '不成立'}")

    outp = FD / "Y1_quantile_returns.json"
    outp.write_text(json.dumps({"h1": h1_summary, "h2": h2, "pools": results}, ensure_ascii=False))
    print(f"\n已写 {outp}")


if __name__ == "__main__":
    main()
