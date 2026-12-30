#!/usr/bin/env python3
"""R77 — 把候选净值曲线画成自包含 HTML：连续时间轴（IS+OOS 拼成一条）+ 沪深300 同轴基准。

口径（用户纠正后的要求）：
  - IS（2020-01-02~2024-12-31）与 OOS（2025-01-01~2026-12-11）是**连续**时间轴，
    拼成一条 2020→2026 的 NAV，起点归一 1.0；不再两段各自归一化后并排。
  - 对比基准 = 沪深 300（000300.SH，out/r77_hs300.csv，Tushare index_daily）同轴归一化。

用法：../backend/.venv/bin/python scripts/r77_nav_html.py
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def _spark2(a: list[float], b: list[float], w: int, h: int) -> str:
    lo = min(min(a), min(b))
    hi = max(max(a), max(b))
    rng = (hi - lo) or 1.0
    n = len(a)

    def poly(vals, color, width, dash=""):
        pts = []
        for i, v in enumerate(vals):
            x = 2 + (w - 4) * i / max(1, n - 1)
            y = h - 2 - (h - 4) * (v - lo) / rng
            pts.append(f"{x:.1f},{y:.1f}")
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<polyline fill="none" stroke="{color}" stroke-width="{width}"{d} points="{" ".join(pts)}"/>'

    return poly(b, "#94a3b8", 1.0, "4 3") + poly(a, "#3b82f6", 1.4)


def main() -> int:
    df = pl.read_parquet(OUT / "r77_candidate_nav.parquet")
    hs = pl.read_csv(OUT / "r77_hs300.csv")
    hs_map = dict(zip(hs["date"].to_list(), hs["close"].to_list(), strict=True))
    first_close = None
    all_dates = sorted(set(df["date"].to_list()))
    for d in all_dates:
        if hs_map.get(d):
            first_close = hs_map[d]
            break
    if not first_close:
        raise SystemExit("out/r77_hs300.csv 的日期与候选净值日期没有交集")

    metrics = {}
    try:
        slog = json.loads((OUT / "r52_search_log.json").read_text(encoding="utf-8"))
        metrics = {c["name"]: c for c in slog.get("candidates", [])}
    except Exception:  # noqa: BLE001
        pass
    # 连续时间轴上的指标（vs 沪深300）—— out/r77_nav_metrics.csv
    nm_metrics = {}
    mp = OUT / "r77_nav_metrics.csv"
    if mp.is_file():
        for row in pl.read_csv(mp).to_dicts():
            nm_metrics[(row["round"], row["name"])] = row
    hs_full_cagr = next(iter(nm_metrics.values()))["hs_cagr"] if nm_metrics else None

    blocks = []
    for g in df.partition_by(["round", "name"], as_dict=False):
        rnd, nm = g["round"][0], g["name"][0]
        gg = g.sort("date")
        is_v = gg.filter(pl.col("window") == "is")["nav"].to_list()
        oos_v = gg.filter(pl.col("window") == "oos")["nav"].to_list()
        if not is_v or not oos_v:
            continue
        cont = is_v + [is_v[-1] * v for v in oos_v]
        dates = gg["date"].to_list()
        bench = []
        for d in dates:
            c = hs_map.get(d)
            if c:
                bench.append(c / first_close)
            else:
                bench.append(bench[-1] if bench else 1.0)
        m = metrics.get(nm, {})
        mm = nm_metrics.get((rnd, nm), {})
        if mm:
            tag = (f"连续：CAGR {mm['cagr'] * 100:.1f}% · MDD {mm['mdd'] * 100:.1f}% · Calmar {mm['calmar']:.2f}"
                   f" · 超额 CAGR {mm['excess_cagr_pp']:+.1f}pp · 相对沪深300 ×{mm['excess_mult']:.2f}")
            tag2 = (f"（OOS 2025-01~2026-12：CAGR {m.get('oos_cagr', 0) * 100:.1f}% · "
                    f"MDD {m.get('oos_mdd', 0) * 100:.1f}% · Calmar {m.get('oos_calmar', 0):.2f}）") if m else ""
        else:
            tag = (f"Calmar {m.get('oos_calmar', 0):.2f} · CAGR {m.get('oos_cagr', 0) * 100:.1f}% · "
                   f"MDD {m.get('oos_mdd', 0) * 100:.1f}%") if m else ""
            tag2 = ""
        blocks.append(
            f'<div class="card"><div class="t">{nm}</div>'
            f'<div class="s">{rnd} · 2020-01-02→2026-12-11 连续</div>'
            f'<svg width="300" height="96" viewBox="0 0 300 96">{_spark2(cont, bench, 300, 96)}</svg>'
            f'<div class="v">策略 ×{cont[-1]:.2f} · 沪深300 ×{bench[-1]:.2f}</div>'
            f'<div class="m">{tag}<br><span style="opacity:.55">{tag2}</span></div></div>')

    html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>R77 候选策略净值曲线（连续 2020→2026 + 沪深300）</title>
<style>
body{{background:#0f172a;color:#e2e8f0;font-family:system-ui,-apple-system,sans-serif;margin:0;padding:20px}}
h1{{font-size:18px;margin:0 0 6px}} .lead{{font-size:12px;opacity:.75;margin-bottom:14px;line-height:1.7}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}}
.card{{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:10px}}
.t{{font-size:13px;font-weight:600}} .s{{font-size:10px;opacity:.55;margin-bottom:4px}}
.v{{font-size:11px;font-variant-numeric:tabular-nums}} .m{{font-size:11px;opacity:.7;margin-top:2px}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}}
</style></head><body>
<h1>候选策略净值曲线 · {len(blocks)} 条（连续 2020→2026）</h1>
<div class="lead">每条候选：<b>蓝线</b>=策略 NAV（IS 2020-01-02~2024-12-31 与 OOS 2025-01-01~2026-12-11 <b>首尾相接</b>，起点 1.0）；<b>灰虚线</b>=沪深300（000300.SH）同轴归一化。数值为期末倍数（策略 vs 沪深300）。
数据：<code>out/r77_candidate_nav.parquet</code> + <code>out/r77_hs300.csv</code>（Tushare index_daily 000300.SH 2019-01-02~2026-12-29，1939 行）。<br>
<b>同轴沪深300</b>：CAGR {hs_full_cagr * 100:.1f}% · MDD {next(iter(nm_metrics.values()))['hs_mdd'] * 100:.1f}% · Calmar {next(iter(nm_metrics.values()))['hs_calmar']:.2f}（2020-01-02→2026-12-11）。指标口径：5 offset 均值日收益 cumprod，起点 1.0。</div>
<div style="margin-bottom:10px"><span class="dot" style="background:#3b82f6"></span>策略 <span class="dot" style="background:#94a3b8;margin-left:14px"></span>沪深300</div>
<div class="grid">
{''.join(blocks)}
</div></body></html>"""
    p = OUT / "r77_candidate_nav.html"
    p.write_text(html, encoding="utf-8")
    print(f"WROTE {p} ({len(blocks)} candidates, {p.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
