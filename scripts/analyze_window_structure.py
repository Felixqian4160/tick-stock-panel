#!/usr/bin/env python3
"""分析 535 个已落列因子的窗口结构, 为 20/60/120/250 四套面板做准备。

分类:
  - window_eligible : 公式含"可替换回看窗口"(ts_* / rolling_* / decay_linear / ts_argmax ...)
  - no_window       : 无窗口算子, 四套面板原样复制
  - fixed_window    : 有窗口但属公式固有语义(如 alpha101 #101 的固定 20), 不可替换
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
FACTOR_DIR = PROJ / "data" / "user_data" / "custom_factors"
YEAR = 2025

# DSL 语法: ts_mean(x, n)
WINDOW_OP_RE = re.compile(
    r"\b(ts_mean|ts_std|ts_sum|ts_max|ts_min|ts_rank|ts_zscore|ts_quantile|ts_argmax|"
    r"decay_linear|ts_corr|ts_cov|ts_delta|ts_delay|ts_sma|ts_ema)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)"
)
# python 语法: x.rolling_mean(21) / x.rolling_std(20, min_samples=20)
PY_ROLLING_RE = re.compile(
    r"\.(rolling_mean|rolling_std|rolling_sum|rolling_max|rolling_min|rolling_median|"
    r"rolling_rank|rolling_quantile|rolling_skew|rolling_kurtosis|rolling_var|"
    r"rolling_count|rolling_mad|rolling_map)\s*\(\s*(\d+)"
)
BASE_WINDOWS = {20, 60, 120, 250}
# 常见窗口数字(用于识别"这个数字是不是窗口")
WINDOW_NUMS = {3, 5, 6, 9, 10, 12, 14, 15, 18, 20, 21, 24, 25, 26, 30, 40, 50,
               55, 60, 63, 90, 100, 120, 126, 180, 200, 240, 250, 252, 500, 525}


def classify_formula(formula: str) -> tuple[str, list[str]]:
    """返回 (类别, 命中的窗口算子列表)。同时识别 DSL 与 python 两种写法。"""
    if not formula:
        return "no_window", []
    hits = [m.group(1) for m in WINDOW_OP_RE.finditer(formula)]
    hits += [m.group(1) for m in PY_ROLLING_RE.finditer(formula)]
    if not hits:
        return "no_window", []
    return "window_eligible", hits


def main() -> int:
    src = PROJ / "data" / "factor_values" / f"{YEAR}.parquet"
    import polars as pl

    cols = [c for c in pl.scan_parquet(src).collect_schema().names()
            if c.startswith("uf_")]
    print(f"{YEAR} 面板因子列: {len(cols)}")

    buckets: dict[str, list[str]] = {"window_eligible": [], "no_window": []}
    op_counter: Counter[str] = Counter()
    num_counter: Counter[int] = Counter()
    missing_def: list[str] = []

    for col in cols:
        fid = col if col.startswith("uf_") else f"uf_{col}"
        path = FACTOR_DIR / f"{fid}.json"
        if not path.exists():
            missing_def.append(fid)
            continue
        formula = json.loads(path.read_text(encoding="utf-8")).get("formula") or ""
        kind, hits = classify_formula(formula)
        buckets[kind].append(fid)
        for h in hits:
            op_counter[h] += 1
        for n in re.findall(r"\b(\d{1,4})\b", formula):
            v = int(n)
            if v in WINDOW_NUMS:
                num_counter[v] += 1

    print(f"\n可替换窗口因子: {len(buckets['window_eligible'])}")
    print(f"无窗口因子    : {len(buckets['no_window'])}")
    print(f"缺定义文件    : {len(missing_def)} {missing_def[:5]}")

    print("\n窗口算子使用频次:")
    for op, n in op_counter.most_common():
        print(f"  {op:16s} {n}")

    print("\n公式中最常见的窗口数字:")
    for v, n in num_counter.most_common(18):
        mark = " (四套基准值)" if v in BASE_WINDOWS else ""
        print(f"  {v:4d}  {n:4d} 次{mark}")

    out = PROJ / "data" / "research" / "window_panel_plan_20261215"
    out.mkdir(parents=True, exist_ok=True)
    (out / "classification.json").write_text(
        json.dumps({k: sorted(v) for k, v in buckets.items()}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n分类结果 -> {out / 'classification.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
