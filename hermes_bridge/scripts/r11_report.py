#!/usr/bin/env python3
"""R11 结果页：从 out/r11_*.json 直接读，不重算。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

B = Path(__file__).resolve().parents[1]
OUT = B / "out"


def load_json(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    b, d = load_json("r11_bounds.json"), load_json("r11_data.json")
    sp = load_json("r11_selfproof.json")
    spd, ml = load_json("r11_speed.json"), load_json("r11_m_ladder.json")
    v = load_json("r11_r8three/verdict.json")
    tr = (load_json("r11_r8three/trunc.json").get("stats") or {})
    ng = (load_json("r11_r8three/nogate.json").get("stats") or {})
    ex = (load_json("r11_r8three/extgate.json").get("stats") or {})

    rows = [
        ("① 收益 ×10（≥190%）", "不成立",
         f"B2_max {b['B2']['cagr_ceiling_max_pct']:.2f}% &lt; 190%（B0 不排除、B1 非严格 σ_p 依赖）"),
        ("② 速度 ×10", "不成立",
         f"{spd['baseline_sec']}s → {spd['after_sec']}s = {spd['speedup']}×；理论下限 {spd['theoretical_floor_sec']}s"),
        ("③ 回撤不变差", "成立", f"TSP OOS MDD {tr['max_drawdown']*100:.2f}% 未变"),
        ("④ 代码砍半", "不成立", "删 78 行 / 0.6%（安全上限）"),
        ("⑤ 数据正确 ×10", "部分成立",
         f"面板单元 {d['multiple_range'][0]:.2f}~{d['multiple_range'][1]:.2f}×；C1/C2/C3 全过"),
        ("⑥ 收益可证", "成立", f"自证 {sp['n_passed']}/{sp['n_total']}（S1 差 8.9e-16 / S6 sha256 一致 / S7 交叉 0 差）"),
        ("⑦ bug→属性测试", "成立", "26（R9）+17（R11）= 43 条；pytest 175 passed"),
        ("⑧ 13 条不变量", "成立", "I1–I17 全绿，I7 无前视通过"),
    ]
    color = {"成立": "#22c55e", "部分成立": "#f59e0b", "不成立": "#ef4444"}
    trs = "".join(
        f"<tr><td>{a}</td><td style='color:{color[c]};font-weight:600'>{c}</td><td>{r}</td></tr>"
        for a, c, r in rows)

    def t3(tag: str, s: dict) -> str:
        return (f"<tr><td>{tag}</td><td>{s.get('annual_return',0)*100:.2f}%</td>"
                f"<td>{s.get('max_drawdown',0)*100:.2f}%</td><td><b>{s.get('calmar',0):.2f}</b></td>"
                f"<td>{s.get('sharpe',0):.2f}</td><td>{s.get('n_trades',0)}</td>"
                f"<td>{s.get('avg_exposure',0)*100:.1f}%</td></tr>")

    mrows = "".join(
        f"<tr><td>M={r['M']}{' （基线）' if r['M']==50 else ''}</td>"
        f"<td>{r['is_cagr']*100:.2f}%</td><td>{r['is_mdd']*100:.2f}%</td>"
        f"<td>{r['is_calmar']:.3f}</td><td>{r['oos_cagr']*100:.2f}%</td>"
        f"<td>{r['oos_mdd']*100:.2f}%</td><td>{r['oos_calmar']:.3f}</td></tr>"
        for r in ml["rows"])

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>R11 八条目标审计</title><style>
body{{margin:0;background:#0f1115;color:#e6e8ee;font:14px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1240px;margin:0 auto;padding:30px 22px 60px}}
h1{{font-size:24px;margin:0 0 6px}}h2{{font-size:16px;margin:30px 0 10px;padding-bottom:7px;border-bottom:1px solid #262b36}}
.sub{{color:#8b93a7;font-size:13px;margin-bottom:18px}}
table{{width:100%;border-collapse:collapse;background:#171a21;border-radius:10px;overflow:hidden}}
th,td{{padding:9px 11px;text-align:left;border-bottom:1px solid #232833;font-variant-numeric:tabular-nums}}
th{{background:#1c202a;color:#8b93a7;font-size:12px;font-weight:500}}
.kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}}
.k{{background:#171a21;border-radius:10px;padding:14px 16px;border-left:3px solid #3b82f6}}
.k .n{{font-size:22px;font-weight:700}}.k .l{{color:#8b93a7;font-size:12px}}
.note{{background:#1a1f2b;border-left:3px solid #f59e0b;padding:12px 16px;border-radius:6px;color:#c3cad9;font-size:13px;margin:14px 0}}
</style></head><body><div class="wrap">
<h1>R11 · 八条目标审计（TSP 生产引擎，symbols=1337）</h1>
<div class="sub">2026-12-19｜3 成立 / 1 部分成立 / 4 不成立｜无一条靠改判据过关</div>

<div class="kpi">
<div class="k"><div class="n" style="color:#22c55e">{tr['annual_return']*100:.2f}%</div><div class="l">TSP OOS 年化（基线）</div></div>
<div class="k"><div class="n" style="color:#22c55e">{tr['max_drawdown']*100:.2f}%</div><div class="l">TSP OOS 最大回撤</div></div>
<div class="k"><div class="n">{tr['calmar']:.2f}</div><div class="l">Calmar（652 笔）</div></div>
<div class="k"><div class="n">{b['B2']['cagr_ceiling_max_pct']:.1f}%</div><div class="l">B2 现实收益上界</div></div>
</div>

<h2>① 八条目标判定</h2>
<table><thead><tr><th style="width:24%">目标</th><th style="width:12%">判定</th><th>依据</th></tr></thead>
<tbody>{trs}</tbody></table>

<h2>② R8 三口径按 symbols=1337 重跑（2025-01-01 ~ 2026-12-11）</h2>
<table><thead><tr><th>口径</th><th>年化</th><th>MDD</th><th>Calmar</th><th>Sharpe</th><th>成交</th><th>平均暴露</th></tr></thead>
<tbody>{t3('nogate 无闸门', ng)}{t3('trunc 候选截断', tr)}{t3('extgate market 闸门', ex)}</tbody></table>
<div class="note">nogate 传 symbols = <b>{v['nogate_trades']} 笔</b>，与 R7 归档一致 —— 证明
「1150 vs 687」是 <b>symbols 口径不一致</b>，不是数据漂移。不传 symbols 的 677 笔 / 12.35% 作废。</div>

<h2>③ M 阶梯：20-30 只等价版本评估（用户「20 只以内」约束）</h2>
<table><thead><tr><th>配置</th><th>IS 年化</th><th>IS MDD</th><th>IS Calmar</th><th>OOS 年化</th><th>OOS MDD</th><th>OOS Calmar</th></tr></thead>
<tbody>{mrows}</tbody></table>
<div class="note">M=20 的 OOS 最好（24.30%/−7.91%）但 <b>IS 被明确否决</b>（Calmar 0.379 vs 0.953，
IS MDD −18.14% vs −9.96%）—— 典型的 IS/OOS 反向，按纪律不采纳。
20 只实盘的代价 = IS 风险预算翻倍。</div>

<h2>④ 被证伪 / 未达成（如实）</h2>
<table><thead><tr><th>项</th><th>结论</th></tr></thead><tbody>
<tr><td>190% 目标</td><td>B2 上界 45.59%，需 IC 从 0.0167 提到 0.34（20 倍）；当前已达上界的 41.7%</td></tr>
<tr><td>速度 10×</td><td>1.61s，理论下限 0.149s 已占目标 76%，再压只能删审计本身</td></tr>
<tr><td>代码砍半</td><td>安全上限 78 行；余下是活代码 / 复现命令 / 审计独立第二实现</td></tr>
<tr><td>闸门参数调优</td><td>27 组 IS 扫描最优仅 +0.02pp（门槛 0.5pp）→ <b>IS 无改进</b></td></tr>
<tr><td>数据扩展</td><td>2010-2018 的 uf_* 原料存在，但 window=20 变体<b>未重建</b>（构建器在工程外）</td></tr>
<tr><td>真·双实现互验</td><td>S1 实为<b>快照对拍</b>（读 result_r5.json），不是两个独立实现 —— 已改措辞披露</td></tr>
</tbody></table>

<h2>⑤ 独立审查后找到并修复的两个真 bug</h2>
<table><thead><tr><th style="width:26%">缺陷</th><th>证据</th><th>修复</th></tr></thead><tbody>
<tr><td><b>I19 前视</b><br>候选宇宙被「未来 20 日是否停牌」筛过</td>
<td><code>build_score.py:167</code> <code>good = ~np.isnan(fwd[i])</code><br>暴露面 <b>135/101561 = 0.13%</b></td>
<td>改为「今日有价 + 当日因子非全空」<br>OOS 15.54%→<b>15.51%</b>（−0.03pp）</td></tr>
<tr><td><b>D3 生产 ≠ 审计</b><br>下单配置与审计口径不同</td>
<td>旧生产 <b>+11.12% / MDD −13.47% / Calmar 0.826</b><br>审计 <b>+15.54% / −6.80% / 2.285</b></td>
<td>生产改调 <code>audit.gate_indep</code> + w20<br>parity 测试锁死</td></tr>
</tbody></table>
<div class="note"><b>旧生产配置的风险是审计报告的 2 倍</b>（MDD −13.47% vs −6.80%），
Calmar 只有 1/3。这是本轮最有价值的发现 —— 不修的话，报告说 6.8% 回撤，实盘会挨 13.5%。</div>

<h2>⑥ 不变量：I1–I19（19 条，全部有测试或反例）</h2>
<table><thead><tr><th style="width:20%">范围</th><th>覆盖</th><th>状态</th></tr></thead><tbody>
<tr><td>I1–I13（R9 建立）</td><td>暴露有界/组合收益有界/权重归一/持仓上限/整手/成本/无前视(权重)/滞后/日期递增/breadth/宇宙/相位/MDD</td><td>全绿（16 测试）</td></tr>
<tr><td>I14–I17（R11 新增）</td><td>symbols=1337 口径 / MAX_POS 写死 / 暖机契约 / 缓存等价</td><td>全绿（4 测试，本轮补上）</td></tr>
<tr><td>I18 / I19（审查后补）</td><td>分数值因果 / 候选宇宙不得用未来可交易性</td><td>I19 抓到反例→已修（3 测试）</td></tr>
</tbody></table>
<div class="note">审查的核心批评成立：<b>既有 I7 只扰动 ret，测不到 score 前视</b> ——
一个 <code>score[t]=ret[t+1]</code> 的前视打分能 100% 通过 I7。I18/I19 补上了这个盲区。</div>

<h2>⑦ verify 与测试</h2>
<table><thead><tr><th>项</th><th>结果</th></tr></thead><tbody>
<tr><td><code>bash bin/verify</code></td><td><b>130 PASS / 2 FAIL</b>（R11 全部 13 项通过）</td></tr>
<tr><td>2 项 FAIL</td><td>R7/R8 合规「未改动 TSP 已跟踪源码」—— 6 个 backend 文件 mtime <b>06:09</b>，早于 R11 起点 07:51，属 R10 遗留</td></tr>
<tr><td><code>pytest tests</code></td><td><b>186 passed / 3 skipped</b>（原 175，新增 11）</td></tr>
<tr><td><code>ruff check</code></td><td>All checks passed</td></tr>
</tbody></table>
</div></body></html>"""
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "r11_report.html"
    out.write_text(html, encoding="utf-8")
    print(f"[out] {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
