"""R8 审计①（结论复核）：逐相位是否各自满足 A 档（CAGR>=15% 且 |MDD|<=8%）。

这是 R8 评审提出的核心缺口：上一轮把「均值达标」写成了「A 档达成」，
但 5 个相位只有 offset0 单独达标（offset1 MDD 超线，offset2/3/4 CAGR 不足）。

产物：out/r8_repro_phase.json
用法：../backend/.venv/bin/python scripts/r8_repro_phase.py
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "out"
A_CAGR, A_MDD = 0.15, 0.08


def _ok(value) -> bool:
    return value is not None and value == value  # 排除 None / NaN


def judge_phases(rows: list[dict], cagr_min: float, mdd_max: float) -> dict:
    """判定 5 个相位是否各自满足 A 档。

    rows: [{'cagr': float, 'mdd': float(负数)}, ...]，按 offset 顺序。
    缺指标（None/NaN）一律判不达标，不得当成通过。
    """
    passed = [
        _ok(r.get("cagr")) and _ok(r.get("mdd"))
        and float(r["cagr"]) >= cagr_min
        and abs(float(r["mdd"])) <= mdd_max
        for r in rows
    ]
    n_pass = int(sum(passed))
    failed = [i for i, p in enumerate(passed) if not p]
    if n_pass == len(rows) and len(rows) > 0:
        verdict = "全相位达标"
    elif n_pass == 0:
        verdict = "全相位不达标"
    else:
        verdict = "均值达标，非全相位达标"
    return {
        "n_phases": len(rows),
        "n_pass": n_pass,
        "all_pass": bool(len(rows) > 0 and n_pass == len(rows)),
        "failed_offsets": failed,
        "verdict": verdict,
        "criteria": {"cagr_min": cagr_min, "mdd_max": mdd_max},
        "per_phase": [
            {"offset": i, "cagr": r.get("cagr"), "mdd": r.get("mdd"), "pass": bool(p)}
            for i, (r, p) in enumerate(zip(rows, passed, strict=True))
        ],
    }


def main() -> int:
    src = json.loads((OUT / "r7_phase.json").read_text(encoding="utf-8"))
    per = src["old_indep_mean"]["per_offset"]      # 已核实：逐相位数组在这里
    rows = [{"cagr": p["cagr"], "mdd": p["mdd"]} for p in per]
    v = judge_phases(rows, A_CAGR, A_MDD)

    agg_oos = src["old_indep_mean"]["oos"]
    v["aggregate_oos"] = {k: agg_oos.get(k) for k in ("cagr", "mdd", "sharpe", "calmar")}
    v["source"] = "out/r7_phase.json::old_indep_mean.per_offset"

    (OUT / "r8_repro_phase.json").write_text(
        json.dumps(v, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    for p in v["per_phase"]:
        c = p["cagr"]
        m = p["mdd"]
        cs = f"{c:+.2%}" if _ok(c) else "n/a"
        ms = f"{m:+.2%}" if _ok(m) else "n/a"
        print(f"  offset{p['offset']}: CAGR {cs} / MDD {ms} → {'达标' if p['pass'] else '不达标'}",
              flush=True)
    a = v["aggregate_oos"]
    print(f"[均值] CAGR {a['cagr']:+.2%} / MDD {a['mdd']:+.2%} / Sharpe {a['sharpe']:.3f} "
          f"/ Calmar {a['calmar']:.3f}")
    print(f"[判定] {v['verdict']}（{v['n_pass']}/{v['n_phases']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
