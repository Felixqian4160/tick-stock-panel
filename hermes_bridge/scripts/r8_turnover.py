"""R8 适用性③：真实换手率与成本拖累。

上一轮 APPLICABILITY.md 用「年成本 1.76%」是**按 100% 换手**算的；
本脚本从 score 矩阵实测相邻调仓期 top-50 的真实更换比例，给出实测口径。

成本公式（v1 计划里的 bug 已修正）：
    COST_RT = (0.0002 + 0.0005) * 2 = 0.0014 已经是往返成本，
    所以 年成本拖累 = (252 / hold) * one_way_turnover * COST_RT，**不能再乘 2**。

产物：out/r8_turnover.json
用法：../backend/.venv/bin/python scripts/r8_turnover.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "out"
HOLD, M_POS, COST_RT = 20, 50, 0.0014
OFFSETS = (0, 1, 2, 3, 4)


def annual_cost_drag(one_way: float, hold: int, cost_rt: float) -> float:
    """年化成本拖累。cost_rt 已是往返成本，one_way 是单次换仓换掉的仓位比例。"""
    return (252.0 / hold) * float(one_way) * float(cost_rt)


def one_way_turnover(prev: list[str], cur: list[str]) -> float:
    """相邻两期持仓的更换比例 = 新进标的数 / 当期持仓数。"""
    if not cur:
        return 0.0
    return len(set(cur) - set(prev)) / float(len(cur))


def main() -> int:
    dates = np.load(OUT / "_cache_dates.npy")
    syms = [str(s) for s in np.load(OUT / "_cache_symbols.npy")]
    score = np.load(OUT / "_score_icw_w20.npy")

    per_offset: dict[str, list[float]] = {}
    for k in OFFSETS:
        prev: list[str] = []
        turns: list[float] = []
        for t in range(k, dates.size - 1, HOLD):
            row = score[t]
            ok = np.flatnonzero(~np.isnan(row))
            if ok.size == 0:
                continue
            cur = [syms[i] for i in ok[np.argsort(-row[ok])[:M_POS]]]
            if prev:
                turns.append(one_way_turnover(prev, cur))
            prev = cur
        per_offset[str(k)] = turns

    all_turns = [x for v in per_offset.values() for x in v]
    one_way = float(np.mean(all_turns)) if all_turns else 0.0
    # 相位分散：5 个 cohort 各自每 20 日换一次 → 每年 cohort 级换仓 252/20 次，
    # 单次换掉 one_way 的仓位，成本按往返率扣。
    ann_turn = (252.0 / HOLD) * one_way
    drag = annual_cost_drag(one_way, HOLD, COST_RT)
    full_turn_drag = annual_cost_drag(1.0, HOLD, COST_RT)

    out = {
        "one_way_turnover_mean": one_way,
        "one_way_turnover_by_offset": {k: float(np.mean(v)) if v else None
                                       for k, v in per_offset.items()},
        "n_rebalances_per_offset": {k: len(v) for k, v in per_offset.items()},
        "annual_one_way_turnover": ann_turn,
        "annual_cost_drag": drag,
        "annual_cost_drag_if_full_turnover": full_turn_drag,
        "cost_rt": COST_RT,
        "hold": HOLD,
        "note": "COST_RT 已是往返成本，公式不含额外 ×2；模拟器按 100% 换手扣费，故回测口径更保守",
    }
    (OUT / "r8_turnover.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    print(f"  实测单次换手 {one_way:.1%} → 年单边换手 {ann_turn:.2f}× → "
          f"年成本拖累 {drag:.2%}")
    print(f"  对照：若按 100% 换手（模拟器口径）则为 {full_turn_drag:.2%}")
    print(f"[out] {OUT / 'r8_turnover.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
