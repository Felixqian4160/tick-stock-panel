"""R10 IS/OOS 选参结果页 —— 从 out/r10_sym/*.json 直接读，不重算。

口径：全部请求显式传 symbols=1337 面板清单（不传会让 filter_history 用全市场算闸门，
      实测 19.00%/652 笔 → 12.35%/677 笔，结论会整体偏移）。
用法: backend/.venv/bin/python hermes_bridge/scripts/r10_sym_report.py <out.html>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
SRC = BRIDGE / "out" / "r10_sym"

GROUPS = [
    ("eq", "等权（无 policy，R7 定稿口径）"),
    ("iv", "逆波动加权 vol_window=60"),
    ("dd", "逆波动 + 回撤预算缩放 dd_span=0.10"),
]
SEGMENTS = [("2020_2021", "2020-01-13~2021-12-31"),
            ("2022_2023", "2022-01-01~2023-12-31"),
            ("2024", "2024-01-01~2024-12-31")]


def load(tag: str) -> dict | None:
    f = SRC / f"{tag}.json"
    if not f.exists():
        return None
    return json.load(open(f, encoding="utf-8"))["stats"]


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else BRIDGE / "out" / "r10_sym_report.html"

    is_rows, is_means = [], {}
    for key, label in GROUPS:
        cells, calmars, anns, mdds = [], [], [], []
        for seg, _ in SEGMENTS:
            s = load(f"{key}_{seg}")
            if not s:
                cells.append("<td>—</td>")
                continue
            calmars.append(s["calmar"])
            anns.append(s["annual_return"])
            mdds.append(s["max_drawdown"])
            cells.append(f"<td>{s['annual_return']*100:.2f}% / {s['max_drawdown']*100:.2f}%"
                         f" / <b>{s['calmar']:.2f}</b></td>")
        n = len(calmars)
        if n:
            is_means[key] = (sum(calmars) / n, sum(anns) / n * 100, sum(mdds) / n * 100)
            cells.append(f"<td><b>{sum(calmars)/n:.3f}</b></td>")
        else:
            cells.append("<td>—</td>")
        is_rows.append(f"<tr><td>{label}</td>{''.join(cells)}</tr>")

    oos_rows = []
    for key, label in GROUPS:
        s = load(f"{key}_oos")
        if not s:
            oos_rows.append(f"<tr><td>{label}</td><td colspan=6>—</td></tr>")
            continue
        oos_rows.append(
            f"<tr><td>{label}</td>"
            f"<td>{s['annual_return']*100:.2f}%</td><td>{s['max_drawdown']*100:.2f}%</td>"
            f"<td><b>{s['calmar']:.2f}</b></td><td>{s['sharpe']:.2f}</td>"
            f"<td>{s['n_trades']}</td><td>{s['avg_exposure']*100:.1f}%</td></tr>")

    eq_c = is_means.get("eq", (0.0,))[0]
    verdict_rows = []
    for key, label in GROUPS[1:]:
        if key not in is_means:
            continue
        c = is_means[key][0]
        if c < eq_c - 0.02:
            verdict, color = "IS 否决（不如等权）", "#ef4444"
        elif abs(c - eq_c) <= 0.02:
            verdict, color = "IS 无增量", "#8b93a7"
        else:
            verdict, color = "IS 有增量", "#22c55e"
        verdict_rows.append(
            f"<tr><td>{label}</td><td>{c:.3f}</td><td>{eq_c:.3f}</td>"
            f"<td style='color:{color}'>{verdict}</td></tr>")

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>R10 · IS 选参 + OOS 判定（面板口径）</title>
<style>
body{{margin:0;background:#0f1115;color:#e6e8ee;font:14px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:30px 22px 60px}}
h1{{font-size:23px;margin:0 0 6px}}h2{{font-size:16px;margin:28px 0 10px;padding-bottom:7px;border-bottom:1px solid #262b36}}
.sub{{color:#8b93a7;font-size:13px;margin-bottom:20px}}
table{{width:100%;border-collapse:collapse;background:#171a21;border-radius:10px;overflow:hidden}}
th,td{{padding:9px 11px;text-align:right;border-bottom:1px solid #232833;font-variant-numeric:tabular-nums}}
th:first-child,td:first-child{{text-align:left}}
th{{background:#1c202a;color:#8b93a7;font-size:12px;font-weight:500}}
.note{{background:#1a1f2b;border-left:3px solid #3b82f6;padding:12px 16px;border-radius:6px;color:#c3cad9;font-size:13px;margin:14px 0}}
.warn{{border-left-color:#ef4444}}
</style></head><body><div class="wrap">
<h1>R10 · IS 选参 + OOS 判定 — TSP 生产引擎实测</h1>
<div class="sub">策略 custom_hb_r7_full｜symbols=1337 面板清单（显式传）｜50 持仓·20 日换仓·open_t+1·费率 0.02%+滑点 5bp｜成本 0.0014 往返</div>

<h2>① IS 选参：2020-01-13 ~ 2024-12-31（每格 年化 / MDD / Calmar）</h2>
<table><thead><tr><th>配置</th><th>2020-2021</th><th>2022-2023</th><th>2024</th><th>Calmar 均值</th></tr></thead>
<tbody>{''.join(is_rows)}</tbody></table>

<h2>② IS 判定（判据：相对等权基线 ±0.02 之内视为无增量）</h2>
<table><thead><tr><th>配置</th><th>IS Calmar 均值</th><th>等权基线</th><th>判定</th></tr></thead>
<tbody>{''.join(verdict_rows)}</tbody></table>

<h2>③ OOS 判定：2025-01-01 ~ 2026-12-11（只判一次，参数由 IS 选定）</h2>
<table><thead><tr><th>配置</th><th>年化</th><th>最大回撤</th><th>Calmar</th><th>Sharpe</th><th>成交笔数</th><th>平均暴露</th></tr></thead>
<tbody>{''.join(oos_rows)}</tbody></table>

<div class="note warn"><b>结论（如实）</b>：逆波动加权与回撤预算缩放在 <b>IS 上都不优于等权</b>，
按「IS 只选参」的纪律<b>不采用</b>。回撤预算缩放的 OOS Calmar 高于等权，
但它在 IS 上明显更差 —— 属典型 OOS 好看、IS 否决，不作为改进。</div>

<div class="note"><b>口径警告</b>：本页所有请求都显式传 <code>symbols</code>（1337 只面板清单）。
不传时引擎会装全市场，策略 <code>filter_history</code> 用全市场算 breadth/momentum 闸门，
同配置实测从 19.00% / 652 笔 变成 12.35% / 677 笔。此前不传 symbols 的结论已作废。</div>

<div class="note"><b>确定性</b>：同一请求体两次运行（间隔约 50 分钟、跨一次 tsp-update git reset），
652 笔逐笔完全相同（0 条差异），年化 / MDD / Sharpe / Calmar / 胜率 / 盈亏比 / 暴露全部逐位一致。</div>
</div></body></html>"""
    out.write_text(html, encoding="utf-8")
    print(f"[out] {out} ({out.stat().st_size} bytes)")
    for k, v in is_means.items():
        print(f"  IS {k}: Calmar均值={v[0]:.3f} 年化均值={v[1]:.2f}% MDD均值={v[2]:.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
