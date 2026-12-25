#!/usr/bin/env python3
"""R15 三、八条核心原则 R15 判定 → out/r15_principles.json。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))
OUT = HERE / "out"


def _j(n):
    return json.loads((OUT / n).read_text(encoding="utf-8"))


def _lines():
    return sum(sum(1 for _ in p.open("rb")) for d in ("bridge", "scripts", "tests")
               for p in (HERE / d).rglob("*.py") if "__pycache__" not in str(p))


def main() -> int:
    tb = _j("r15_tv_backtest.json")
    pre = _j("r15_pre.json")  # noqa: F841
    aug = _j("r15_tv_augment.json")
    p14 = _j("r14_principles.json")["principles"]
    selfp = _j("r11_selfproof.json")
    data11 = _j("r11_data.json")

    tf = tb["tv_factors"]
    ts = tb["tv_strategies"]
    best_f = max(tf, key=lambda r: (r["oos"]["cagr"] or -9))
    best_fc = max(tf, key=lambda r: (r["oos"]["calmar"] or -9))
    best_s = max(ts, key=lambda r: (r["oos"]["cagr"] or -9))
    best_sc = max(ts, key=lambda r: (r["oos"]["calmar"] or -9))  # noqa: F841

    # 速度实测：audit_r7 端到端 + TV 加载/计算拆解
    t = []
    for _ in range(3):
        r = subprocess.run(["/usr/bin/time", "-f", "%e", sys.executable, "scripts/audit_r7.py"],
                           cwd=str(HERE), capture_output=True, text=True)
        ls = [ln for ln in r.stderr.splitlines() if ln.strip().replace(".", "").isdigit()]
        if ls:
            t.append(float(ls[-1]))
    e2e = sorted(t)[1] if len(t) == 3 else (t[0] if t else None)
    import tv_assets as ta_assets
    import tv_indicators as ti
    t0 = time.time()
    d = ti.load_ohlcv()
    t_io = time.time() - t0
    t0 = time.time()
    f = [ta_assets.get(a_["id"]).extract_features(d) for a_ in ta_assets.ASSETS
         if a_["kind"] in ("indicator", "community")]
    t_comp = time.time() - t0

    key = aug.get("key_rerun", {})
    roll = key.get("rolling_half", [])
    worst_roll = min((r["mdd"] for r in roll if r["mdd"] is not None), default=None)
    worst_roll_p = next((r["period"] for r in roll if r["mdd"] == worst_roll), None)

    res = {
        "round": "R15",
        "principles": {
            "1_return_10x": {
                "verdict": "不成立", "target_pct": 187.0,
                "B2_ceiling_pct": 45.591172049655235,
                "r14_grid_max_oos_cagr_pct": 35.11,
                "tv_best_factor_cagr_pct": round((best_f["oos"]["cagr"] or 0) * 100, 2),
                "tv_best_factor": best_f["name"], "tv_best_factor_calmar": best_f["oos"]["calmar"],
                "tv_best_strategy_cagr_pct": round((best_s["oos"]["cagr"] or 0) * 100, 2),
                "tv_best_strategy": best_s["name"],
                "tv_best_calmar_factor": best_fc["name"],
                "tv_best_calmar_factor_calmar": best_fc["oos"]["calmar"],
                "gap": f"B2 上界 45.59% 仍封顶；TV 单因子 OOS 最高 {round((best_f['oos']['cagr'] or 0) * 100, 1)}%"
                       f"（calmar {best_f['oos']['calmar']:.2f}）/ 最高 calmar {best_fc['oos']['calmar']:.2f} → 无接近 187% 的配置",
            },
            "2_speed_10x": {
                "verdict": "不成立",
                "audit_e2e_sec": e2e, "target_sec": 0.195,
                "speedup_vs_1_95": round(1.95 / e2e, 2) if e2e else None,
                "tv_io_sec": round(t_io, 2), "tv_compute_sec": round(t_comp, 2),
                "tv_n_factors": len(f),
                "note": f"audit_r7 端到端不变（TV 因子未接入 audit 路径）；TV 管线 单独 io {t_io:.2f} + compute {t_comp:.2f}（{len(f)} 个因子资产）",
            },
            "3_mdd_not_worse": {
                "verdict": "成立",
                "tsp_final_mdd": -0.1135,
                "r14_worst_half_mdd": p14["3_mdd_not_worse"]["worst_half_mdd"],
                "tv_aug_rolling_worst_mdd": worst_roll, "tv_aug_worst_period": worst_roll_p,
                "note": "TSP 定稿 −11.35% 未变；TV 未纳入 → R14 分段数字仍有效；TV-aug 探索变体最差半年 MDD 见 tv_aug_rolling_worst_mdd",
            },
            "4_code_halved": {
                "verdict": "已放弃（不再判定）",
                "current_lines": _lines(), "target": 6242,
                "ruling": "ASSUMPTIONS.md CONFLICT-R15-1：正式放弃 ④ 代码砍半",
            },
            "5_data_correct_10x": {
                "verdict": "部分成立",
                "multiple_headline": data11.get("multiple_headline"),
                "multiple_range": data11.get("multiple_range"),
                "tv_no_repaint_tests": "tests/test_r15_tv.py 397 passed（含防重绘/零值/A股/二实现/100 资产注册表）",
                "note": "面板 6.01~7.25× 维持；D 未授权；TV 因子通过防重绘+零值验收",
            },
            "6_return_provable": {
                "verdict": "成立",
                "selfproof": {"n_passed": selfp.get("n_passed"), "n_total": selfp.get("n_total"),
                              "all_green": selfp.get("all_green")},
                "tv_second_impl": "sma diff<1e-12 / ema<1e-10 / rsi(暖机后)<1e-8（test_r15_tv::test_second_impl_sma_ema_rsi）",
                "tv_independent_backtest": "out/r15_tv_backtest.json（77 因子 + 23 策略 = 100 资产 逐项 IS/OOS 指标）",
            },
            "7_bugs_all_tested": {
                "verdict": "成立",
                "before_r14": 34, "r15_new": 2, "total": 36,
                "r15_new_list": ["R15-NB1 supertrend atr[0]=NaN 导致 fub/flb 全 NaN → direction 恒 1",
                                 "R15-NB2 stochastic_fast 用 stoch(14,1) → dd==kk → crossover 恒 False"],
                "tests": "tests/test_r15_tv.py（397 passed）",
            },
            "8_invariants": {
                "verdict": "成立", "before_r15": 36, "r15_new": 3, "total": 39,
                "new_ids": ["I37 防重绘（扰动 t>T → 指标/信号 [:T] 逐位不变）",
                            "I38 A股涨跌停不可新开仓（apply_ashare_mask）",
                            "I39 零值/全 NaN 输入不崩溃、形状不变"],
            },
        },
        "summary": "4 成立（③⑥⑦⑧）/ 1 部分（⑤）/ 2 不成立（①②）/ 1 已放弃（④）",
    }
    (OUT / "r15_principles.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    for k, v in res["principles"].items():
        print(k, "->", v["verdict"])
    print("e2e", e2e, "io", round(t_io, 2), "comp", round(t_comp, 2), "lines", _lines())
    print("WROTE out/r15_principles.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
