#!/usr/bin/env python
"""R6-1：基本面质量闸 —— 在 R5 冠军上加一个**单一**新维度（TSP 财务表）。

动机
----
R5 已把 Calmar 推到 2.285，C/D 档（3.33/4.0）需要**正交的新 alpha 源**。
纯价量因子族在纯多头约束下的收益/波动比是固定的，加闸门/缩放只能平移不能改变比率。
TSP 数据层有财务表（`data/financials/metrics/part.parquet`，46 万行、5894 只、1992→2026，
含 `report_date` 可作为因果锚点），而 `panel_w*` 因子面板里**没有**任何基本面因子。
→ 这是本轮唯一未试过的正交源。

本轮只改一个维度：候选池加「质量分位 ≥ q」的硬闸，其余全部沿用 R5 冠军。
IS 先行判定（2020-2024），OOS 只做最终评估，5 offset 取均值。

质量分定义（每个指标先做当日横截面分位，再等权平均）：
    roe, gross_margin, net_margin, revenue_yoy, net_income_yoy
因果对齐：决策日 t 只用 `report_date <= t-1` 的最新一期（`period_end` 取最大）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))

import r5_confirm as rc
from r5_weights import stock_vol

OUT = Path(__file__).resolve().parent.parent / "out"
FIN = Path("/media/felix/f/quant/tsp/tick-stock-panel/data/financials/metrics/part.parquet")

METRICS = ("roe", "gross_margin", "net_margin", "revenue_yoy", "net_income_yoy")


def causal_pos(date_str: np.ndarray, report_date: str, lag: int = 1) -> int:
    """公告日 → 首个可用交易日索引（严格因果：t 日决策不能用 t-lag 之后才可见的数据）。

    返回 pos 使 date_str[pos] > report_date 且前面至少间隔 lag 个交易日；
    即数据在公告日之后的第 lag 个交易日起才进入打分。
    """
    pos = int(np.searchsorted(date_str, report_date, side="left"))
    return pos + lag


def build_quality(dates: np.ndarray, syms: list[str], lag: int = 1) -> np.ndarray:
    """构造质量分矩阵 (n_dates, n_symbols)，严格因果：只用 report_date <= t-lag 的最新一期。"""
    cols = ["symbol", "period_end", "report_date", *METRICS]
    df = pl.read_parquet(FIN, columns=cols).filter(
        pl.col("symbol").is_in(syms) & pl.col("report_date").is_not_null()
    )
    # 同一 (symbol, report_date) 可能有多期 → 取 period_end 最大的一期（去重，避免 join 放大）
    df = df.sort(["symbol", "report_date", "period_end"]).group_by(
        ["symbol", "report_date"], maintain_order=True
    ).last()
    sym_idx = {s: j for j, s in enumerate(syms)}
    date_str = np.array([str(d) for d in dates])
    n_d, n_s = dates.shape[0], len(syms)
    raw = {m: np.full((n_d, n_s), np.nan) for m in METRICS}

    for r in df.iter_rows(named=True):
        j = sym_idx.get(r["symbol"])
        if j is None:
            continue
        rd = str(r["report_date"])
        # 该报告日之后 lag 个交易日才可用（因果：t 日决策不能用 t-1 收盘后才公告的数据）
        pos = max(causal_pos(date_str, rd, lag), 0)
        for m in METRICS:
            v = r[m]
            if v is not None and np.isfinite(v):
                raw[m][pos:, j] = v          # 后续日期沿用（fwd fill 语义：报告期数据一直有效）

    # 逐指标做当日横截面分位，再等权平均
    acc = np.zeros((n_d, n_s))
    cnt = np.zeros((n_d, n_s))
    for m in METRICS:
        x = raw[m]
        for t in range(n_d):
            row = x[t]
            ok = np.isfinite(row)
            if ok.sum() < 30:
                continue
            rk = np.full(n_s, np.nan)
            rk[ok] = row[ok].argsort().argsort() / (ok.sum() - 1)   # 0..1
            acc[t] += np.where(ok, rk, 0.0)
            cnt[t] += ok
    q = np.where(cnt >= 3, acc / np.maximum(cnt, 1), np.nan)
    return q


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)

    score = np.load(OUT / "_score_icw_w20.npy")
    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)          # R5 冠军的双闸门暴露（l1=0.3 默认）

    q = build_quality(dates, syms)
    np.save(OUT / "_r6_quality.npy", q)
    cov = np.isfinite(q)
    print(f"[quality] 覆盖 {cov.mean():.3f} | 有值日数 {int(cov.any(axis=1).sum())}/{len(dates)}")

    rows = []
    for qq in (0.0, 0.2, 0.3, 0.4, 0.5):
        sc = score if qq <= 0 else np.where(np.isfinite(q) & (q >= qq), score, np.nan)
        # 持仓数会因闸门下降 → 记录有效持仓数
        nh = [int(np.isfinite(sc[t]).sum()) for t in range(len(dates))]
        o = rc.eval_cfg(sc, w, ret, dates, 50, "invvol", 0.0)
        o["q"] = qq
        o["median_candidates"] = float(np.median(nh))
        rows.append(o)
        print(f"  q={qq:.2f} 候选中位={o['median_candidates']:4.0f} | "
              f"IS {o['is_cagr']:+.4f}/{o['is_mdd']:+.4f} C={o['is_calmar']:+.3f} | "
              f"OOS {o['oos_cagr']:+.4f}/{o['oos_mdd']:+.4f} "
              f"Sh={o['oos_sharpe']:+.3f} C={o['oos_calmar']:+.3f}")

    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    best = rows[0]
    verdict = {
        "round": "R6-1",
        "change": "候选池加基本面质量分位硬闸（单一维度），其余沿用 R5 冠军",
        "is_selected_q": best["q"],
        "is_calmar": best["is_calmar"], "oos_calmar": best["oos_calmar"],
        "baseline_is_calmar": next(r["is_calmar"] for r in rows if r["q"] == 0.0),
        "baseline_oos_calmar": next(r["oos_calmar"] for r in rows if r["q"] == 0.0),
        "verdict": ("质量闸在 IS 上有效，进入 OOS 复核"
                    if (best["is_calmar"] or 0) > (next(r["is_calmar"] for r in rows if r["q"] == 0.0) or 0) + 0.02
                    else "质量闸在 IS 上无增量 → 否决，不进入 OOS 论证"),
        "table": rows,
    }
    (OUT / "r6_quality.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    print("\n[IS 选优]", verdict["is_selected_q"], "|", verdict["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
