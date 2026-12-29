#!/usr/bin/env python3
"""R77 — 把 out/r77_candidate_nav.parquet 渲染成一个自包含 HTML 净值曲线画廊。

每个候选（round+name）一张小图：IS（2020–2024）蓝线 + OOS（2025–2026）橙线，
标出末值与关键指标。无外部依赖，单文件。
用法：../backend/.venv/bin/python scripts/r77_nav_html.py
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _spark(vals: list[float], color: str, w: int, h: int) -> str:
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1.0
    n = len(vals)
    pts = []
    for i, v in enumerate(vals):
        x = 2 + (w - 4) * i / max(1, n - 1)
        y = h - 2 - (h - 4) * (v - lo) / rng
        pts.append(f"{x:.1f},{y:.1f}")
    return f'<polyline fill="none" stroke="{color}" stroke-width="1.2" points="{" ".join(pts)}"/>'


def main() -> int:
    df = pl.read_parquet(OUT / "r77_candidate_nav.parquet")
    summ = json.loads((OUT / "r77_candidate_nav_summary.json").read_text(encoding="utf-8"))
    by_name = {(x["round"], x["name"]): x for x in summ.get("items", [])}
    # 与 r52 搜索日志对齐（oos_calmar 等）
    try:
        slog = json.loads((OUT / "r52_search_log.json").read_text(encoding="utf-8"))
        metrics = {c["name"]: c for c in slog.get("candidates", [])}
    except Exception:  # noqa: BLE001
        metrics = {}

    groups = df.partition_by(["round", "name"], as_dict=False)
    blocks = []
    for g in groups:
        rnd = g["round"][0]
        nm = g["name"][0]
        is_v = g.filter(pl.col("window") == "is").sort("date")["nav"].to_list()
        oos_v = g.filter(pl.col("window") == "oos").sort("date")["nav"].to_list()
        m = metrics.get(nm, {})
        fin_is = is_v[-1] if is_v else float("nan")
        fin_oos = oos_v[-1] if oos_v else float("nan")
        tag = ""
        if m:
            tag = (f"Calmar {m.get('oos_calmar', 0):.2f} · CAGR {m.get('oos_cagr', 0) * 100:.1f}% · "
                   f"MDD {m.get('oos_mdd', 0) * 100:.1f}%")
        svg = (f'<svg width="300" height="90" viewBox="0 0 300 90">'
               f'{_spark(is_v, "#3b82f6", 300, 90)}{_spark(oos_v, "#f59e0b", 300, 90)}</svg>')
        blocks.append(
            f'<div class="card"><div class="t">{nm}</div><div class="s">{rnd}</div>{svg}'
            f'<div class="v">IS ×{fin_is:.3f} · OOS ×{fin_oos:.3f}</div>'
            f'<div class="m">{tag}</div></div>')

    html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>R77 候选策略净值曲线（{len(blocks)} 条）</title>
<style>
body{{background:#0f172a;color:#e2e8f0;font-family:system-ui,-apple-system,sans-serif;margin:0;padding:20px}}
h1{{font-size:18px;margin:0 0 6px}} .lead{{font-size:12px;opacity:.7;margin-bottom:14px;line-height:1.7}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}}
.card{{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:10px}}
.t{{font-size:13px;font-weight:600}} .s{{font-size:10px;opacity:.55;margin-bottom:4px}}
.v{{font-size:11px;font-variant-numeric:tabular-nums}} .m{{font-size:11px;opacity:.7;margin-top:2px}}
.legend span{{display:inline-block;margin-right:12px;font-size:12px}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}}
</style></head><body>
<h1>候选策略净值曲线 · {len(blocks)} 条</h1>
<div class="lead">每张图：蓝线 = IS（2020-01-02 ~ 2024-12-31），橙线 = OOS（2025-01-01 ~ 2026-12-11）。
纵轴各自独立归一（起点 1.0）；数值为 5 offset 均值日收益的 cumprod。数据：<code>out/r77_candidate_nav.parquet</code>（由 <code>scripts/r77_candidate_nav.py</code> 重跑 R34–R45 lab 捕获）。</div>
<div class="legend"><span><i class="dot" style="background:#3b82f6"></i>IS</span><span><i class="dot" style="background:#f59e0b"></i>OOS</span></div>
<div class="grid">
{''.join(blocks)}
</div></body></html>"""
    p = OUT / "r77_candidate_nav.html"
    p.write_text(html, encoding="utf-8")
    print(f"WROTE {p} ({len(blocks)} candidates, {p.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
