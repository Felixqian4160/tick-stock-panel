# ruff: noqa: N806
"""R43 方向 C（稀疏腿事件化）回归测试。

锁定的不变量（PREREG_EVENT_R43.md §6）：
  I1  事件 lag ≥ 1：事件日 t 的信息最早在 t+1 生效（lag=0 = 先看当日龙虎榜再定当日持仓）
  I2  阈值因果：扩展窗口分位只用 t 之前的事件值（全样本分位 = 前视）
  I3  否决 = NaN（不得置 0 / −inf，否则排在 564 个候选中游而非出池）
  I4  无事件保持原值：事件窗口外分数逐位等于基础分
  I5  blk_disc = blk_vwap / close − 1（元/元，无量纲）
  I6  空事件对照：C21 必须逐位等于 C20
  I7  结果结构：10 条 + 四对照（C00/C20/C42/C21）+ 成本三档 + 换手 + diag
  I8  未达 10×：最高 Calmar < 13.30
  I9  MDD 硬约束 0/10（H0 被否证，不得写成通过）
  I10 多重比较双基准必须同时记录（vs-C00 与 vs-C20）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "scripts"))

from r43_event_lab import (  # noqa: E402
    apply_event,
    cs_zscore,
    expanding_q,
    lag_mat,
    window_any,
    window_latest_val,
)

# ---------- I1 事件 lag ----------

def test_lag_mat_shifts_forward_only():
    """lag_mat(M,n)[t] == M[t-n]；未来值不得回填到过去。"""
    M = np.arange(10, dtype=float).reshape(5, 2)
    L = lag_mat(M, 2)
    assert np.isnan(L[0]).all() and np.isnan(L[1]).all()
    assert np.allclose(L[2], M[0]) and np.allclose(L[4], M[2])


def test_window_any_respects_lag():
    """事件在 t=5 触发，lag=1 → 最早在 t=6 生效，t=5 不得命中。"""
    m = np.zeros((20, 1), dtype=bool)
    m[5, 0] = True
    w = window_any(m, w=3, lag=1)
    assert not w[5, 0], "lag=1：事件当日不得生效（前视）"
    assert w[6, 0] and w[7, 0] and w[8, 0], "窗口 [t-3, t-1] 内应命中"
    assert not w[9, 0], "超出窗口应失效"


def test_window_latest_val_prefers_recent():
    """窗口内取最近一次事件值（越近优先）。"""
    M = np.full((10, 1), np.nan)
    M[2, 0] = 1.0
    M[5, 0] = 3.0
    v = window_latest_val(M, w=5, lag=1)
    assert v[6, 0] == 3.0, "t=6 时最近一次是 t=5 的 3.0"
    assert v[3, 0] == 1.0, "t=3 时最近一次是 t=2 的 1.0"


# ---------- I2 阈值因果 ----------

def test_expanding_q_never_uses_future_events():
    """把 t 之后的事件值改大 10 倍，t 及之前的阈值必须完全不变。"""
    rng = np.random.default_rng(0)
    M = rng.normal(size=(60, 1))
    M[:20] = np.nan
    thr1 = expanding_q(M, 0.9, min_n=10)
    M2 = M.copy()
    M2[40:] *= 10.0
    thr2 = expanding_q(M2, 0.9, min_n=10)
    assert np.allclose(thr1[:41], thr2[:41], equal_nan=True)
    assert not np.allclose(thr1[45:], thr2[45:], equal_nan=True)


def test_expanding_q_nan_before_min_n():
    M = np.full((30, 1), np.nan)
    M[5:15, 0] = 1.0
    thr = expanding_q(M, 0.9, min_n=50)
    assert np.isnan(thr).all(), "样本不足 min_n 时必须返回 NaN（不触发）"


# ---------- I3/I4 事件作用 ----------

def test_veto_sets_nan_not_zero():
    base = np.array([[1.0, 2.0, 3.0]])
    veto = np.array([[False, True, False]])
    out = apply_event(base, None, veto)
    assert np.isnan(out[0, 1]), "I3：否决必须置 NaN"
    assert out[0, 0] == 1.0 and out[0, 2] == 3.0


def test_boost_only_on_finite():
    base = np.array([[1.0, np.nan]])
    b = np.array([[True, True]])
    out = apply_event(base, b, None, boost=0.1)
    assert abs(out[0, 0] - 1.1) < 1e-12
    assert np.isnan(out[0, 1]), "NaN 处不得被加分变成有值"


def test_no_event_keeps_base_bitwise():
    """I4：无事件（掩码全 False）时输出必须与基础分逐位相同。"""
    base = np.array([[1.0, 2.0], [np.nan, 3.0]])
    empty = np.zeros_like(base, dtype=bool)
    out = apply_event(base, empty, empty)
    assert np.array_equal(out, base, equal_nan=True)


def test_cs_zscore_skips_nan():
    M = np.array([[1.0, 2.0, 3.0, np.nan]])
    z = cs_zscore(M)
    assert np.isnan(z[0, 3])
    assert abs(float(np.nansum(z[0]))) < 1e-9, "z 分数和为 0"


# ---------- I7~I10 结果结构 ----------

def _load():
    p = HERE / "out" / "r43_event_results.json"
    if not p.is_file():
        pytest.skip("results 未生成")
    return json.loads(p.read_text(encoding="utf-8"))


def test_r43_results_structure():
    d = _load()
    assert d["n_trials"] == 10 and len(d["results"]) == 10
    for k in ("C00", "C20", "C42", "C21_empty_events"):
        assert k in d["controls"]
    for r in d["results"]:
        assert {"turnover_pct", "cost_calmar", "diag", "dsr"} <= set(r)
        assert set(r["cost_calmar"]) == {"x1", "x2", "x4"}
    assert d["event_params"]["lag"] >= 1, "I1：lag 必须 ≥ 1"
    assert "扩展窗口" in d["event_params"]["threshold"], "I2：阈值必须声明扩展窗口"


def test_r43_empty_control_equals_c20():
    """I6：空事件对照必须逐位等于 C20（容差 0.02）。"""
    d = _load()
    a = d["controls"]["C20"]["oos"]
    b = d["controls"]["C21_empty_events"]["oos"]
    assert abs(a["calmar"] - b["calmar"]) <= 0.02
    assert abs(a["cagr"] - b["cagr"]) <= 0.02


def test_r43_target_not_met():
    """I8：最高 Calmar 必须 < 13.30。"""
    d = _load()
    assert max(r["oos"]["calmar"] for r in d["results"]) < 13.30


def test_r43_mdd_hard_constraint_all_fail():
    """I9：H0 被否证 —— MDD 硬约束 0/10，不得写成通过。"""
    d = _load()
    bm = d["controls"]["C00"]["oos"]["mdd"]
    n_pass = sum(1 for r in d["results"] if r["oos"]["mdd"] >= bm)
    assert n_pass == 0, f"MDD 硬约束实际通过 {n_pass} 条，与预注册 §9 的 0/10 不符"


def test_r43_dual_comparison_recorded():
    """I10：必须同时记录 vs-C00 与 vs-C20 两个基准的 p 值。"""
    d = _load()
    for r in d["results"]:
        assert "vs_base_oos_p" in r and "vs_C20_oos_p" in r
        assert "sig_bh_q0.10" in r and "sig_vs_C20_bh_q0.10" in r
    # 本轮实测：vs-C00 全显著、vs-C20 全不显著（共享基础分假象）
    assert sum(r["sig_bh_q0.10"] for r in d["results"]) == 10
    assert sum(r["sig_vs_C20_bh_q0.10"] for r in d["results"]) == 0


def test_prereg_has_sections_8_9_10():
    t = (HERE / "PREREG_EVENT_R43.md").read_text(encoding="utf-8")
    assert "## 8. 结果" in t and "## 9. 判定" in t and "## 10. 未达标项" in t
    assert "稀疏腿事件化" in t
