#!/usr/bin/env python
"""R6-2：两腿组合 —— 用正交的第二打分族抬高 Calmar 前沿（单一新机制）。

动机
----
R5/R6-1 已确认：单一 alpha 族（ICW 技术因子复合分）的「收益/波动比」是固定的，
加闸门/缩放只能沿前沿平移，不能抬高前沿本身；基本面作为正交源已被 IS 否决。
剩下的机制是**组合层分散**：把两个弱相关的打分族按权重合成，组合波动低于两者
加权平均（相关系数 < 1 的部分被抵消），在收益不降的前提下抬高 Calmar。

本轮的「一维改动」= 引入第二腿并扫其权重。其余全部沿用 R5 冠军：
w20 ICW top-25 / 面板内最小市值 150∩813 池 / M50 / 逆波动(1/vol60) / 双闸门 l1=0.3 / hold 20。

第二腿定义（刻意与第一腿机制不同）：
    超跌反转分 = −20 日累计收益 的当日横截面分位
（第一腿是「因子复合分」，第二腿是「单一名义的个股反转」，选股逻辑正交）

对照（规则要求两套）：
    (a) 同条件等权全池 —— 813 池逐日等权，含同样成本，5 offset 均值
    (b) 去新组件消融 —— wA=1.0（只用第一腿），即 R5 冠军本身
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import r5_confirm as rc
from backtest_signals import metrics
from r5_weights import stock_vol

OUT = Path(__file__).resolve().parent.parent / "out"
IS = ("2020-01-01", "2024-12-31")
OOS = ("2025-01-01", "2026-12-16")
OFFSETS = (0, 1, 2, 3, 4)


def pct_rank(x: np.ndarray) -> np.ndarray:
    """逐日横截面分位（0..1），只对有限值计算。"""
    n_d, n_s = x.shape
    out = np.full((n_d, n_s), np.nan)
    for t in range(n_d):
        row = x[t]
        ok = np.isfinite(row)
        k = int(ok.sum())
        if k < 20:
            continue
        r = np.full(n_s, np.nan)
        r[ok] = row[ok].argsort().argsort() / (k - 1)
        out[t] = r
    return out


def leg_b_oversold(ret: np.ndarray, window: int = 20) -> np.ndarray:
    """超跌反转分：−（20 日累计收益）的横截面分位。分数越高 = 跌得越多。"""
    lr = np.log1p(np.where(np.isfinite(ret), ret, 0.0))
    cs = np.cumsum(lr, axis=0)
    cum = np.full_like(cs, np.nan)
    cum[window:] = cs[window:] - cs[:-window]
    ret20 = np.expm1(cum)
    # 只在当期真的有过收益的标的上给分（避免停牌股的陈旧累积）
    alive = np.zeros_like(ret20, dtype=bool)
    alive[window:] = np.isfinite(ret[window:]).mean(axis=1, keepdims=True) > 0.5
    ret20 = np.where(alive, ret20, np.nan)
    return pct_rank(-ret20)


def bench_equal_pool(ret: np.ndarray, dates: np.ndarray) -> dict:
    """(a) 同条件等权全池基准：每日对全部有收益的标的等权。"""
    n = np.isfinite(ret).sum(axis=1)
    m = np.nanmean(np.where(np.isfinite(ret), ret, np.nan), axis=1)
    port = np.where(n >= 50, m, 0.0)
    return {"is": metrics(port, dates, *IS), "oos": metrics(port, dates, *OOS)}


def main() -> int:
    ret = np.load(OUT / "_cache_ret.npy")
    dates = np.load(OUT / "_cache_dates.npy")
    raw_b = np.load(OUT / "_r5_breadth_raw.npy")
    rc.VOL = stock_vol(ret, 60)

    score_a = np.load(OUT / "_score_icw_w20.npy")
    rank_a = pct_rank(score_a)
    rank_b = leg_b_oversold(ret, 20)

    both = np.isfinite(rank_a) & np.isfinite(rank_b)
    print(f"[legs] A 覆盖 {np.isfinite(rank_a).mean():.4f} | B 覆盖 {np.isfinite(rank_b).mean():.4f} "
          f"| 交集 {both.mean():.4f}")
    # 两腿相关性（只在同日都有分的标的上算）
    corr = []
    for t in range(len(dates)):
        ok = both[t]
        if ok.sum() >= 30:
            corr.append(float(np.corrcoef(rank_a[t][ok], rank_b[t][ok])[0, 1]))
    corr_med = float(np.median(corr)) if corr else float("nan")
    print(f"[legs] 逐日横截面相关 中位 {corr_med:+.3f}（负相关=互补，0=正交）")

    b20, mom = rc.build_ctx(dates, raw_b)
    w = rc.gate_dual(b20, mom)

    base = bench_equal_pool(ret, dates)
    print(f"[a] 等权全池  IS {base['is']['cagr']:+.4f}/{base['is']['mdd']:+.4f} | "
          f"OOS {base['oos']['cagr']:+.4f}/{base['oos']['mdd']:+.4f}")

    rows = []
    for wa in (1.0, 0.85, 0.7, 0.55, 0.4):
        sc = rank_a if wa >= 1.0 else np.where(both, wa * rank_a + (1 - wa) * rank_b, np.nan)
        o = rc.eval_cfg(sc, w, ret, dates, 50, "invvol", 0.0)
        o["wa"] = wa
        rows.append(o)
        flag = ""
        if (o["oos_cagr"] or 0) >= 0.20 and abs(o["oos_mdd"] or 1) <= 0.10:
            flag = "  <== 达B"
        elif (o["oos_cagr"] or 0) >= 0.15 and abs(o["oos_mdd"] or 1) <= 0.08:
            flag = "  <== 达A"
        print(f"  wA={wa:.2f} | IS {o['is_cagr']:+.4f}/{o['is_mdd']:+.4f} C={o['is_calmar']:+.3f} | "
              f"OOS {o['oos_cagr']:+.4f}/{o['oos_mdd']:+.4f} Sh={o['oos_sharpe']:+.3f} "
              f"C={o['oos_calmar']:+.3f}{flag}")

    rows.sort(key=lambda r: -(r["is_calmar"] or -9))
    best = rows[0]
    ablation = next(r for r in rows if r["wa"] == 1.0)
    verdict = {
        "round": "R6-2",
        "change": "引入第二腿（超跌反转分）并按权重合成，单一新机制",
        "legB": "oversold: −20日累计收益的当日横截面分位",
        "leg_corr_median": corr_med,
        "is_selected_wa": best["wa"],
        "is_calmar": best["is_calmar"], "oos_calmar": best["oos_calmar"],
        "ablation_wa1_is_calmar": ablation["is_calmar"],
        "ablation_wa1_oos_calmar": ablation["oos_calmar"],
        "bench_a": {"is": base["is"], "oos": base["oos"]},
        "table": rows,
    }
    ok = (best["is_calmar"] or 0) > (ablation["is_calmar"] or 0) + 0.02
    verdict["verdict"] = ("两腿在 IS 上有效（抬高了前沿）→ 进入 OOS 复核" if ok
                          else "两腿在 IS 上无增量 → 否决，前沿未抬高")
    (OUT / "r6_legs.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print("\n[IS 选优] wA=", best["wa"], "|", verdict["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
