"""R8 Phase 2.3：TSP 三口径对照表（无闸门 / 候选数截断 / market ext 闸门）。

三个口径在**同一次运行、同一区间、同一成本、同一宇宙清单**下产生，
唯一差异是「闸门怎么表达」，因此互相可比。

产物：out/r8_tsp_compare.{json,md}
用法：../backend/.venv/bin/python scripts/r8_tsp_compare.py
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "out"
VARIANTS = [
    ("nogate", "无闸门（暴露恒 1）", "custom_hb_r7_nogate", "—"),
    ("trunc", "候选数截断（R7 既有实现）", "custom_hb_r7_full", "filter_history 内 round(gate×50)"),
    ("extgate", "market ext 闸门（R8 新增）", "custom_hb_r7_nogate", 'entry_filters: hb_r7_gate.allow == "y"'),
]
KEYS = ("annual_return", "max_drawdown", "sharpe", "calmar", "n_trades",
        "avg_exposure", "win_rate", "profit_factor", "total_return")


def main() -> int:
    rows = []
    for key, label, sid, mechanism in VARIANTS:
        p = OUT / f"r8_tsp_{key}.json"
        if not p.is_file():
            print(f"[skip] {p} 不存在")
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        s = d.get("stats") or {}
        rows.append({"key": key, "label": label, "strategy_id": sid, "mechanism": mechanism,
                     "n_trades_in_stats": int(s.get("n_trades") or 0),
                     "trades_list_len": len(d.get("trades") or []),
                     **{k: s.get(k) for k in KEYS}})

    if not rows:
        print("[fail] 没有任何变体产物")
        return 1

    base = next((r for r in rows if r["key"] == "nogate"), None)
    for r in rows:
        r["cagr_vs_nogate_pp"] = ((r["annual_return"] - base["annual_return"]) * 100
                                  if base and base.get("annual_return") is not None
                                  and r.get("annual_return") is not None else None)
        r["mdd_vs_nogate_pp"] = ((r["max_drawdown"] - base["max_drawdown"]) * 100
                                 if base and base.get("max_drawdown") is not None
                                 and r.get("max_drawdown") is not None else None)

    gate_ok = bool(base and rows and
                   any(r["key"] == "extgate" and r["n_trades_in_stats"] < 0.9 * base["n_trades_in_stats"]
                       for r in rows))

    payload = {
        "protocol": {
            "range": ["2025-01-01", "2026-12-11"],
            "cost_round_trip": 0.0014,
            "mode": "position", "matching": "open_t+1",
            "max_positions": 50, "initial_capital": 1000000.0,
            "note": "三个口径由同一次 R8 运行产生，请求体一致，仅闸门表达方式不同",
        },
        "rows": rows,
        "gate_takes_effect": gate_ok,
        "approx_note": ("TSP 复现是**近似口径**：逆波动加权不可表达（simulator.py:2536 把单票金额钳在 "
                        "equity×max_exposure/max_positions），三个变体均为等权；"
                        "extgate 只允许 gate>=0.999 开新仓（0.3 档不开仓），比模拟器的三档暴露更保守。"),
    }
    (OUT / "r8_tsp_compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    lines = ["# R8 · TSP 三口径对照（近似复现）", "",
             "区间 2025-01-01 ~ 2026-12-11｜成本 0.0014 往返｜max_positions=50｜等权（逆波动不可表达）", "",
             "| 口径 | 策略 | 闸门表达 | CAGR | MDD | Sharpe | Calmar | 成交 | 平均暴露 | 胜率 | PF |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['label']} | `{r['strategy_id']}` | {r['mechanism']} | "
            f"{r['annual_return']:+.2%} | {r['max_drawdown']:+.2%} | {r['sharpe']:.2f} | "
            f"{r['calmar']:.2f} | {r['n_trades_in_stats']} | {r['avg_exposure']:.4f} | "
            f"{r['win_rate']:.2%} | {r['profit_factor']:.2f} |")
    lines += ["", "## 相对无闸门的变化", "",
              "| 口径 | ΔCAGR | ΔMDD |", "|---|---|---|"]
    for r in rows:
        if r["key"] == "nogate":
            continue
        lines.append(f"| {r['label']} | {r['cagr_vs_nogate_pp']:+.2f}pp | {r['mdd_vs_nogate_pp']:+.2f}pp |")
    lines += ["", "## 闸门是否真的生效", "",
              f"- `gate_takes_effect = {gate_ok}`（判据：extgate 成交数 < 0.9 × nogate 成交数）", "",
              "## 口径声明（必须随表引用）", "", payload["approx_note"], ""]
    (OUT / "r8_tsp_compare.md").write_text("\n".join(lines), encoding="utf-8")

    print("\n".join(lines))
    print(f"[out] {OUT / 'r8_tsp_compare.json'}")
    print(f"[out] {OUT / 'r8_tsp_compare.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
