#!/usr/bin/env python3
"""全量因子核对 — 595 个注册因子 × 公式 / 落列 / 非空率 / 恒定值

输出:
    data/research/factor_audit_<date>/factors_<year>.csv   逐因子一行
    data/research/factor_audit_<date>/REPORT.md            汇总

判定:
    ok              落列且有有效值
    all_null        落列但 100% 空
    constant        落列但唯一值 <= 1 (零方差)
    low_coverage    非空率 < 50%
    not_materialized 注册了但面板没有这一列
    no_formula      定义里没有 formula 文本

用法:
    backend/.venv/bin/python scripts/audit_all_factors.py [year]
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

import polars as pl

PROJ = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:3018"
CHUNK = 40  # 每批统计列数, 控制内存

# 公式里的回看窗口: rolling_mean(60) / shift(525) / ts_mean(x, 20)
WIN_RE = re.compile(
    r"(?:rolling_[a-z]+\(\s*(\d+)|shift\(\s*(\d+)|ts_[a-z0-9_]+\([^()]{0,40},\s*(\d+))"
)


def fetch_factors() -> list[dict]:
    """优先用离线 registry(与重建同源), 失败再回退 HTTP API。

    API 服务进程的 registry 可能与重建进程不同步(595/607 vs 619),
    用它审计会把"面板里其实有的因子"误判成 not_materialized。
    """
    try:
        sys.path.insert(0, str(PROJ / "backend"))
        from app.factors.registry import all_factors, register_factor
        from app.factors.store import load_all, to_spec

        defs = load_all(PROJ / "data")
        for _ in range(8):
            registered = {f.id for f in all_factors()}
            pending = [d for d in defs if d["id"] not in registered]
            if not pending:
                break
            added = 0
            for d in pending:
                try:
                    register_factor(to_spec(d))
                    added += 1
                except Exception:  # noqa: BLE001 - 注册失败留给审计统计
                    pass
            if added == 0:
                break
        out = []
        for f in all_factors():
            out.append({
                "id": f.id,
                "kind": getattr(f, "kind", None),
                "status": getattr(f, "status", None),
                "group": getattr(f, "group", None),
                "lang": getattr(f, "lang", None),
                "direction": getattr(f, "direction", None),
                "formula": getattr(f, "formula", None),
            })
        print(f"因子清单来源: 离线 registry ({len(out)})", flush=True)
        return out
    except Exception as exc:  # noqa: BLE001
        print(f"离线 registry 不可用({exc}), 回退 API", flush=True)
        raw = urllib.request.urlopen(f"{BASE_URL}/api/factors", timeout=60).read()
        d = json.loads(raw)
        items = d if isinstance(d, list) else d.get("factors", d.get("items", []))
        print(f"因子清单来源: API ({len(items)})", flush=True)
        return items


def window_max(formula: str) -> int:
    best = 0
    for groups in WIN_RE.findall(formula or ""):
        for g in groups:
            if g:
                best = max(best, int(g))
    return best


def main() -> int:
    year = sys.argv[1] if len(sys.argv) > 1 else "2025"
    out_dir = PROJ / "data" / "research" / f"factor_audit_{date.today().isoformat()}"
    out_dir.mkdir(parents=True, exist_ok=True)

    factors = fetch_factors()
    print(f"API 注册因子: {len(factors)}", flush=True)

    src = PROJ / "data" / "factor_values" / f"{year}.parquet"
    lf = pl.scan_parquet(src)
    cols = lf.collect_schema().names()
    # 中间因子已拆到独立表(列名 mid_*), 其原始 id 为 uf_mid_*, 一并视为"已落列"
    mid_src = PROJ / "data" / "factor_values_mid" / f"{year}.parquet"
    mid_map: dict[str, str] = {}
    if mid_src.exists():
        for c in pl.scan_parquet(mid_src).collect_schema().names():
            if c.startswith("mid_"):
                mid_map[f"uf_{c}"] = c            # mid_conda_55 -> uf_mid_conda_55
                mid_map[c] = c                    # 兼容直接 mid_ 命名
    colset = set(cols) | set(mid_map)
    all_cols = list(cols) + list(mid_map.values())
    n_rows = lf.select(pl.len()).collect().item()
    print(f"面板 {src.name}: {n_rows} 行, {len(cols)} 列", flush=True)

    # 分批统计: 非空率 / 唯一值数 / 均值 / 标准差 (主表与中间表分别统计)
    present = [f["id"] for f in factors if f["id"] in colset]
    main_set = set(cols)
    stats: dict[str, dict] = {}

    def _collect(frame_lf, names: list[str]) -> None:
        for i in range(0, len(names), CHUNK):
            part = names[i:i + CHUNK]
            exprs = []
            for c in part:
                exprs += [
                    pl.col(c).is_not_null().mean().alias(f"{c}__cov"),
                    pl.col(c).n_unique().alias(f"{c}__nu"),
                    pl.col(c).mean().alias(f"{c}__mean"),
                    pl.col(c).std().alias(f"{c}__std"),
                ]
            row = frame_lf.select(exprs).collect().to_dicts()[0]
            for c in part:
                stats[c] = {
                    "coverage": float(row[f"{c}__cov"] or 0.0),
                    "n_unique": int(row[f"{c}__nu"] or 0),
                    "mean": row[f"{c}__mean"],
                    "std": row[f"{c}__std"],
                }
            print(f"  统计 {min(i+CHUNK, len(names))}/{len(names)}", flush=True)

    main_present = [c for c in present if c in main_set]
    mid_present = [c for c in present if c not in main_set]
    _collect(lf, main_present)
    if mid_present and mid_src.exists():
        lf_mid = pl.scan_parquet(mid_src)
        _collect(lf_mid, [mid_map[c] for c in mid_present])
        for c in mid_present:  # 把 mid_ 列的统计映射回 uf_mid_* id
            stats[c] = stats.pop(mid_map[c])

    rows = []
    for f in factors:
        fid = f["id"]
        fml = f.get("formula") or ""
        st = stats.get(fid)
        if fid not in colset:
            verdict = "not_materialized"
        elif st is None:
            verdict = "no_stats"
        elif st["coverage"] <= 0.0:
            verdict = "all_null"
        elif st["n_unique"] <= 1:
            verdict = "constant"
        elif st["coverage"] < 0.5:
            verdict = "low_coverage"
        else:
            verdict = "ok"
        rows.append({
            "id": fid,
            "kind": f.get("kind"),
            "status": str(f.get("status")),
            "group": f.get("group"),
            "lang": f.get("lang"),
            "direction": f.get("direction"),
            "formula_len": len(fml),
            "window_max": window_max(fml),
            "in_panel": fid in colset,
            "coverage": None if st is None else round(st["coverage"], 6),
            "n_unique": None if st is None else st["n_unique"],
            "mean": None if not st or st["mean"] is None else round(float(st["mean"]), 6),
            "std": None if not st or st["std"] is None else round(float(st["std"]), 6),
            "verdict": verdict,
        })

    df = pl.DataFrame(rows).sort(["verdict", "coverage"], nulls_last=True)
    csv_p = out_dir / f"factors_{year}.csv"
    df.write_csv(csv_p)

    # 汇总
    import collections
    cnt = collections.Counter(r["verdict"] for r in rows)
    kinds = collections.Counter(r["kind"] for r in rows)
    groups = collections.Counter(r["group"] or "(无)" for r in rows)
    by_win = collections.Counter(
        "无窗口" if r["window_max"] == 0 else
        "≤20" if r["window_max"] <= 20 else
        "21-60" if r["window_max"] <= 60 else
        "61-120" if r["window_max"] <= 120 else
        "121-250" if r["window_max"] <= 250 else ">250"
        for r in rows
    )

    def top_items(key: str, n: int = 10):
        return [(r["id"], r[key]) for r in rows
                if r["verdict"] in ("all_null", "constant", "not_materialized", "low_coverage")][:n]

    md = [
        f"# 全量因子核对（{year} 年面板）",
        "",
        f"- 数据源：`{src}`",
        f"- 注册因子：**{len(factors)}**",
        f"- 面板行数：{n_rows:,}，列数：{len(cols)}",
        f"- 落列因子：**{len(present)}**，未落列 **{len(factors) - len(present)}**",
        "",
        "## 判定分布",
        "",
        "| verdict | 数量 |",
        "|---|---|",
    ]
    for k, v in cnt.most_common():
        md.append(f"| {k} | {v} |")
    md += ["", "## 按类型", "", "| kind | 数量 |", "|---|---|"]
    for k, v in kinds.most_common():
        md.append(f"| {k} | {v} |")
    md += ["", "## 按回看窗口", "", "| 区间 | 数量 |", "|---|---|"]
    for k, v in by_win.most_common():
        md.append(f"| {k} | {v} |")
    md += ["", "## 按分组", "", "| group | 数量 |", "|---|---|"]
    for k, v in groups.most_common(15):
        md.append(f"| {k} | {v} |")

    for v in ("all_null", "constant", "not_materialized", "low_coverage"):
        items = [r for r in rows if r["verdict"] == v]
        if not items:
            continue
        md += ["", f"## {v}（{len(items)}）", ""]
        for r in items[:60]:
            md.append(f"- `{r['id']}` · {r['kind']} · {r['group']} · "
                      f"cov={r['coverage']} · n_unique={r['n_unique']} · win={r['window_max']}")
        if len(items) > 60:
            md.append(f"- … 其余 {len(items) - 60} 个见 CSV")

    (out_dir / "REPORT.md").write_text("\n".join(md), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps({
        "year": year, "registered": len(factors), "in_panel": len(present),
        "rows": n_rows, "cols": len(cols),
        "verdicts": dict(cnt), "kinds": dict(kinds), "windows": dict(by_win),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n结果: {dict(cnt)}")
    print(f"产物: {csv_p} / REPORT.md / summary.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
