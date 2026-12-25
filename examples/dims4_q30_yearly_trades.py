"""四维度 Q30 — 每年交易明细 CSV + 年度收益汇总"""
import json
from pathlib import Path
import polars as pl

YS = [2020, 2021, 2022, 2023, 2024, 2025]
SRC = "/tmp/true_dim4_"
OUT = Path("/media/felix/f/quant/tsp/tick-stock-panel/data/research/dyn_ic_factor_select_20261210/trades_by_year")
OUT.mkdir(parents=True, exist_ok=True)

print("年度收益汇总 (引擎口径)\n")
print("| 年 | 总收益 | MDD | Sharpe | 交易数 | 胜率 | 平均单笔 | 最大盈利单 | 最大亏损单 |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")

all_rows = []
for y in YS:
    d = json.load(open(f"{SRC}{y}.json"))
    s = d["stats"]
    trades = d["trades"]
    if not trades:
        continue
    t = pl.DataFrame(trades)
    win = (t["pnl_pct"] > 0).sum()
    n = t.shape[0]
    win_rate = win / n * 100
    avg = t["pnl_pct"].mean() * 100
    best = t["pnl_pct"].max() * 100
    worst = t["pnl_pct"].min() * 100

    # 交易明细 CSV
    csv = OUT / f"trades_{y}.csv"
    t.select([
        pl.col("symbol"), pl.col("name"), pl.col("entry_date"), pl.col("exit_date"),
        pl.col("entry_price").round(4), pl.col("exit_price").round(4),
        (pl.col("pnl_pct") * 100).round(2).alias("pnl_pct"),
        pl.col("duration"), pl.col("exit_reason"),
        pl.col("shares").cast(pl.Int64), pl.col("position_pct").round(4),
        (pl.col("pnl_amount")).round(2),
        pl.col("entry_score").round(1),
    ]).sort("entry_date").write_csv(csv)

    print(f"| {y} | {s['total_return']*100:+.2f}% | {s['max_drawdown']*100:.2f}% | "
          f"{s['sharpe']:.3f} | {n} | {win_rate:.1f}% | {avg:+.2f}% | "
          f"{best:+.2f}% | {worst:+.2f}% |")

    all_rows.append({
        "year": y,
        "total_return_pct": round(s["total_return"] * 100, 2),
        "mdd_pct": round(s["max_drawdown"] * 100, 2),
        "sharpe": round(s["sharpe"], 3),
        "n_trades": n,
        "win_rate_pct": round(win_rate, 2),
        "avg_trade_pct": round(avg, 3),
        "best_trade_pct": round(best, 2),
        "worst_trade_pct": round(worst, 2),
        "gross_pnl": round(sum(x["pnl_amount"] for x in trades), 2),
    })

# 汇总 CSV
pl.DataFrame(all_rows).write_csv(OUT / "yearly_summary.csv")
print(f"\n交易明细已存: {OUT}")
print(f"  - yearly_summary.csv (年度汇总)")
for y in YS:
    print(f"  - trades_{y}.csv")
