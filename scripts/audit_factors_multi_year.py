#!/usr/bin/env python3
"""跨年因子审计 — 2019..2026 逐年 coverage / std, 找出年际不稳定的因子。

判定(每因子每一年):
    ok           coverage >= 0.5 且 std > 0
    all_null     coverage == 0
    constant     std == 0 或 std 为空 (零方差)
    low_coverage 0 < coverage < 0.5
    missing      该年面板没有这一列

用法:
    backend/.venv/bin/python scripts/audit_factors_multi_year.py 2019 2026
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
import os

# 产物目录: 默认按运行日期分目录, 避免后一次审计覆盖前一次证据
_DEFAULT_TAG = f"factor_audit_multiyear_{__import__('datetime').date.today():%Y%m%d}"
OUT = PROJ / "data" / "research" / os.environ.get("AUDIT_OUT_TAG", _DEFAULT_TAG)
CHUNK = 60


def stats_for_year(year: int) -> dict[str, dict]:
    p = PROJ / "data" / "factor_values" / f"{year}.parquet"
    if not p.exists():
        return {}
    lf = pl.scan_parquet(p)
    cols = [c for c in lf.collect_schema().names() if c not in ("symbol", "date", "quote_ts")]
    n = lf.select(pl.len()).collect().item()
    out: dict[str, dict] = {}
    for i in range(0, len(cols), CHUNK):
        part = cols[i:i + CHUNK]
        exprs = []
        for c in part:
            exprs += [
                pl.col(c).is_not_null().mean().alias(f"{c}__cov"),
                pl.col(c).std().alias(f"{c}__std"),
            ]
        row = lf.select(exprs).collect().to_dicts()[0]
        for c in part:
            out[c] = {"cov": float(row[f"{c}__cov"] or 0.0), "std": row[f"{c}__std"]}
        print(f"  {year} {min(i+CHUNK, len(cols))}/{len(cols)}", flush=True)
    out["__rows__"] = {"cov": n, "std": None}
    return out


def verdict(cov: float, std) -> str:
    if cov <= 0.0:
        return "all_null"
    if std is None or std == 0:
        return "constant"
    if cov < 0.5:
        return "low_coverage"
    return "ok"


def main() -> int:
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 2019
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    OUT.mkdir(parents=True, exist_ok=True)

    per_year: dict[int, dict] = {}
    for y in range(lo, hi + 1):
        print(f"[{y}] 统计…", flush=True)
        per_year[y] = stats_for_year(y)

    all_cols = sorted({c for y in per_year.values() for c in y if c != "__rows__"})
    table = []
    for c in all_cols:
        row = {"factor": c}
        vs = []
        for y in range(lo, hi + 1):
            st = per_year[y].get(c)
            if st is None:
                row[str(y)] = "missing"
                vs.append("missing")
            else:
                v = verdict(st["cov"], st["std"])
                row[str(y)] = round(st["cov"], 4)
                vs.append(v)
        bad = [v for v in vs if v in ("all_null", "constant", "missing")]
        low = [v for v in vs if v == "low_coverage"]
        if not bad and not low:
            row["verdict"] = "stable_ok"
        elif bad:
            row["verdict"] = "broken:" + ",".join(sorted(set(bad)))
        else:
            row["verdict"] = "low_coverage"
        row["n_bad_years"] = len(bad)
        table.append(row)

    df = pl.DataFrame(table).sort(["n_bad_years", "factor"], descending=[True, False])
    df.write_csv(OUT / "multiyear_audit.csv")

    import collections
    cnt = collections.Counter(r["verdict"] for r in table)
    lines = [
        f"# 跨年因子审计（{lo}–{hi}）", "",
        f"- 因子总数：**{len(table)}**",
        f"- 年份：{lo}–{hi}（{hi-lo+1} 年）", "",
        "## 汇总", "", "| verdict | 数量 |", "|---|---|",
    ]
    for k, v in cnt.most_common():
        lines.append(f"| {k} | {v} |")

    broken = [r for r in table if r["verdict"].startswith("broken")]
    lowc = [r for r in table if r["verdict"] == "low_coverage"]
    for title, items in (("有问题的因子（恒定/全空/缺列）", broken),
                         ("低覆盖因子（<50%）", lowc)):
        if not items:
            continue
        lines += ["", f"## {title}（{len(items)}）", "",
                  "| factor | " + " | ".join(str(y) for y in range(lo, hi + 1)) + " | verdict |",
                  "|---" * (hi - lo + 2) + "|"]
        for r in items[:80]:
            cells = " | ".join(str(r[str(y)]) for y in range(lo, hi + 1))
            lines.append(f"| {r['factor']} | {cells} | {r['verdict']} |")
        if len(items) > 80:
            lines.append(f"| … 其余 {len(items)-80} 个见 CSV | | | |")

    (OUT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({
        "years": [lo, hi], "factors": len(table), "verdicts": dict(cnt),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n汇总: {dict(cnt)}")
    print(f"产物: {OUT/'multiyear_audit.csv'} / REPORT.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
