"""R10 IS 选参结果页（HTML 片段渲染）—— 从 out/r10_is/*.json 直接读，不重算。

用法: backend/.venv/bin/python hermes_bridge/scripts/r10_is_report.py <out.html>
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
IS_DIR = BRIDGE / "out" / "r10_is"

GROUPS = [
    ("equal", "等权（无 policy）", "eq_*.json"),
    ("invvol60", "逆波动加权 vol_window=60", "base_*.json"),
    ("vw20", "逆波动加权 vol_window=20", "vw20_*.json"),
    ("vw120", "逆波动加权 vol_window=120", "vw120_*.json"),
    ("dd0.10", "逆波动+回撤预算 dd_span=0.10", "dd0.10_*.json"),
    ("dd0.15", "逆波动+回撤预算 dd_span=0.15", "dd0.15_*.json"),
    ("dd0.20", "逆波动+回撤预算 dd_span=0.20", "dd0.20_*.json"),
]


def load(pat: str) -> list[dict]:
    rows = []
    for f in sorted(glob.glob(str(IS_DIR / pat))):
        with open(f, encoding="utf-8") as fh:
            s = json.load(fh)["stats"]
        rows.append({"file": Path(f).stem, **s})
    return rows


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else BRIDGE / "out" / "r10_is_report.html"
    trs = []
    for _key, label, pat in GROUPS:
        rows = load(pat)
        if len(rows) < 3:
            continue
        c = sum(r["calmar"] for r in rows) / len(rows)
        a = sum(r["annual_return"] for r in rows) / len(rows) * 100
        m = sum(r["max_drawdown"] for r in rows) / len(rows) * 100
        per = " / ".join(f"{r['calmar']:.2f}" for r in rows)
        trs.append(
            f"<tr><td>{label}</td><td>{a:.2f}%</td><td>{m:.2f}%</td>"
            f"<td><b>{c:.2f}</b></td><td style='color:#8b93a7'>{per}</td></tr>")

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>R10 · IS 选参结果（2020-01-13 ~ 2024-12-31 三段均值）</title>
<style>
body{{margin:0;background:#0f1115;color:#e6e8ee;font:14px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1100px;margin:0 auto;padding:30px 22px 60px}}
h1{{font-size:23px;margin:0 0 6px}}
.sub{{color:#8b93a7;font-size:13px;margin-bottom:22px}}
table{{width:100%;border-collapse:collapse;background:#171a21;border-radius:10px;overflow:hidden}}
th,td{{padding:9px 12px;text-align:right;border-bottom:1px solid #232833;font-variant-numeric:tabular-nums}}
th:first-child,td:first-child{{text-align:left}}
th{{background:#1c202a;color:#8b93a7;font-size:12px;font-weight:500}}
.note{{background:#1a1f2b;border-left:3px solid #3b82f6;padding:12px 16px;border-radius:6px;color:#c3cad9;font-size:13px;margin:16px 0}}
</style></head><body><div class="wrap">
<h1>R10 · IS 选参结果 — 2020-01-13 ~ 2024-12-31（三段均值）</h1>
<div class="sub">TSP 生产引擎 /api/backtest/strategy/run 真实响应｜策略 custom_hb_r7_full｜50 持仓 · 20 日 · open_t+1 · 0.02% 费率 + 5bp 滑点</div>
<table><thead><tr><th>配置</th><th>年化（均值）</th><th>MDD（均值）</th><th>Calmar（均值）</th><th>三段 Calmar</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
<div class="note">判据：<b>IS 只选参、OOS 只判定</b>。回撤预算缩放（dd_span）在 OOS 上看了起来更优
（Calmar 0.75→1.35），但 IS 上全部被否决；逆波动加权在 IS 上也不优于等权。<br>
<b>v0.4.4 引擎的 recent_returns 只回传 60 天</b>（simulator.py <code>sig_idx - 59</code>），
故 vol_window=120 的结果与 60 逐位相同 —— 超过 60 的窗口不可表达。</div>
</div></body></html>"""
    out.write_text(html, encoding="utf-8")
    print(f"[out] {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
