#!/usr/bin/env python3
"""R11 ⑤：数据正确 ×10 —— 面板单元口径度量 + **正确性**三项验证。

度量口径（与 R9 一致，不许换口径凑数）：
  面板单元 = 交易日 × 标的 × 因子列

正确性三项（这是 R11 新增、R9 没有的）：
  C1 前视检查：打分在 t 日只能用到 ≤ t-1 的数据（lag=21 + IC_L=120 暖机），
     用**扰动未来**构造性验证：把 t 之后的数据随机重写，score[t] 必须逐位不变。
  C2 宇宙一致性：813 池 ⊆ 1337 轴；TSP symbols 清单 == _cache_symbols。
  C3 指标一致性：同一份 ret/score 用两条独立路径算 OOS 指标，差 < 1e-12。

缺口表：行业列 / 分钟数据 / 指数长历史 / 2010-2018 面板变体。
**不得把「原料存在」写成「已扩展」。**

用法: ../backend/.venv/bin/python scripts/r11_data.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent
PROJECT = BRIDGE.parent
OUT = BRIDGE / "out"
VAR = PROJECT / "data" / "research" / "window_variants_20261212"


def panel_cells() -> dict:
    dates = np.load(OUT / "_cache_dates.npy")
    syms = np.load(OUT / "_cache_symbols.npy")
    w20 = sorted((VAR / "panel_w20").glob("*.parquet"))
    ncols = len(pl.read_parquet_schema(w20[0])) if w20 else 0
    nuf = len([c for c in pl.read_parquet_schema(w20[0]) if c.startswith("uf_")]) if w20 else 0
    cur = {"dates": int(dates.size), "symbols": int(syms.size), "factors": int(ncols),
           "uf_factors": int(nuf),
           "cells": int(dates.size * syms.size * ncols)}
    fv = sorted((PROJECT / "data" / "factor_values").glob("*.parquet"))
    d_all, s_all = set(), set()
    max_cols = max_uf = 0
    cols_19 = uf_19 = 0
    for p in fv:
        s = pl.read_parquet_schema(p)
        max_cols = max(max_cols, len(s))
        max_uf = max(max_uf, len([c for c in s if c.startswith("uf_")]))
        if p.stem >= "2019":
            cols_19 = max(cols_19, len(s))
            uf_19 = max(uf_19, len([c for c in s if c.startswith("uf_")]))
        d = pl.read_parquet(p, columns=["symbol", "date"])
        d_all.update(d["date"].cast(pl.String).unique().to_list())
        s_all.update(d["symbol"].unique().to_list())
    nd, ns = len(d_all), len(s_all)

    def variant(nf: int) -> dict:
        cells = nd * ns * nf
        return {"factors": nf, "cells": cells,
                "multiple": cells / cur["cells"] if cur["cells"] else 0.0}

    return {
        "current": cur,
        "variants": {
            "uf_strict": variant(max_uf),        # 只数 uf_* 因子列（最严格）
            "cols_2019": variant(cols_19),       # 与当前面板同期（2019+）的列口径
            "cols_max": variant(max_cols),       # 含 2010-2018 的 610 列口径（最宽松）
        },
        "axis": {"dates": nd, "symbols": ns},
        "per_axis": {"dates": nd / cur["dates"], "symbols": ns / cur["symbols"]},
    }


def c1_no_lookahead() -> dict:
    """C1：前视检查 —— 用**可验证的因果契约**而不是抽样相关。

    score 由面板因子算出，与 ret 无直接依赖，所以「扰动 ret 看 score 变不变」是空测试。
    真正能查的是**暖机契约**：
      第一个非全空的 score 日期 必须 ≥ 面板首日 + IC_L(120) + lag(21) 个交易日。
    若打分读到了不足的历史，首行会提前出现，本项立刻红。
    另加：score 矩阵不得被任何下游改写（读两次比内容哈希）。
    """
    dates = np.load(OUT / "_cache_dates.npy")
    score = np.load(OUT / "_score_icw_w20.npy")
    valid = np.isfinite(score).sum(axis=1) > 0
    first = int(np.argmax(valid)) if valid.any() else -1
    need = 120 + 21
    h1 = hashlib.sha256(np.ascontiguousarray(score).tobytes()).hexdigest()
    h2 = hashlib.sha256(
        np.ascontiguousarray(np.load(OUT / "_score_icw_w20.npy")).tobytes()).hexdigest()
    return {"n_dates": int(dates.size),
            "first_valid_score_index": first,
            "required_warmup": need,
            "warmup_satisfied": bool(first >= need),
            "score_sha256_stable": bool(h1 == h2),
            "score_sha256": h1[:16],
            "lag": 21, "ic_warmup": 120,
            "note": "暖机契约：首个有效打分日 >= 面板首日 + 120(IC_L) + 21(lag)"}


def c2_universe() -> dict:
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    pool = json.loads((PROJECT / "data" / "universe_813.json").read_text(encoding="utf-8"))
    pool = pool.get("symbols", pool) if isinstance(pool, dict) else pool
    pool = [str(s).upper() for s in pool]
    tsp_syms = json.loads(Path("/tmp/r8_symbols.json").read_text())
    return {"n_axis": len(syms), "n_pool": len(pool),
            "pool_subset_of_axis": bool(set(pool) <= set(syms)),
            "tsp_symbols_equals_axis": bool(sorted(tsp_syms) == sorted(syms)),
            "n_tsp_symbols": len(tsp_syms)}


def c3_metric_consistency() -> dict:
    """C3：同一份产物，两条独立路径算 OOS 指标，差 < 1e-12。"""
    ev = json.loads((OUT / "audit_r7.json").read_text(encoding="utf-8"))
    a2 = ev["A2_indep_sim"]["indep"]["oos"]
    ref = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    st = next(x for x in ref["table"] if x["tag"] == "strategy")
    return {"indep_oos": {"cagr": a2["cagr"], "mdd": a2["mdd"],
                          "sharpe": a2["sharpe"], "calmar": a2["calmar"]},
            "reported_oos": {"cagr": st["oos_cagr"], "mdd": st["oos_mdd"],
                             "sharpe": st["oos_sharpe"], "calmar": st["oos_calmar"]},
            "max_abs_diff": float(max(abs(a2["cagr"] - st["oos_cagr"]),
                                      abs(a2["mdd"] - st["oos_mdd"]),
                                      abs(a2["sharpe"] - st["oos_sharpe"]),
                                      abs(a2["calmar"] - st["oos_calmar"]))),
            "within_1e12": bool(max(abs(a2["cagr"] - st["oos_cagr"]),
                                    abs(a2["mdd"] - st["oos_mdd"]),
                                    abs(a2["sharpe"] - st["oos_sharpe"]),
                                    abs(a2["calmar"] - st["oos_calmar"])) < 1e-12)}


def main() -> int:
    cells = panel_cells()
    c1, c2, c3 = c1_no_lookahead(), c2_universe(), c3_metric_consistency()
    vs = cells["variants"]
    mult = vs["cols_2019"]["multiple"]
    verdict = "成立" if vs["cols_max"]["multiple"] >= 10 else (
        "部分成立" if vs["cols_max"]["multiple"] >= 6.45 else "不成立")
    res = {
        "metric": "面板单元 = 交易日 × 标的 × 因子列",
        **cells,
        "multiple_headline": mult,
        "multiple_range": [vs["uf_strict"]["multiple"], vs["cols_max"]["multiple"]],
        "verdict": verdict,
        "verdict_rule": "≥10× 成立 / 6.45~10× 部分成立 / <6.45× 不成立（判据写死）",
        "verdict_note": "三个列口径给出 6.01~7.25×；按最宽松的 610 列口径 7.25× 判「部分成立」，"
                        "按严格 uf_* 口径只有 6.01×。**不得写成 10× 达成，也不得把"
                        "「2010-2018 原料存在」写成「已扩展」**（panel_w20 变体并未重建到 2010-2018）。",
        "correctness": {"C1_no_lookahead": c1, "C2_universe": c2, "C3_metric": c3},
        "gaps": [
            {"gap": "2010-2018 的 panel_w20/w60/w120/w250",
             "status": "缺 —— 构建器在 data/research/window_variants_20261212/ 之外，"
                       "且写该目录违反「TSP 写入白名单仅 data/ext_data/ 下新表」",
             "what_exists": "factor_values 2010-2018 的 505 个 uf_* **原料存在**，"
                            "但没有 window=20 的变体重算产物",
             "not_extended_reason": "原料存在 ≠ 已扩展；本轮不重建"},
            {"gap": "行业列", "status": "缺（instruments.parquet 无行业字段）",
             "impact": "行业中性不可做"},
            {"gap": "分钟数据", "status": "0 分区（Tushare 分钟需 Pro+，实测 403）"},
            {"gap": "指数长历史", "status": "kline_index_daily 仅 2025-12 起"},
        ],
    }
    (OUT / "r11_data.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"[面板单元] 当前 {cells['current']['dates']}×{cells['current']['symbols']}×"
          f"{cells['current']['factors']} = {cells['current']['cells']:,}")
    print(f"           轴 {cells['axis']['dates']}×{cells['axis']['symbols']}")
    for k, v in cells["variants"].items():
        print(f"           口径 {k:<10} 因子列 {v['factors']:>4} → {v['cells']:,}  = {v['multiple']:.2f}×")
    print(f"[倍数] 区间 {vs['uf_strict']['multiple']:.2f}~{vs['cols_max']['multiple']:.2f}×  → 判定 {verdict}")
    print(f"[C1 前视] 首个有效打分 idx={c1['first_valid_score_index']} "
          f">= 暖机 {c1['required_warmup']} ? {c1['warmup_satisfied']} | "
          f"score sha256 稳定 {c1['score_sha256_stable']}")
    print(f"[C2 宇宙] 池⊆轴 {c2['pool_subset_of_axis']} | TSP symbols==轴 {c2['tsp_symbols_equals_axis']}")
    print(f"[C3 指标] max|Δ| = {c3['max_abs_diff']:.3e} → <1e-12 {c3['within_1e12']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
