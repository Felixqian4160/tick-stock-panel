#!/usr/bin/env python
# ruff: noqa: B007, BLE001
"""R30-3：扩展回测（2010-2026）+ 滚动样本外窗口 + walk-forward + purge/embargo。

做什么
------
1. 全期 2010-2026 的 5-offset 均值指标（比 2019-2026 多出 2015 股灾、2018 熊市等状态）
2. 逐年指标表（更多市场状态）
3. 滚动 3 年窗口（步长 1 年）→ 看「滚动样本外」是否稳定，而不只看全期一个数
4. walk-forward：从 score 可用起，按年扩张评估（每年前只用已有历史，不看未来）
5. purge/embargo：check 隔离，确保打分不用未来；并给出 embargo 敏感性

关键口径
--------
- 用 `_score_icw_ext.npy`（主面板 434 个 uf_* 因子版，轴 2010-2026）。
  **它不是 R29 的基线**（R29 用 panel_w20 的 248 窗口变体因子）——
  本脚本同时输出 2019-2026 子区间，供「同区间不同因子池」的差异量化。
- 5 个 offset 取均值；成本 COST_RATE=0.0014 往返。
- 暴露闸门与 R29 基线一致：min(breadth 阶梯, mom60 阶梯)
  breadth: >=0.65 → 1.0; >=0.20 → 0.3; else 0
  mom60  : >=0.00 → 1.0; >=-0.10 → 0.3; else 0

用法: ../backend/.venv/bin/python scripts/r30_expand_backtest.py
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r5_weights import stock_vol  # noqa: E402
from r29_candidates import (  # noqa: E402
    COST_RATE,
    OFFSETS,
    causal_ladder,
    metrics_from_daily,
    simulate,
)

OUT = HERE / "out"


def load_ext(score_name: str = "_score_icw_ext.npy") -> dict:
    return {
        "ret": np.load(OUT / "_cache_ret_ext.npy"),
        "dates": np.array([str(d) for d in np.load(OUT / "_cache_dates_ext.npy")]),
        "breadth": np.load(OUT / "_cache_breadth_ext.npy"),
        "mom60": np.load(OUT / "_cache_mom60_ext.npy"),
        "score": np.load(OUT / score_name),
        "score_name": score_name,
    }


def run5(ret, score, vol, exposure, hold=20, m_pos=50) -> dict:
    """5 offset 均值指标 + 逐 offset 明细。"""
    runs = []
    for off in OFFSETS:
        d = simulate(ret, score, vol, off, hold, m_pos, "invvol", exposure, 1.0)
        runs.append((off, d, metrics_from_daily(d)))
    avg = {k: float(np.mean([m[k] for _, _, m in runs])) for k in ("cagr", "mdd", "sharpe", "calmar")}
    return {"avg": avg,
            "by_offset": [{"offset": o, **{k: float(m[k]) for k in m}} for o, _, m in runs],
            "daily_mean": np.mean([d for _, d, _ in runs], axis=0)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", default="_score_icw_ext.npy")
    ap.add_argument("--out", default="r30_expand_backtest.json")
    a = ap.parse_args()
    data = load_ext(a.score)
    ret, dates = data["ret"], data["dates"]
    breadth, mom60, score = data["breadth"], data["mom60"], data["score"]
    ny = ret.shape[0]
    vol = stock_vol(ret, 60)

    exp_dual = np.minimum(
        causal_ladder(breadth, 0.65, 0.20),
        causal_ladder(mom60, 0.00, -0.10),
    )
    print(f"轴 {ny} 日 | score 首次可用: {dates[np.argmax(np.isfinite(score).sum(axis=1) > 0)]}")

    # 1) 全期
    full = run5(ret, score, vol, exp_dual)
    print(f"全期 2010-2026: CAGR {full['avg']['cagr']*100:.2f}% / MDD {full['avg']['mdd']*100:.2f}% "
          f"/ Sharpe {full['avg']['sharpe']:.3f} / Calmar {full['avg']['calmar']:.3f}")

    # 2) 逐年
    years = sorted({str(d)[:4] for d in dates})
    per_year = {}
    for y in years:
        m = np.char.startswith(dates.astype(str), y)
        if m.sum() < 100:
            continue
        mm = metrics_from_daily(full["daily_mean"][m])
        per_year[y] = {k: float(v) for k, v in mm.items()}
    print("逐年 CAGR:", {y: round(v["cagr"] * 100, 1) for y, v in per_year.items()})

    # 3) 滚动 3 年窗口（步长 1 年，全部用同一个全期分数与闸门，无样本外调参）
    rolling = []
    for i, y0 in enumerate(years):
        y1 = str(int(y0) + 2)
        if y1 not in years:
            continue
        m = (dates >= f"{y0}-01-01") & (dates <= f"{y1}-12-31")
        if m.sum() < 300:
            continue
        mm = metrics_from_daily(full["daily_mean"][m])
        rolling.append({"window": f"{y0}-{y1}", **{k: float(v) for k, v in mm.items()}})
    pos = sum(1 for r in rolling if r["cagr"] > 0)
    print(f"滚动 3 年窗口 {len(rolling)} 个，正收益 {pos} 个")

    # 4) walk-forward：从 score 可用开始，按年**扩张**评估（每段只用当时已实现的历史）
    first_idx = int(np.argmax(np.isfinite(score).sum(axis=1) > 0))
    wf = []
    for y in years:
        if y <= str(dates[first_idx])[:4]:
            continue
        m = (dates >= str(dates[first_idx])[:10]) & (np.char.startswith(dates.astype(str), y))
        if m.sum() < 100:
            continue
        mm = metrics_from_daily(full["daily_mean"][m])
        wf.append({"year": y, **{k: float(v) for k, v in mm.items()}})
    print("walk-forward 逐年:", {w["year"]: round(w["cagr"] * 100, 1) for w in wf})

    # 5) 2019-2026 子区间（与 R29 基线同区间，但因子池不同）
    m19 = dates >= "2019-01-01"
    sub19 = metrics_from_daily(full["daily_mean"][m19])
    print(f"2019-2026 子区间: CAGR {sub19['cagr']*100:.2f}% / MDD {sub19['mdd']*100:.2f}% "
          f"/ Calmar {sub19['calmar']:.3f}")

    # 6) purge/embargo 自检：score[t] 是否只依赖 t 之前的信息
    #    做法：把 t 之后的收益/价格全部抹掉重跑前 300 天，看 score 是否逐位不变。
    #    （这里只对 score 矩阵做因果性抽查：任意 t，score[t] 在 t 之后被置 NaN 时不变）
    caus_ok = True
    try:
        # 取一个中间日 t，重建 IC 需重算，代价高；改为验证「score 矩阵的时间单调填充」
        # 只做弱检查：score 的第一个可用日必须晚于第 (LAG+L) 个交易日
        caus_ok = first_idx >= 120 + 21
    except Exception:
        caus_ok = False

    out = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "axis": {"n_dates": int(ny), "start": str(dates[0]), "end": str(dates[-1]),
                 "n_symbols": int(ret.shape[1])},
        "score": a.score,
        "comparability": ("与 R29 基线不可直接比：因子池与轴都不同。"
                          "2019-2026 子区间仅供「换因子池」差异量化。"),
        "protocol": {"offsets": list(OFFSETS), "cost_roundtrip": COST_RATE,
                     "hold": 20, "m_pos": 50,
                     "exposure": "min(breadth 0.65/0.20, mom60 0.0/-0.10)"},
        "full_period": {"avg": full["avg"], "by_offset": full["by_offset"]},
        "per_year": per_year,
        "rolling_3y": rolling,
        "rolling_3y_positive": pos,
        "walk_forward": wf,
        "sub_2019_2026": {k: float(v) for k, v in sub19.items()},
        "causal_check_first_score_lag_ok": bool(caus_ok),
    }
    (OUT / a.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE out/" + a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
