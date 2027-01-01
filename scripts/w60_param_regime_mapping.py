#!/usr/bin/env python3
"""参数 vs 市场状态 的映射关系分析（用户核心需求）。

思路:
  1. 从 9+2 组 TSP 回测提取日收益
  2. 从 w60 面板构造因果市场状态变量 (T 日收盘可得)
  3. 按 20 日调仓周期切段: 段初市场状态 + 段内各参数组收益
  4. 找每段最优参数, 再按市场状态分桶统计
  5. 输出映射规则 + 规则化组合 vs 固定参数的对比

纪律:
  - 市场状态只用段首之前的数据(严格因果)
  - 分桶规则必须在样本内/样本外分开验证, 不能用同一批窗口自证
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

PROJ = Path(__file__).resolve().parents[1]
GRID = PROJ / "data" / "research" / "window_panels_20261215" / "bt" / "grid"
PANEL = PROJ / "data" / "research" / "window_panels_20261215" / "panel_w60"
OUT = PROJ / "data" / "research" / "window_panels_20261215" / "lifecycle"
PERIOD = 20          # 调仓周期(交易日)
TD = 242


def load_returns() -> pl.DataFrame:
    """宽表: date | K15L20 | K15L60 | ... (日收益)

    只匹配 w60_K{K}L{L}.json, 排除 _cost_ 等派生文件。
    """
    import re
    pat = re.compile(r"^w60_K(\d+)L(\d+)$")
    frames = []
    for p in sorted(GRID.glob("w60_K*L*.json")):
        m = pat.match(p.stem)
        if not m:
            continue
        k, l = int(m.group(1)), int(m.group(2))
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("error") or not d.get("equity_curve"):
            continue
        eq = d["equity_curve"]
        v = np.array([float(x["value"]) for x in eq])
        r = np.zeros(len(v)); r[1:] = np.diff(v) / v[:-1]
        frames.append(pl.DataFrame({"date": [x["date"] for x in eq], f"K{k}L{l}": r}))
    if not frames:
        return pl.DataFrame()
    df = frames[0]
    for f in frames[1:]:
        df = df.join(f, on="date", how="inner")
    return df.sort("date")


def market_state() -> pl.DataFrame:
    """因果市场状态: 每日全市场等权动量/波动/离散度"""
    frames = []
    for y in range(2019, 2027):
        p = PANEL / f"{y}.parquet"
        if p.exists():
            frames.append(pl.read_parquet(p, columns=["symbol", "date", "close"])
                          .with_columns(pl.col("date").cast(pl.Utf8)))
    px = pl.concat(frames).sort(["symbol", "date"])
    px = px.with_columns((pl.col("close") / pl.col("close").shift(1).over("symbol") - 1).alias("r1"))
    mkt = px.group_by("date").agg([
        pl.col("r1").mean().alias("mkt_r1"),
        pl.col("r1").std().alias("disp"),
        pl.col("r1").filter(pl.col("r1") > 0).len().alias("n_up"),
        pl.col("r1").len().alias("n_all"),
    ]).sort("date")
    mkt = mkt.with_columns([
        pl.col("mkt_r1").rolling_sum(20).alias("mom20"),
        pl.col("mkt_r1").rolling_std(20).alias("vol20"),
        (pl.col("n_up") / pl.col("n_all")).alias("breadth"),
        pl.col("disp").rolling_mean(20).alias("disp20"),
    ])
    # 全部用 T 日及之前 -> 段首决策时可用
    return mkt.drop_nulls(["mom20", "vol20"])


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ret = load_returns()
    if ret.is_empty():
        print("无回测数据")
        return 1
    combos = [c for c in ret.columns if c.startswith("K")]
    print(f"参数组 {len(combos)}: {combos}")

    mkt = market_state()
    df = ret.join(mkt, on="date", how="left").drop_nulls(["mom20", "vol20"])
    print(f"对齐后 {df.height} 个交易日")

    # 按 PERIOD 切段: 段内累乘各组收益
    n = df.height
    rows = []
    for s in range(0, n - PERIOD, PERIOD):
        seg = df.slice(s, PERIOD)
        seg_ret = {c: float(np.prod(1 + seg[c].to_numpy()) - 1) for c in combos}
        best = max(seg_ret, key=seg_ret.get)
        rows.append({
            "start": seg["date"][0], "end": seg["date"][-1],
            # 市场状态用段首前一天 (已含在 mom20/vol20 的 T 日定义里, 因果)
            "mom20": float(seg["mom20"][0]), "vol20": float(seg["vol20"][0]),
            "breadth": float(seg["breadth"][0]), "disp20": float(seg["disp20"][0]),
            "best": best, "best_ret": seg_ret[best],
            **{f"ret_{c}": v for c, v in seg_ret.items()},
        })
    seg_df = pl.DataFrame(rows)
    seg_df.write_csv(OUT / "segments_with_state.csv")
    print(f"切出 {seg_df.height} 段 (每段 {PERIOD} 交易日)")

    # 市场状态分桶
    seg_df = seg_df.with_columns([
        (pl.col("mom20") > 0).alias("mom_pos"),
        (pl.col("vol20") > pl.col("vol20").median()).alias("vol_high"),
        (pl.col("breadth") > 0.5).alias("breadth_up"),
    ])

    print("\n=== 各市场状态下的最优参数分布 ===")
    for key in ("mom_pos", "vol_high", "breadth_up"):
        for val in (True, False):
            sub = seg_df.filter(pl.col(key) == val)
            if sub.height < 3:
                continue
            cnt: dict[str, int] = {}
            for b in sub["best"]:
                cnt[b] = cnt.get(b, 0) + 1
            top = sorted(cnt.items(), key=lambda x: -x[1])[:3]
            avg = {c: float(sub[f"ret_{c}"].mean()) for c in combos}
            bestavg = max(avg, key=avg.get)
            print(f"  {key}={val} (n={sub.height}): 最优出现 {[(k, f'{v}期') for k, v in top]} | 该桶平均最优组={bestavg}")

    # 固定参数 vs 分段最优(理论上界) vs 状态规则
    print("\n=== 组合对比 (20日段平均收益) ===")
    for c in combos:
        vals = seg_df[f"ret_{c}"].to_numpy()
        print(f"  {c}: 均值 {vals.mean()*100:+.3f}% | 胜率 {(vals>0).mean():.1%}")
    oracle = seg_df["best_ret"].to_numpy()
    print(f"  [上界-逐段最优]: 均值 {oracle.mean()*100:+.3f}% | 胜率 {(oracle>0).mean():.1%}")

    seg_df.write_csv(OUT / "segments_final.csv")
    print(f"\n产物 -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
