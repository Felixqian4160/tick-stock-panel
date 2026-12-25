"""R8：相位一致性判定必须是「5 相位各自达标」而不是「均值达标」。

锁定的语义：
- A 档要求每个相位各自满足 CAGR >= 15% 且 |MDD| <= 8%；
- 只要有一个相位不满足，verdict 必须是「均值达标，非全相位达标」，绝不能写成全相位达标。
"""
from __future__ import annotations

import sys
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1]
if str(BRIDGE / "scripts") not in sys.path:
    sys.path.insert(0, str(BRIDGE / "scripts"))


def test_phase_pass_requires_all_five():
    from r8_repro_phase import judge_phases

    ok = [{"cagr": 0.16, "mdd": -0.07}] * 5
    assert judge_phases(ok, cagr_min=0.15, mdd_max=0.08)["all_pass"] is True

    mixed = [*ok[:4], {"cagr": 0.1285, "mdd": -0.0614}]
    v = judge_phases(mixed, cagr_min=0.15, mdd_max=0.08)
    assert v["all_pass"] is False
    assert v["n_pass"] == 4
    assert v["failed_offsets"] == [4]
    assert v["verdict"] == "均值达标，非全相位达标"


def test_mdd_over_line_fails_even_with_high_cagr():
    """offset1 的情形：CAGR 22.32% 很高，但 MDD 8.15% 超线 → 必须判不达标。"""
    from r8_repro_phase import judge_phases

    rows = [{"cagr": 0.1557, "mdd": -0.0644}, {"cagr": 0.2232, "mdd": -0.0815},
            {"cagr": 0.1369, "mdd": -0.0669}, {"cagr": 0.1285, "mdd": -0.0614},
            {"cagr": 0.1326, "mdd": -0.0658}]
    v = judge_phases(rows, 0.15, 0.08)
    assert v["n_pass"] == 1
    assert v["failed_offsets"] == [1, 2, 3, 4]
    assert v["all_pass"] is False


def test_verdict_labels_are_exhaustive():
    from r8_repro_phase import judge_phases

    assert judge_phases([{"cagr": 0.2, "mdd": -0.05}] * 5, 0.15, 0.08)["verdict"] == "全相位达标"
    assert judge_phases([{"cagr": 0.01, "mdd": -0.05}] * 5, 0.15, 0.08)["verdict"] == "全相位不达标"


def test_none_metrics_never_pass():
    """缺指标（None）不能当成达标。"""
    from r8_repro_phase import judge_phases

    rows = [{"cagr": None, "mdd": None}] + [{"cagr": 0.2, "mdd": -0.05}] * 4
    v = judge_phases(rows, 0.15, 0.08)
    assert v["all_pass"] is False
    assert v["failed_offsets"] == [0]
