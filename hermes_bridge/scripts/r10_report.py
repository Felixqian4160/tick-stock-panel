"""R10 可行性证明报告生成器：把 TSP 原生回测的真实响应渲染成自包含 HTML。

只读本地 JSON（由 POST /api/backtest/strategy/run 的真实响应保存而来），
不重算、不伪造任何数字 —— 图表和表格全部直接来自 equity_curve / trades / stats。

用法:
    backend/.venv/bin/python hermes_bridge/scripts/r10_report.py \
        --run /tmp/r10_tsp_full_dd.json:逆波动+回撤预算(span=0.15) \
        --run /tmp/r10_tsp_full_invvol.json:逆波动等权对照 \
        --out out/r10_report.html
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _f(x, nd=4):
    return None if x is None else round(float(x), nd)


def load_run(spec: str) -> dict:
    path, _, label = spec.partition(":")
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    s = d["stats"]
    ec = d["equity_curve"]
    return {
        "label": label or Path(path).stem,
        "path": path,
        "stats": {k: s.get(k) for k in (
            "total_return", "annual_return", "max_drawdown", "sharpe", "sortino",
            "calmar", "win_rate", "profit_factor", "n_trades", "avg_exposure")},
        "config": {k: d["config"].get(k) for k in (
            "strategy_id", "start", "end", "fees_pct", "slippage_bps",
            "max_positions", "initial_capital", "holding_days", "matching",
            "position_sizing", "position_policy", "position_policy_params")},
        "equity": [(r["date"], r["value"], r.get("exposure")) for r in ec],
        "bench": [(r["date"], r["value"]) for r in (d.get("benchmark_curve") or [])],
        "n_equity": len(ec),
    }


def norm(series: list[tuple]) -> list[tuple[str, float]]:
    """把 (date, value[, exposure]) 三元/二元序列归一化到起点=100。"""
    if not series:
        return []
    base = series[0][1]
    return [(row[0], row[1] / base * 100.0) for row in series]


CSS = """
:root{--bg:#0f1115;--card:#171a21;--fg:#e6e8ee;--mut:#8b93a7;--ok:#22c55e;--bad:#ef4444;--acc:#3b82f6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:24px;margin:0 0 6px}h2{font-size:17px;margin:32px 0 12px;padding-bottom:8px;
border-bottom:1px solid #262b36}
.sub{color:var(--mut);font-size:13px;margin-bottom:22px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.kpi{background:var(--card);border:1px solid #232833;border-radius:10px;padding:14px 16px}
.kpi .k{color:var(--mut);font-size:12px}.kpi .v{font-size:22px;font-weight:600;margin-top:4px}
.pos{color:var(--ok)}.neg{color:var(--bad)}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:10px;overflow:hidden}
th,td{padding:9px 12px;text-align:right;border-bottom:1px solid #232833;font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left}
th{background:#1c202a;color:var(--mut);font-weight:500;font-size:12px}
tr:last-child td{border-bottom:none}
.tag{display:inline-block;padding:1px 8px;border-radius:999px;background:#1f2937;
color:#93c5fd;font-size:12px;margin-right:6px}
.note{background:#1a1f2b;border-left:3px solid var(--acc);padding:12px 16px;border-radius:6px;
color:#c3cad9;font-size:13px;margin:16px 0}
svg{background:var(--card);border:1px solid #232833;border-radius:10px;width:100%;height:auto}
.legend{display:flex;gap:18px;color:var(--mut);font-size:12px;margin:8px 0 0 4px}
.dot{display:inline-block;width:10px;height:3px;vertical-align:middle;margin-right:6px}
"""


def svg_curve(runs: list[dict], w=1120, h=380) -> str:
    pad_l, pad_r, pad_t, pad_b = 58, 18, 16, 34
    allv = []
    for r in runs:
        allv += [v for _, v in norm(r["equity"])]
        allv += [v for _, v in norm(r["bench"])]
    if not allv:
        return "<p>无数据</p>"
    lo, hi = min(allv), max(allv)
    rng = (hi - lo) or 1.0
    hi += rng * 0.06
    lo -= rng * 0.06
    rng = hi - lo
    colors = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7"]
    n = max(len(r["equity"]) for r in runs) - 1 or 1

    def px(i, v, total):
        x = pad_l + (w - pad_l - pad_r) * (i / (total - 1 if total > 1 else 1))
        y = pad_t + (h - pad_t - pad_b) * (1 - (v - lo) / rng)
        return x, y

    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']
    for k in range(5):
        y = pad_t + (h - pad_t - pad_b) * k / 4
        v = hi - rng * k / 4
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w-pad_r}" y2="{y:.1f}" '
                     f'stroke="#262b36" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" fill="#8b93a7" font-size="11" '
                     f'text-anchor="end">{v:.0f}</text>')
    parts.append(f'<line x1="{pad_l}" y1="{pad_t + (h-pad_t-pad_b)*(1-(100-lo)/rng):.1f}" '
                 f'x2="{w-pad_r}" y2="{pad_t + (h-pad_t-pad_b)*(1-(100-lo)/rng):.1f}" '
                 f'stroke="#4b5563" stroke-dasharray="4 4" stroke-width="1"/>')
    for ci, r in enumerate(runs):
        pts = norm(r["equity"])
        if not pts:
            continue
        d = " ".join(f"{px(i, v, n)[0]:.1f},{px(i, v, n)[1]:.1f}" for i, (_, v) in enumerate(pts))
        parts.append(f'<polyline points="{d}" fill="none" stroke="{colors[ci % 4]}" '
                     f'stroke-width="2"/>')
    b = runs[0]["bench"]
    if b:
        pts = norm(b)
        d = " ".join(f"{px(i, v, n)[0]:.1f},{px(i, v, n)[1]:.1f}" for i, (_, v) in enumerate(pts))
        parts.append(f'<polyline points="{d}" fill="none" stroke="#6b7280" '
                     f'stroke-width="1.4" stroke-dasharray="5 4"/>')
    parts.append(f'<text x="{pad_l}" y="{h-10}" fill="#8b93a7" font-size="11">'
                 f'{runs[0]["equity"][0][0]}</text>')
    parts.append(f'<text x="{w-pad_r}" y="{h-10}" fill="#8b93a7" font-size="11" '
                 f'text-anchor="end">{runs[0]["equity"][-1][0]}</text>')
    parts.append("</svg>")
    legend = "".join(
        f'<span><i class="dot" style="background:{colors[i % 4]}"></i>{r["label"]}</span>'
        for i, r in enumerate(runs))
    if b:
        legend += '<span><i class="dot" style="background:#6b7280"></i>上证指数（归一）</span>'
    return "".join(parts) + f'<div class="legend">{legend}</div>'


def fmt_pct(x, nd=2):
    return "—" if x is None else f"{x*100:.{nd}f}%"


def render(runs: list[dict], title: str, subtitle: str) -> str:
    kpis = []
    for r in runs:
        s = r["stats"]
        cls = "pos" if (s["total_return"] or 0) >= 0 else "neg"
        kpis.append(f"""<div class="kpi"><div class="k">{r['label']}</div>
<div class="v {cls}">{fmt_pct(s['total_return'])}</div>
<div class="k">累计收益</div></div>""")
    rows = []
    fields = [("annual_return", "年化", fmt_pct), ("max_drawdown", "最大回撤", fmt_pct),
              ("sharpe", "Sharpe", lambda v: "—" if v is None else f"{v:.2f}"),
              ("calmar", "Calmar", lambda v: "—" if v is None else f"{v:.2f}"),
              ("win_rate", "胜率", fmt_pct), ("profit_factor", "盈亏比",
                                             lambda v: "—" if v is None else f"{v:.2f}"),
              ("n_trades", "成交笔数", lambda v: "—" if v is None else f"{int(v)}"),
              ("avg_exposure", "平均暴露", fmt_pct)]
    for key, label, fn in fields:
        cells = "".join(f"<td>{fn(r['stats'].get(key))}</td>" for r in runs)
        rows.append(f"<tr><td>{label}</td>{cells}</tr>")
    head = "".join(f"<th>{r['label']}</th>" for r in runs)

    cfg_rows = []
    for k in ("strategy_id", "start", "end", "position_policy", "position_policy_params",
              "max_positions", "holding_days", "matching", "fees_pct", "slippage_bps"):
        cells = "".join(f"<td>{r['config'].get(k)}</td>" for r in runs)
        cfg_rows.append(f"<tr><td>{k}</td>{cells}</tr>")

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{CSS}</style></head><body><div class="wrap">
<h1>{title}</h1>
<div class="sub">{subtitle}</div>
<div class="grid">{''.join(kpis)}</div>
<h2>净值曲线（起点=100，来自 TSP equity_curve 原始响应）</h2>
{svg_curve(runs)}
<h2>关键指标（TSP /api/backtest/strategy/run 的 stats）</h2>
<table><thead><tr><th>指标</th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>
<h2>回测配置（可逐字复现）</h2>
<table><thead><tr><th>参数</th>{head}</tr></thead><tbody>{''.join(cfg_rows)}</tbody></table>
<div class="note">数据来源：本页所有数字均为 TSP 生产引擎
<code>POST http://127.0.0.1:3018/api/backtest/strategy/run</code> 的真实响应
（<code>stats</code> / <code>equity_curve</code>），未做任何二次计算或修饰。
成本：手续费 {fmt_pct(runs[0]['config'].get('fees_pct'))} + 滑点 {runs[0]['config'].get('slippage_bps')} bps；
成交按 <code>{runs[0]['config'].get('matching')}</code>；初始资金
{int(runs[0]['config'].get('initial_capital') or 0):,}。</div>
</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, metavar="PATH:LABEL")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="策略可行性证明 — TSP 生产引擎实测")
    ap.add_argument("--subtitle", default="")
    a = ap.parse_args()
    runs = [load_run(s) for s in a.run]
    html = render(runs, a.title, a.subtitle)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"[out] {out} ({out.stat().st_size} bytes)")
    for r in runs:
        s = r["stats"]
        print(f"  {r['label']}: 年化 {fmt_pct(s['annual_return'])} / MDD {fmt_pct(s['max_drawdown'])}"
              f" / Sharpe {s['sharpe']} / Calmar {s['calmar']} / {int(s['n_trades'])} 笔"
              f" / 暴露 {fmt_pct(s['avg_exposure'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
