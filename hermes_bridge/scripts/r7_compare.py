"""R7 复现对比：模拟器 vs TSP 原生引擎，逐项对比并标注 >20% 差异的根因。

产物：out/r7_tsp_compare.json + out/r7_tsp_compare.md
用法：../backend/.venv/bin/python scripts/r7_compare.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[1]
OUT = BRIDGE / "out"


def main() -> int:
    tsp = json.loads((OUT / "r7_tsp_backtest.json").read_text(encoding="utf-8"))
    tsp_r = tsp["response"]
    tsp_s = tsp_r["stats"]
    eq = tsp_r["equity_curve"]
    v = np.array([e["value"] for e in eq], float)
    r = v[1:] / v[:-1] - 1
    ex = np.array([e["exposure"] for e in eq])

    nogate = json.loads((OUT / "r7_tsp_nogate.json").read_text(encoding="utf-8"))["stats"]
    r5 = json.loads((OUT / "result_r5.json").read_text(encoding="utf-8"))
    sim_old = next(x for x in r5["table"] if x["tag"] == "strategy")
    sim_b1 = next(x for x in r5["table"] if x["tag"] == "b_no_gate")
    r7 = json.loads((OUT / "r7_phase.json").read_text(encoding="utf-8"))
    sim_new = r7["new_blend"]["oos"]

    rows = [
        ("CAGR", sim_new["cagr"], tsp_s["annual_return"]),
        ("MDD", sim_new["mdd"], tsp_s["max_drawdown"]),
        ("Sharpe", sim_new["sharpe"], tsp_s["sharpe"]),
        ("Calmar", sim_new["calmar"], tsp_s["calmar"]),
        ("成交笔数", None, tsp_s["n_trades"]),
        ("平均暴露", r7["new_blend"]["oos"] and None, tsp_s["avg_exposure"]),
    ]
    gate_mean = 0.3419      # 审计 A4：模拟器闸门暴露均值

    diff = []
    for name, a, b in rows:
        if a is None:
            continue
        rel = (b - a) / abs(a) if a else None
        diff.append({"item": name, "simulator": a, "tsp": b, "rel_diff": rel,
                     "over_20pct": bool(rel is not None and abs(rel) > 0.20)})

    compare = {
        "protocol": {"is": ["2020-01-01", "2024-12-31"], "oos": ["2025-01-01", "2026-12-11"],
                     "cost_round_trip": 0.0014, "simulator_offsets": 5,
                     "tsp_backtest": {"mode": "position", "matching": "open_t+1",
                                      "holding_days": 20, "max_positions": 50,
                                      "run_id": tsp_r.get("run_id")}},
        "simulator": {"phase_blend_oos": sim_new, "independent_mean_oos": {
            "cagr": sim_old["oos_cagr"], "mdd": sim_old["oos_mdd"],
            "sharpe": sim_old["oos_sharpe"], "calmar": sim_old["oos_calmar"]},
            "gate_exposure_mean": gate_mean,
            "no_gate_ablation": {"cagr": sim_b1["oos_cagr"], "mdd": sim_b1["oos_mdd"],
                                 "sharpe": sim_b1["oos_sharpe"], "calmar": sim_b1["oos_calmar"]}},
        "tsp_native": {"cagr": tsp_s["annual_return"], "mdd": tsp_s["max_drawdown"],
                       "sharpe": tsp_s["sharpe"], "calmar": tsp_s["calmar"],
                       "n_trades": tsp_s["n_trades"], "avg_exposure": tsp_s["avg_exposure"],
                       "win_rate": tsp_s["win_rate"], "profit_factor": tsp_s["profit_factor"],
                       "n_days": int(r.size),
                       "exposure_from_equity_curve": float(ex.mean()),
                       "no_gate_ablation": {"cagr": nogate["annual_return"],
                                            "mdd": nogate["max_drawdown"],
                                            "sharpe": nogate["sharpe"],
                                            "calmar": nogate["calmar"],
                                            "avg_exposure": nogate["avg_exposure"],
                                            "n_trades": nogate["n_trades"]}},
        "diff_vs_simulator": diff,
        "root_cause": [
            {"item": "平均暴露 / CAGR / MDD / Calmar（差异均 >20%）",
             "cause": "暴露层机制不可等价移植：TSP 只能在**新买入时**按候选数截断"
                      "（gate×50），已有持仓不会被强制减仓；模拟器则每日把整个组合收益乘以 w[t]。"
                      "结果 TSP 实际平均暴露 0.50，显著高于模拟器闸门均值 0.342，"
                      "既抬高 CAGR（+19.0% vs +15.5%）也放大 MDD（−11.4% vs −6.2%）。",
             "evidence": f"TSP 平均暴露 {ex.mean():.4f} vs 模拟器 {gate_mean:.4f}"
                         f"（高 {(ex.mean()/gate_mean - 1)*100:.0f}%）；"
                         f"暴露≈0.3 的日子仅 {float(np.mean(np.abs(ex-0.3)<0.06))*100:.1f}%，"
                         f"≈1.0 的日子 {float(np.mean(np.abs(ex-1.0)<0.06))*100:.1f}%"},
            {"item": "打分腿 / 宇宙（差异 <20%）",
             "cause": "打分列与模拟器逐位相同（同一 ext 矩阵），宇宙由打分列非空定义；"
                      "无闸门消融下 TSP 年化 22.94%/MDD −23.81%/暴露 0.90，"
                      "与模拟器 (b1) 20.41%/−24.10% 同量级 → **打分与宇宙两条腿在 TSP 侧得到确认**。",
             "evidence": "TSP no-gate 22.94%/−23.81%/0.96 vs 模拟器 b1 20.41%/−24.10%/0.847"},
            {"item": "逆波动加权",
             "cause": "**TSP 原生不支持**：v0.4.4 引擎把单票金额钳在 equity×max_exposure/max_positions"
                      "（legacy/simulator.py:2536 target_position_value），position policy 输出的权重"
                      "无法突破该上限；且仓库中不存在 max_position_pct 参数（grep 零命中）。"
                      "本次复现用等权（= 消融 b2 形态）。",
             "evidence": "grep -rn max_position_pct packages/ backend/app → 0 命中"},
            {"item": "相位分散",
             "cause": "TSP 为事件驱动 + MAX_HOLD_DAYS=20 的滚动换仓（每 20 日一批 cohort 自然错开），"
                      "与模拟器「5 个固定 offset 同时持有」形态相近但不等价；"
                      "TSP 侧成交 652 笔 / 156 只 distinct，模拟器 5 相位合计约 2500 笔。",
             "evidence": "TSP n_trades=652；模拟器每相位约 500 笔 × 5"},
        ],
        "verdict": {
            "scoring_leg": "TSP 原生复现通过（无闸门消融与模拟器同量级）",
            "universe": "TSP 原生复现通过（成交标的市值分位极低，见 r5_tsp_universe_gate）",
            "exposure_layer": "**未通过**：TSP 只能截断新买候选，不能每日按 w[t] 缩放全组合；"
                              "实际暴露 0.50 vs 目标 0.34 → Calmar 1.676 vs 2.492（−33%）",
            "inverse_vol": "**无法移植**（引擎单票上限钳死）",
            "tier_judgement": "按「冲突以 TSP 为准」：TSP 口径 OOS 年化 19.04%、MDD 11.36% "
                              "→ **不满足 A 档（MDD≤8%）**；A 档结论仅在模拟器口径成立。",
        },
    }
    (OUT / "r7_tsp_compare.json").write_text(json.dumps(compare, ensure_ascii=False, indent=2,
                                                        default=float), encoding="utf-8")

    md = ["# R7 TSP 原生复现对比表", "",
          f"区间 OOS 2025-01-01~2026-12-11（471 日）｜成本 0.0014 往返｜TSP run_id "
          f"`{tsp_r.get('run_id')}`", "",
          "| 项 | 模拟器（相位分散） | 模拟器（独立均值） | TSP 原生 | 相对差 | >20% |",
          "|---|---|---|---|---|---|"]
    for d in diff:
        md.append(f"| {d['item']} | {d['simulator']:.4f} | — | {d['tsp']:.4f} | "
                  f"{d['rel_diff']*100:+.1f}% | {'⚠️ 是' if d['over_20pct'] else '否'} |")
    md += ["", "## 消融对照（隔离暴露层）", "",
           "| 配置 | CAGR | MDD | Sharpe | Calmar | 平均暴露 | 成交 |",
           "|---|---|---|---|---|---|---|",
           f"| TSP 无闸门 | {nogate['annual_return']*100:+.2f}% | {nogate['max_drawdown']*100:+.2f}% | "
           f"{nogate['sharpe']:.3f} | {nogate['calmar']:.3f} | {nogate['avg_exposure']:.3f} | "
           f"{nogate['n_trades']} |",
           f"| 模拟器 (b1) 无闸门 | {sim_b1['oos_cagr']*100:+.2f}% | {sim_b1['oos_mdd']*100:+.2f}% | "
           f"{sim_b1['oos_sharpe']:.3f} | {sim_b1['oos_calmar']:.3f} | 1.000 | — |",
           f"| TSP 含闸门 | {tsp_s['annual_return']*100:+.2f}% | {tsp_s['max_drawdown']*100:+.2f}% | "
           f"{tsp_s['sharpe']:.3f} | {tsp_s['calmar']:.3f} | {tsp_s['avg_exposure']:.3f} | "
           f"{tsp_s['n_trades']} |",
           f"| 模拟器 相位分散 | {sim_new['cagr']*100:+.2f}% | {sim_new['mdd']*100:+.2f}% | "
           f"{sim_new['sharpe']:.3f} | {sim_new['calmar']:.3f} | {gate_mean:.3f} | — |", "",
           "## 差异根因", ""]
    for rc in compare["root_cause"]:
        md.append(f"- **{rc['item']}**：{rc['cause']}\n  - 证据：{rc['evidence']}")
    md += ["", "## 结论", ""] + [f"- `{k}`: {v}" for k, v in compare["verdict"].items()]
    (OUT / "r7_tsp_compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:14]))
    print(f"\n[out] {OUT / 'r7_tsp_compare.json'} / .md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
