#!/usr/bin/env python3
"""595 个注册因子逐项核对 — 公式 / 落列 / 空值率 / 判定。

口径:
  注册源  = TSP /api/factors (运行时真源)
  定义源  = data/user_data/custom_factors/*.json
  面板源  = data/factor_values/{year}.parquet (默认取已完好的最新年)

判定:
  ok          落列 + 非空率 > 0 + 非常量
  all_null    落列但 100% 空
  constant    落列但唯一值 <= 1 (零方差, 横截面无信息)
  not_in_panel 注册但面板无此列
  no_definition 有 JSON 定义但未注册成功

用法: python scripts/audit_factor_registry.py [year]
产物: data/research/factor_registry_audit_<date>/{factor_audit.csv, REPORT.md}
"""
from __future__ import annotations

import json
import sys
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
OUT = PROJ / "data" / "research" / f"factor_registry_audit_{date.today().isoformat()}"


def load_registry() -> list[dict]:
    raw = json.loads(urllib.request.urlopen(
        urllib.request.Request("http://127.0.0.1:3018/api/factors"), timeout=60).read())
    return raw if isinstance(raw, list) else raw.get("factors", raw.get("items", []))


def load_definitions() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted((PROJ / "data" / "user_data" / "custom_factors").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        items = d if isinstance(d, list) else d.get("factors", [d])
        for it in items:
            if isinstance(it, dict) and it.get("id"):
                out[it["id"]] = it
    return out


def panel_stats(year: int) -> dict[str, dict]:
    p = PROJ / "data" / "factor_values" / f"{year}.parquet"
    lf = pl.scan_parquet(p)
    cols = lf.collect_schema().names()
    n = lf.select(pl.len()).collect().item()
    stats: dict[str, dict] = {}
    CH = 64
    for i in range(0, len(cols), CH):
        part = cols[i:i + CH]
        exprs = []
        for c in part:
            exprs += [pl.col(c).null_count().alias(f"{c}__nn"),
                      pl.col(c).n_unique().alias(f"{c}__nu")]
        row = lf.select(exprs).collect().to_dicts()[0]
        for c in part:
            nn = row.get(f"{c}__nn") or 0
            stats[c] = {"rows": n, "null_pct": round(100.0 * nn / n, 2) if n else None,
                        "n_unique": row.get(f"{c}__nu")}
    return stats


def main() -> int:
    year = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
    reg = load_registry()
    defs = load_definitions()
    stats = panel_stats(year)
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for it in reg:
        fid = it["id"]
        st = stats.get(fid)
        d = defs.get(fid, {})
        if st is None:
            verdict = "not_in_panel"
        elif (st["null_pct"] or 0) >= 100.0:
            verdict = "all_null"
        elif (st["n_unique"] or 0) <= 1:
            verdict = "constant"
        else:
            verdict = "ok"
        rows.append({
            "id": fid,
            "kind": it.get("kind"),
            "status": it.get("status"),
            "group": it.get("group"),
            "lang": it.get("lang") or d.get("lang"),
            "has_definition": fid in defs,
            "has_formula": bool(d.get("formula")),
            "formula_len": len(str(d.get("formula") or "")),
            "direction": d.get("direction"),
            "in_panel": st is not None,
            "null_pct": st["null_pct"] if st else None,
            "n_unique": st["n_unique"] if st else None,
            "verdict": verdict,
        })

    df = pl.DataFrame(rows).sort(["verdict", "id"])
    df.write_csv(OUT / "factor_audit.csv")

    # 有定义但未注册成功
    registered = {r["id"] for r in rows}
    orphan = sorted(set(defs) - registered)

    cnt = Counter(r["verdict"] for r in rows)
    lines = [
        f"# 因子注册核对 — {date.today().isoformat()}",
        "",
        f"注册源: TSP `/api/factors` = **{len(reg)}** 个；面板: `factor_values/{year}.parquet`",
        f"JSON 定义文件: **{len(defs)}** 个；有定义但未注册: **{len(orphan)}** 个",
        "",
        "## 判定汇总",
        "",
        "| 判定 | 数量 | 含义 |",
        "|---|---|---|",
        f"| ok | {cnt.get('ok', 0)} | 落列、有值、非常量 |",
        f"| all_null | {cnt.get('all_null', 0)} | 落列但 100% 空 |",
        f"| constant | {cnt.get('constant', 0)} | 落列但零方差 |",
        f"| not_in_panel | {cnt.get('not_in_panel', 0)} | 注册但面板无列 |",
        "",
        f"## 有定义未注册 ({len(orphan)})",
        "",
        "```",
        "\n".join(orphan[:60]) or "(无)",
        "```",
        "",
        "## 有问题的因子明细",
        "",
        "| id | kind | 判定 | 空值% | 唯一值 | 有公式 | 分组 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r["verdict"] != "ok":
            lines.append(
                f"| {r['id']} | {r['kind']} | {r['verdict']} | "
                f"{r['null_pct'] if r['null_pct'] is not None else '-'} | "
                f"{r['n_unique'] if r['n_unique'] is not None else '-'} | "
                f"{'Y' if r['has_formula'] else 'N'} | {r['group']} |")
    lines += ["", "## 按 kind 分布", "",
              "| kind | 总数 | ok | all_null | constant | not_in_panel |",
              "|---|---|---|---|---|---|"]
    for kind in sorted({r["kind"] or "-" for r in rows}):
        sub = [r for r in rows if (r["kind"] or "-") == kind]
        c = Counter(r["verdict"] for r in sub)
        lines.append(f"| {kind} | {len(sub)} | {c.get('ok',0)} | {c.get('all_null',0)} | "
                     f"{c.get('constant',0)} | {c.get('not_in_panel',0)} |")
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"注册 {len(reg)} | ok {cnt.get('ok',0)} | all_null {cnt.get('all_null',0)} | "
          f"constant {cnt.get('constant',0)} | not_in_panel {cnt.get('not_in_panel',0)} | "
          f"未注册定义 {len(orphan)}")
    print(f"产物: {OUT/'factor_audit.csv'}  {OUT/'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
